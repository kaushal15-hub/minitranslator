import asyncio
import json
from uuid import UUID

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.classroom import Classroom, ClassroomParticipant, RoomStatus
from app.models.user import User, UserRole
from app.websockets.manager import manager

router = APIRouter(tags=["Real-Time WebSocket"])

# 16kHz * 2 bytes/sample (PCM16) * 2.5 seconds = 80,000 bytes
AUDIO_CHUNK_BYTES = 80_000


def _authenticate_ws(token: str, db: Session) -> User | None:
    payload = decode_access_token(token)
    if not payload:
        return None
    try:
        user_id = UUID(payload["sub"])
    except (KeyError, ValueError):
        return None
    user = db.get(User, user_id)
    if not user or not user.is_active:
        return None
    return user


@router.websocket("/ws/classrooms/{classroom_id}")
async def classroom_websocket(
    websocket: WebSocket,
    classroom_id: UUID,
    token: str = Query(...),
    db: Session = Depends(get_db),
) -> None:
    user = _authenticate_ws(token, db)
    if not user:
        await websocket.close(code=4001, reason="Invalid or expired token.")
        return

    classroom = db.get(Classroom, classroom_id)
    if not classroom:
        await websocket.close(code=4004, reason="Classroom not found.")
        return

    if classroom.status == RoomStatus.ENDED:
        await websocket.close(code=4003, reason="Classroom session has ended.")
        return

    is_host = classroom.host_id == user.id or user.role == UserRole.ADMIN

    # --- TEACHER / HOST FLOW ---
    if is_host:
        await manager.connect_teacher(
            websocket=websocket,
            classroom_id=classroom.id,
            domain_id=classroom.domain_id,
            source_language=classroom.source_language,
        )
        audio_buffer = bytearray()

        try:
            while True:
                message = await websocket.receive()

                if message["type"] == "websocket.disconnect":
                    break

                # 1. Binary 16kHz PCM16 audio stream from browser mic
                if message.get("bytes"):
                    audio_buffer.extend(message["bytes"])
                    if len(audio_buffer) >= AUDIO_CHUNK_BYTES:
                        pcm_chunk = bytes(audio_buffer)
                        audio_buffer.clear()

                        asr = await manager.get_asr()
                        asr_res = await asyncio.to_thread(
                            asr.transcribe_pcm16,
                            pcm_chunk,
                            classroom.source_language,
                        )
                        if asr_res.has_speech and asr_res.text:
                            await manager.process_and_broadcast_text(
                                classroom_id=classroom.id,
                                original_text=asr_res.text,
                                db=db,
                            )

                # 2. JSON control/text messages (flush audio or direct text test)
                elif message.get("text"):
                    try:
                        data = json.loads(message["text"])
                    except json.JSONDecodeError:
                        continue

                    msg_type = data.get("type")
                    if msg_type == "text_input" and data.get("text"):
                        await manager.process_and_broadcast_text(
                            classroom_id=classroom.id,
                            original_text=str(data["text"]),
                            db=db,
                        )
                    elif msg_type == "flush" and audio_buffer:
                        pcm_chunk = bytes(audio_buffer)
                        audio_buffer.clear()
                        asr = await manager.get_asr()
                        asr_res = await asyncio.to_thread(
                            asr.transcribe_pcm16,
                            pcm_chunk,
                            classroom.source_language,
                        )
                        if asr_res.has_speech and asr_res.text:
                            await manager.process_and_broadcast_text(
                                classroom_id=classroom.id,
                                original_text=asr_res.text,
                                db=db,
                            )

        except WebSocketDisconnect:
            pass
        finally:
            manager.disconnect_teacher(classroom.id, websocket)
        return

    # --- STUDENT / PARTICIPANT FLOW ---
    participant = db.scalar(
        select(ClassroomParticipant).where(
            ClassroomParticipant.classroom_id == classroom.id,
            ClassroomParticipant.user_id == user.id,
        )
    )
    if not participant:
        await websocket.close(code=4003, reason="You have not joined this classroom.")
        return

    target_lang = participant.target_language
    await manager.connect_student(
        websocket=websocket,
        classroom_id=classroom.id,
        domain_id=classroom.domain_id,
        source_language=classroom.source_language,
        target_language=target_lang,
    )

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                data = json.loads(raw)
                if data.get("type") == "ping":
                    await websocket.send_json({"type": "pong"})
            except json.JSONDecodeError:
                pass
    except WebSocketDisconnect:
        manager.disconnect_student(classroom.id, target_lang, websocket)
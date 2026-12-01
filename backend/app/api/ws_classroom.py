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
from app.services.asr import StreamingVADBuffer
from app.websockets.manager import manager

router = APIRouter(tags=["Real-Time WebSocket"])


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

    if is_host:
        await manager.connect_teacher(
            websocket=websocket,
            classroom_id=classroom.id,
            domain_id=classroom.domain_id,
            source_language=classroom.source_language,
        )
        vad_buffer = StreamingVADBuffer()

        try:
            while True:
                message = await websocket.receive()

                if message["type"] == "websocket.disconnect":
                    break

                if message.get("bytes"):
                    asr = await manager.get_asr()
                    candidate_pcm = await asyncio.to_thread(
                        vad_buffer.push_frame,
                        message["bytes"],
                        asr,
                    )
                    if candidate_pcm:
                        context_prompt = manager.get_context_prompt(classroom.id)
                        asr_res = await asyncio.to_thread(
                            asr.transcribe_pcm16,
                            candidate_pcm,
                            classroom.source_language,
                            context_prompt,
                        )
                        if not asr_res.has_speech or not asr_res.text:
                            vad_buffer.flush()
                        elif vad_buffer.should_hold_clause(asr_res.text):
                            continue
                        else:
                            vad_buffer.flush()
                            await manager.process_and_broadcast_text(
                                classroom_id=classroom.id,
                                original_text=asr_res.text,
                                db=db,
                            )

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
                    elif msg_type == "flush" and vad_buffer.in_speech:
                        pcm_chunk = vad_buffer.flush()
                        asr = await manager.get_asr()
                        context_prompt = manager.get_context_prompt(classroom.id)
                        asr_res = await asyncio.to_thread(
                            asr.transcribe_pcm16,
                            pcm_chunk,
                            classroom.source_language,
                            context_prompt,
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

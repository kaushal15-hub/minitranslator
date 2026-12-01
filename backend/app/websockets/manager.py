import asyncio
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import UUID

from fastapi import WebSocket
from sqlalchemy.orm import Session

from app.services.asr import ASRService
from app.services.glossary_matcher import DomainGlossaryMatcher
from app.services.summarizer import session_summarizer
from app.services.translator import DomainTranslatorService


@dataclass
class RoomState:
    classroom_id: UUID
    domain_id: UUID
    source_language: str
    teacher_ws: WebSocket | None = None
    students_by_lang: dict[str, set[WebSocket]] = field(default_factory=lambda: defaultdict(set))
    glossary_cache: dict[tuple[str, str], DomainGlossaryMatcher] = field(default_factory=dict)
    context_history: deque[str] = field(default_factory=lambda: deque(maxlen=3))


class ClassroomConnectionManager:
    def __init__(self) -> None:
        self._rooms: dict[UUID, RoomState] = {}
        self._asr: ASRService | None = None
        self._translator: DomainTranslatorService | None = None
        self._ml_lock = asyncio.Lock()

    async def get_asr(self) -> ASRService:
        if self._asr is None:
            async with self._ml_lock:
                if self._asr is None:
                    self._asr = await asyncio.to_thread(ASRService)
        return self._asr

    async def get_translator(self) -> DomainTranslatorService:
        if self._translator is None:
            async with self._ml_lock:
                if self._translator is None:
                    self._translator = await asyncio.to_thread(DomainTranslatorService)
        return self._translator

    def get_or_create_room(
        self,
        classroom_id: UUID,
        domain_id: UUID,
        source_language: str,
    ) -> RoomState:
        if classroom_id not in self._rooms:
            self._rooms[classroom_id] = RoomState(
                classroom_id=classroom_id,
                domain_id=domain_id,
                source_language=source_language.lower().strip(),
            )
        return self._rooms[classroom_id]

    def get_context_prompt(self, classroom_id: UUID) -> str:
        room = self._rooms.get(classroom_id)
        if not room or not room.context_history:
            return ""
        return " ".join(room.context_history)

    async def connect_teacher(
        self,
        websocket: WebSocket,
        classroom_id: UUID,
        domain_id: UUID,
        source_language: str,
    ) -> RoomState:
        await websocket.accept()
        room = self.get_or_create_room(classroom_id, domain_id, source_language)
        if room.teacher_ws is not None:
            await room.teacher_ws.close(code=4009, reason="Replaced by new host connection.")
        room.teacher_ws = websocket
        asyncio.create_task(self.get_translator())
        return room

    async def connect_student(
        self,
        websocket: WebSocket,
        classroom_id: UUID,
        domain_id: UUID,
        source_language: str,
        target_language: str,
    ) -> RoomState:
        await websocket.accept()
        room = self.get_or_create_room(classroom_id, domain_id, source_language)
        room.students_by_lang[target_language.lower().strip()].add(websocket)
        return room

    def disconnect_teacher(self, classroom_id: UUID, websocket: WebSocket) -> None:
        room = self._rooms.get(classroom_id)
        if room and room.teacher_ws is websocket:
            room.teacher_ws = None
            self._cleanup_if_empty(classroom_id)

    def disconnect_student(self, classroom_id: UUID, target_language: str, websocket: WebSocket) -> None:
        room = self._rooms.get(classroom_id)
        if not room:
            return
        lang_key = target_language.lower().strip()
        room.students_by_lang[lang_key].discard(websocket)
        if not room.students_by_lang[lang_key]:
            room.students_by_lang.pop(lang_key, None)
        self._cleanup_if_empty(classroom_id)

    def _cleanup_if_empty(self, classroom_id: UUID) -> None:
        room = self._rooms.get(classroom_id)
        if room and room.teacher_ws is None and not room.students_by_lang:
            self._rooms.pop(classroom_id, None)

    def _get_glossary(
        self,
        room: RoomState,
        db: Session,
        target_lang: str,
    ) -> DomainGlossaryMatcher:
        key = (room.source_language, target_lang)
        if key not in room.glossary_cache:
            room.glossary_cache[key] = DomainGlossaryMatcher.from_db(
                db=db,
                domain_id=room.domain_id,
                source_lang=room.source_language,
                target_lang=target_lang,
            )
        return room.glossary_cache[key]

    async def broadcast_room_event(self, classroom_id: UUID, payload: dict) -> None:
        room = self._rooms.get(classroom_id)
        if not room:
            return

        if room.teacher_ws is not None:
            try:
                await room.teacher_ws.send_json(payload)
            except Exception:
                pass

        for target_lang, sockets in list(room.students_by_lang.items()):
            dead_sockets: list[WebSocket] = []
            for ws in list(sockets):
                try:
                    await ws.send_json(payload)
                except Exception:
                    dead_sockets.append(ws)
            for ws in dead_sockets:
                self.disconnect_student(classroom_id, target_lang, ws)

    async def process_and_broadcast_text(
        self,
        classroom_id: UUID,
        original_text: str,
        db: Session,
    ) -> None:
        room = self._rooms.get(classroom_id)
        clean = original_text.strip()
        if not room or not clean:
            return

        room.context_history.append(clean)
        timestamp = datetime.now(timezone.utc).isoformat()
        collected_terms: list[dict[str, str]] = []

        if room.teacher_ws is not None:
            try:
                await room.teacher_ws.send_json(
                    {
                        "type": "transcript",
                        "original_text": clean,
                        "source_lang": room.source_language,
                        "timestamp": timestamp,
                    }
                )
            except Exception:
                pass

        active_languages = list(room.students_by_lang.keys())
        if not active_languages:
            session_summarizer.add_utterance(
                classroom_id=str(classroom_id),
                text=clean,
                matched_terms=None,
            )
            return

        translator = await self.get_translator()

        for target_lang in active_languages:
            sockets = list(room.students_by_lang.get(target_lang, set()))
            if not sockets:
                continue

            glossary = self._get_glossary(room, db, target_lang)
            result = await asyncio.to_thread(
                translator.translate,
                clean,
                room.source_language,
                target_lang,
                glossary,
            )

            if result.matched_terms:
                collected_terms.extend(result.matched_terms)

            payload = {
                "type": "subtitle",
                "original_text": result.original_text,
                "translated_text": result.translated_text,
                "source_lang": result.source_lang,
                "target_lang": result.target_lang,
                "matched_terms": result.matched_terms,
                "timestamp": timestamp,
            }

            dead_sockets: list[WebSocket] = []
            for ws in sockets:
                try:
                    await ws.send_json(payload)
                except Exception:
                    dead_sockets.append(ws)

            for ws in dead_sockets:
                self.disconnect_student(classroom_id, target_lang, ws)

        session_summarizer.add_utterance(
            classroom_id=str(classroom_id),
            text=clean,
            matched_terms=collected_terms,
        )


manager = ClassroomConnectionManager()


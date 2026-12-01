import asyncio
import secrets
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.models.classroom import Classroom, ClassroomParticipant, Domain, RoomStatus
from app.models.user import User, UserRole
from app.schemas.classroom import (
    ClassroomCreate,
    ClassroomJoin,
    ClassroomResponse,
    ClassroomSummaryResponse,
    DomainResponse,
    ParticipantResponse,
    TargetLanguageUpdate,
)
from app.services.glossary_matcher import DomainGlossaryMatcher
from app.services.summarizer import session_summarizer
from app.websockets.manager import manager

router = APIRouter(tags=["Classrooms & Domains"])

ROOM_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _generate_unique_room_code(db: Session, length: int = 6) -> str:
    for _ in range(10):
        code = "".join(secrets.choice(ROOM_CODE_ALPHABET) for _ in range(length))
        exists = db.scalar(select(Classroom.id).where(Classroom.room_code == code))
        if not exists:
            return code
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Failed to generate a unique room code. Please retry.",
    )


@router.get("/domains", response_model=list[DomainResponse])
def list_domains(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[Domain]:
    return list(db.scalars(select(Domain).order_by(Domain.name)).all())


@router.post("/classrooms", response_model=ClassroomResponse, status_code=status.HTTP_201_CREATED)
def create_classroom(
    payload: ClassroomCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.TEACHER, UserRole.ADMIN)),
) -> Classroom:
    domain = db.get(Domain, payload.domain_id)
    if not domain:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Domain not found.")

    classroom = Classroom(
        title=payload.title.strip(),
        room_code=_generate_unique_room_code(db),
        host_id=current_user.id,
        domain_id=domain.id,
        source_language=payload.source_language.lower().strip(),
        status=RoomStatus.IDLE,
    )
    db.add(classroom)
    db.commit()
    db.refresh(classroom)
    return classroom


@router.get("/classrooms", response_model=list[ClassroomResponse])
def list_my_classrooms(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Classroom]:
    if current_user.role == UserRole.TEACHER:
        stmt = select(Classroom).where(Classroom.host_id == current_user.id).order_by(Classroom.created_at.desc())
        return list(db.scalars(stmt).all())

    if current_user.role == UserRole.ADMIN:
        return list(db.scalars(select(Classroom).order_by(Classroom.created_at.desc())).all())

    stmt = (
        select(Classroom)
        .join(ClassroomParticipant, ClassroomParticipant.classroom_id == Classroom.id)
        .where(ClassroomParticipant.user_id == current_user.id)
        .order_by(Classroom.created_at.desc())
    )
    return list(db.scalars(stmt).all())


@router.post("/classrooms/join", response_model=ParticipantResponse, status_code=status.HTTP_200_OK)
def join_classroom(
    payload: ClassroomJoin,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
) -> ClassroomParticipant:
    code = payload.room_code.upper().strip()
    classroom = db.scalar(select(Classroom).where(Classroom.room_code == code))
    if not classroom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid room code.")
    if classroom.status == RoomStatus.ENDED:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This classroom session has ended.")

    target_lang = (payload.target_language or current_user.preferred_language).lower().strip()

    existing = db.scalar(
        select(ClassroomParticipant).where(
            ClassroomParticipant.classroom_id == classroom.id,
            ClassroomParticipant.user_id == current_user.id,
        )
    )
    if existing:
        existing.target_language = target_lang
        db.commit()
        db.refresh(existing)
        return existing

    participant = ClassroomParticipant(
        classroom_id=classroom.id,
        user_id=current_user.id,
        target_language=target_lang,
    )
    db.add(participant)
    db.commit()
    db.refresh(participant)
    return participant


@router.get("/classrooms/{classroom_id}", response_model=ClassroomResponse)
def get_classroom(
    classroom_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Classroom:
    classroom = db.get(Classroom, classroom_id)
    if not classroom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found.")

    if current_user.role == UserRole.ADMIN or classroom.host_id == current_user.id:
        return classroom

    membership = db.scalar(
        select(ClassroomParticipant.id).where(
            ClassroomParticipant.classroom_id == classroom.id,
            ClassroomParticipant.user_id == current_user.id,
        )
    )
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not a member of this classroom.",
        )
    return classroom


@router.post("/classrooms/{classroom_id}/start", response_model=ClassroomResponse)
def start_classroom(
    classroom_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.TEACHER, UserRole.ADMIN)),
) -> Classroom:
    classroom = db.get(Classroom, classroom_id)
    if not classroom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found.")
    if current_user.role != UserRole.ADMIN and classroom.host_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the host teacher can start this room.")
    if classroom.status == RoomStatus.ENDED:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot restart an ended classroom.")

    classroom.status = RoomStatus.LIVE
    db.commit()
    db.refresh(classroom)
    return classroom


@router.post("/classrooms/{classroom_id}/stop", response_model=ClassroomResponse)
async def stop_classroom(
    classroom_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.TEACHER, UserRole.ADMIN)),
) -> Classroom:
    classroom = db.get(Classroom, classroom_id)
    if not classroom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found.")
    if current_user.role != UserRole.ADMIN and classroom.host_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the host teacher can stop this room.")

    summary_result = session_summarizer.generate_summary(str(classroom.id), max_bullets=5)
    classroom.summary = summary_result["summary_text"] or None
    classroom.key_terms = summary_result["key_terms"]
    classroom.status = RoomStatus.ENDED
    db.commit()
    db.refresh(classroom)

    await manager.broadcast_room_event(
        classroom.id,
        {
            "type": "session_summary",
            "bullets": summary_result["bullets"],
            "key_terms": summary_result["key_terms"],
            "utterance_count": summary_result["utterance_count"],
            "summary_text": summary_result["summary_text"],
        },
    )
    session_summarizer.clear(str(classroom.id))
    return classroom


@router.get("/classrooms/{classroom_id}/summary", response_model=ClassroomSummaryResponse)
async def get_classroom_summary(
    classroom_id: UUID,
    target_lang: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ClassroomSummaryResponse:
    classroom = db.get(Classroom, classroom_id)
    if not classroom:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Classroom not found.")

    is_host_or_admin = current_user.role == UserRole.ADMIN or classroom.host_id == current_user.id
    participant = None
    if not is_host_or_admin:
        participant = db.scalar(
            select(ClassroomParticipant).where(
                ClassroomParticipant.classroom_id == classroom.id,
                ClassroomParticipant.user_id == current_user.id,
            )
        )
        if not participant:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not a member of this classroom.",
            )

    if classroom.status == RoomStatus.LIVE:
        data = session_summarizer.generate_summary(str(classroom.id), max_bullets=5)
        bullets = data["bullets"]
        key_terms = data["key_terms"]
        utterance_count = data["utterance_count"]
    else:
        raw = classroom.summary or ""
        bullets = [
            line[2:].strip() if line.startswith("- ") else line.strip()
            for line in raw.splitlines()
            if line.strip()
        ]
        key_terms = classroom.key_terms or []
        utterance_count = len(bullets)

    resolved_lang = (
        target_lang
        or (participant.target_language if participant else classroom.source_language)
    ).lower().strip()

    translated_bullets = list(bullets)
    if resolved_lang and resolved_lang != classroom.source_language and bullets:
        translator = await manager.get_translator()
        glossary = DomainGlossaryMatcher.from_db(
            db=db,
            domain_id=classroom.domain_id,
            source_lang=classroom.source_language,
            target_lang=resolved_lang,
        )
        translated_bullets = []
        for bullet in bullets:
            res = await asyncio.to_thread(
                translator.translate,
                bullet,
                classroom.source_language,
                resolved_lang,
                glossary,
            )
            translated_bullets.append(res.translated_text)

    return ClassroomSummaryResponse(
        classroom_id=classroom.id,
        status=classroom.status,
        bullets=translated_bullets,
        original_bullets=bullets,
        key_terms=key_terms,
        utterance_count=utterance_count,
    )


@router.patch("/classrooms/{classroom_id}/language", response_model=ParticipantResponse)
def update_target_language(
    classroom_id: UUID,
    payload: TargetLanguageUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
) -> ClassroomParticipant:
    participant = db.scalar(
        select(ClassroomParticipant).where(
            ClassroomParticipant.classroom_id == classroom_id,
            ClassroomParticipant.user_id == current_user.id,
        )
    )
    if not participant:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You have not joined this classroom.")

    participant.target_language = payload.target_language.lower().strip()
    db.commit()
    db.refresh(participant)
    return participant
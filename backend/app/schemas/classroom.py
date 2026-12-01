from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.classroom import RoomStatus


class DomainResponse(BaseModel):
    id: UUID
    name: str
    slug: str
    description: str | None

    model_config = ConfigDict(from_attributes=True)


class ClassroomCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    domain_id: UUID
    source_language: str = Field(default="en", min_length=2, max_length=10)


class ClassroomJoin(BaseModel):
    room_code: str = Field(..., min_length=6, max_length=12)
    target_language: str | None = Field(default=None, min_length=2, max_length=10)


class TargetLanguageUpdate(BaseModel):
    target_language: str = Field(..., min_length=2, max_length=10)


class ParticipantResponse(BaseModel):
    id: UUID
    classroom_id: UUID
    user_id: UUID
    target_language: str
    joined_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ClassroomResponse(BaseModel):
    id: UUID
    title: str
    room_code: str
    host_id: UUID
    domain_id: UUID
    source_language: str
    status: RoomStatus
    summary: str | None = None
    key_terms: list[str] | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ClassroomSummaryResponse(BaseModel):
    classroom_id: UUID
    status: RoomStatus
    bullets: list[str]
    original_bullets: list[str]
    key_terms: list[str]
    utterance_count: int

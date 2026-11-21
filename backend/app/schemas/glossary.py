from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class GlossaryTermCreate(BaseModel):
    domain_id: UUID
    source_term: str = Field(..., min_length=1, max_length=255)
    target_term: str = Field(..., min_length=1, max_length=255)
    source_lang: str = Field(..., min_length=2, max_length=10)
    target_lang: str = Field(..., min_length=2, max_length=10)
    context_note: str | None = None


class GlossaryTermResponse(BaseModel):
    id: UUID
    domain_id: UUID
    source_term: str
    target_term: str
    source_lang: str
    target_lang: str
    context_note: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DatasetUploadSummary(BaseModel):
    filename: str
    domain_id: UUID
    total_rows_read: int
    valid_unique_rows: int
    skipped_invalid_rows: int
    upserted_rows: int
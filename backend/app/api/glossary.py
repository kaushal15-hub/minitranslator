from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.models.classroom import Domain
from app.models.glossary import GlossaryTerm
from app.models.user import User, UserRole
from app.schemas.glossary import DatasetUploadSummary, GlossaryTermResponse
from app.services.dataset_ingestion import ingest_glossary_dataset

router = APIRouter(prefix="/glossary", tags=["Glossary & Datasets"])


@router.post("/upload", response_model=DatasetUploadSummary, status_code=status.HTTP_200_OK)
async def upload_dataset(
    domain_id: UUID = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> DatasetUploadSummary:
    domain = db.get(Domain, domain_id)
    if not domain:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Domain not found.")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")

    summary = ingest_glossary_dataset(
        db=db,
        domain_id=domain.id,
        uploaded_by=current_user.id,
        filename=file.filename or "upload.csv",
        content=content,
    )
    return DatasetUploadSummary(
        filename=file.filename or "upload.csv",
        domain_id=domain.id,
        **summary,
    )


@router.get("/{domain_id}", response_model=list[GlossaryTermResponse])
def list_glossary_terms(
    domain_id: UUID,
    source_lang: str | None = Query(default=None),
    target_lang: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[GlossaryTerm]:
    stmt = select(GlossaryTerm).where(GlossaryTerm.domain_id == domain_id)
    if source_lang:
        stmt = stmt.where(GlossaryTerm.source_lang == source_lang.lower().strip())
    if target_lang:
        stmt = stmt.where(GlossaryTerm.target_lang == target_lang.lower().strip())
    stmt = stmt.order_by(GlossaryTerm.source_term)
    return list(db.scalars(stmt).all())


@router.delete("/{term_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_glossary_term(
    term_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> None:
    term = db.get(GlossaryTerm, term_id)
    if not term:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Glossary term not found.")
    db.delete(term)
    db.commit()
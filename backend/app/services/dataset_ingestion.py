import io
import json
from pathlib import Path
from uuid import UUID

import pandas as pd
from fastapi import HTTPException, status
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.models.glossary import GlossaryTerm

REQUIRED_COLUMNS = {"source_term", "target_term", "source_lang", "target_lang"}
ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".json", ".txt"}


def _load_dataframe(filename: str, content: bytes) -> pd.DataFrame:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )

    try:
        if ext == ".csv":
            return pd.read_csv(io.BytesIO(content), dtype=str)
        if ext == ".xlsx":
            return pd.read_excel(io.BytesIO(content), dtype=str, engine="openpyxl")
        if ext == ".json":
            raw = json.loads(content.decode("utf-8"))
            if isinstance(raw, dict) and "terms" in raw:
                raw = raw["terms"]
            if not isinstance(raw, list):
                raise ValueError("JSON root must be a list of term objects.")
            return pd.DataFrame(raw, dtype=str)
        # .txt: auto-detect delimiter (tab, pipe, or comma)
        text = content.decode("utf-8")
        first_line = text.splitlines()[0] if text.splitlines() else ""
        sep = "\t" if "\t" in first_line else ("|" if "|" in first_line else ",")
        return pd.read_csv(io.StringIO(text), sep=sep, dtype=str)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to parse {filename}: {exc}",
        )


def ingest_glossary_dataset(
    db: Session,
    domain_id: UUID,
    uploaded_by: UUID,
    filename: str,
    content: bytes,
) -> dict[str, int]:
    df = _load_dataframe(filename, content)
    df.columns = [str(col).strip().lower() for col in df.columns]

    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Missing required columns: {', '.join(sorted(missing))}",
        )

    total_rows = len(df)
    deduped: dict[tuple[str, str, str], dict[str, object]] = {}
    skipped_invalid = 0

    for row in df.to_dict(orient="records"):
        source_term = str(row.get("source_term") or "").strip()
        target_term = str(row.get("target_term") or "").strip()
        source_lang = str(row.get("source_lang") or "").strip().lower()
        target_lang = str(row.get("target_lang") or "").strip().lower()
        context_note_raw = row.get("context_note")
        context_note = (
            str(context_note_raw).strip()
            if context_note_raw is not None and pd.notna(context_note_raw) and str(context_note_raw).strip()
            else None
        )

        if not source_term or not target_term or not source_lang or not target_lang:
            skipped_invalid += 1
            continue
        if source_term.lower() == "nan" or target_term.lower() == "nan":
            skipped_invalid += 1
            continue

        norm_key = source_term.lower()
        deduped[(norm_key, source_lang, target_lang)] = {
            "domain_id": domain_id,
            "source_term": source_term[:255],
            "source_term_normalized": norm_key[:255],
            "target_term": target_term[:255],
            "source_lang": source_lang[:10],
            "target_lang": target_lang[:10],
            "context_note": context_note,
            "uploaded_by": uploaded_by,
        }

    records = list(deduped.values())
    if records:
        stmt = pg_insert(GlossaryTerm).values(records)
        stmt = stmt.on_conflict_do_update(
            constraint="uq_glossary_domain_term_langs",
            set_={
                "source_term": stmt.excluded.source_term,
                "target_term": stmt.excluded.target_term,
                "context_note": stmt.excluded.context_note,
                "uploaded_by": stmt.excluded.uploaded_by,
            },
        )
        db.execute(stmt)
        db.commit()

    return {
        "total_rows_read": total_rows,
        "valid_unique_rows": len(records),
        "skipped_invalid_rows": skipped_invalid,
        "upserted_rows": len(records),
    }
from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.classroom import Domain

DEFAULT_DOMAINS = [
    ("General", "general", "Everyday conversation and general lectures."),
    ("Engineering", "engineering", "Mechanical, civil, electrical, and industrial engineering."),
    ("Medical", "medical", "Clinical medicine, anatomy, pharmacology, and healthcare."),
    ("Legal", "legal", "Contracts, statutory law, compliance, and courtroom proceedings."),
    ("Technology", "technology", "Software engineering, AI/ML, cloud, and cybersecurity."),
]


def seed() -> None:
    db = SessionLocal()
    try:
        inserted = 0
        for name, slug, desc in DEFAULT_DOMAINS:
            exists = db.scalar(select(Domain).where(Domain.slug == slug))
            if not exists:
                db.add(Domain(name=name, slug=slug, description=desc))
                inserted += 1
        db.commit()
        print(f"Domain seed complete. Inserted {inserted} new domain(s).")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
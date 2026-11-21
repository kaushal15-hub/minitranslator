from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.user import User, UserRole

ADMIN_EMAIL = "admin@platform.local"
ADMIN_PASS = "AdminPass123!"


def seed_admin() -> None:
    db = SessionLocal()
    try:
        exists = db.scalar(select(User).where(User.email == ADMIN_EMAIL))
        if exists:
            print(f"Admin already exists: {ADMIN_EMAIL}")
            return
        admin = User(
            email=ADMIN_EMAIL,
            full_name="System Admin",
            hashed_password=hash_password(ADMIN_PASS),
            role=UserRole.ADMIN,
            preferred_language="en",
        )
        db.add(admin)
        db.commit()
        print(f"Admin created -> email: {ADMIN_EMAIL} | password: {ADMIN_PASS}")
    finally:
        db.close()


if __name__ == "__main__":
    seed_admin()
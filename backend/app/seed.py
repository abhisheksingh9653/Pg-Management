import sys
from sqlalchemy.orm import Session
from app.config import settings
from app.database import Base, SessionLocal, engine
from app.models.user import User
from app.utils.security import hash_password


def seed_admin_user(db: Session) -> User:
    """Ensure the default PG Owner / Admin user exists using .env credentials."""
    existing_user = (
        db.query(User)
        .filter(
            (User.username == settings.ADMIN_USERNAME) | (User.email == settings.ADMIN_EMAIL)
        )
        .first()
    )
    if existing_user:
        return existing_user

    admin_user = User(
        username=settings.ADMIN_USERNAME,
        email=settings.ADMIN_EMAIL,
        password_hash=hash_password(settings.ADMIN_PASSWORD),
        is_active=True,
    )
    db.add(admin_user)
    db.commit()
    db.refresh(admin_user)
    print(f"[SEED] Admin user '{admin_user.username}' created.")
    return admin_user


def main():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        user = seed_admin_user(db)
        print(f"[SEED] Ready. Admin user: {user.username} ({user.email})")
    finally:
        db.close()


if __name__ == "__main__":
    main()

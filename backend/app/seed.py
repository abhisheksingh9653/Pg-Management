import sys
from sqlalchemy.orm import Session
from app.config import settings
from app.database import Base, SessionLocal, engine
from app.models.user import User
from app.utils.security import hash_password


def seed_admin_user(db: Session) -> User:
    """Create the initial admin user from environment variables if not already present."""
    existing_user = (
        db.query(User)
        .filter(
            (User.username == settings.ADMIN_USERNAME) | (User.email == settings.ADMIN_EMAIL)
        )
        .first()
    )

    if existing_user:
        print(f"[SEED] Admin user '{existing_user.username}' already exists (ID: {existing_user.id}). Skipping creation.")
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

    print(f"[SEED] Initial admin user created successfully:")
    print(f"       Username: {admin_user.username}")
    print(f"       Email:    {admin_user.email}")
    print(f"       Password: {settings.ADMIN_PASSWORD} (from .env)")
    return admin_user


def run_seed():
    """Initializes tables and seeds the admin user."""
    print("=" * 60)
    print("Initializing database tables...")
    Base.metadata.create_all(bind=engine)
    print("Database tables initialized successfully.")

    db: Session = SessionLocal()
    try:
        seed_admin_user(db)
        print("=" * 60)
        print("Database seed completed successfully.")
    except Exception as e:
        db.rollback()
        print(f"[ERROR] Database seeding failed: {e}", file=sys.stderr)
        raise
    finally:
        db.close()


if __name__ == "__main__":
    run_seed()

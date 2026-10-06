import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models.user import User
from app.models.pg import PG
from app.utils.security import hash_password, create_access_token

# SQLite in-memory test database with StaticPool for thread-safety
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

test_engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def db_session():
    connection = test_engine.connect()
    transaction = connection.begin()
    session = TestingSessionLocal(bind=connection)

    yield session

    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def test_user(db_session):
    user = (
        db_session.query(User)
        .filter(User.username == "testowner")
        .first()
    )
    if not user:
        user = User(
            username="testowner",
            email="owner@testpg.com",
            password_hash=hash_password("Password@123"),
            is_active=True,
        )
        db_session.add(user)
        db_session.commit()
        db_session.refresh(user)
    return user


@pytest.fixture
def auth_headers(test_user):
    token = create_access_token({"sub": str(test_user.id), "username": test_user.username, "email": test_user.email})
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def test_pg(db_session, test_user):
    pg = (
        db_session.query(PG)
        .filter(PG.owner_id == test_user.id, PG.name == "Seeded Test PG")
        .first()
    )
    if not pg:
        pg = PG(
            name="Seeded Test PG",
            city="Bengaluru",
            address="123 Test Street, Koramangala",
            contact_number="9876543210",
            status="active",
            owner_id=test_user.id,
        )
        db_session.add(pg)
        db_session.commit()
        db_session.refresh(pg)
    return pg

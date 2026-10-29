import uuid
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token, get_password_hash
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.institution import Institution
from app.models.user import User, UserRole

# In-memory SQLite for testing
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

test_engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

TEST_PASSWORD = "password123"
_HASHED_TEST_PASSWORD = None


def get_cached_test_password_hash() -> str:
    global _HASHED_TEST_PASSWORD
    if _HASHED_TEST_PASSWORD is None:
        _HASHED_TEST_PASSWORD = get_password_hash(TEST_PASSWORD)
    return _HASHED_TEST_PASSWORD


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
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
def test_institution(db_session) -> Institution:
    inst = Institution(
        id=uuid.uuid4(),
        name="Apex University",
        code="APEX-UNIV",
    )
    db_session.add(inst)
    db_session.flush()
    return inst


@pytest.fixture
def other_institution(db_session) -> Institution:
    inst = Institution(
        id=uuid.uuid4(),
        name="Horizon Institute",
        code="HORIZON-INST",
    )
    db_session.add(inst)
    db_session.flush()
    return inst


@pytest.fixture
def admin_user(db_session, test_institution) -> User:
    user = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="admin@apex.edu",
        full_name="Apex Administrator",
        role=UserRole.INSTITUTION_ADMIN.value,
        hashed_password=get_cached_test_password_hash(),
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def teacher_user(db_session, test_institution) -> User:
    user = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="teacher@apex.edu",
        full_name="Prof. Alan Turing",
        role=UserRole.TEACHER.value,
        hashed_password=get_cached_test_password_hash(),
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def student_user(db_session, test_institution) -> User:
    user = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="student@apex.edu",
        full_name="Alice Student",
        role=UserRole.STUDENT.value,
        roll_number="CS-2026-001",
        hashed_password=get_cached_test_password_hash(),
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def inactive_user(db_session, test_institution) -> User:
    user = User(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        email="inactive@apex.edu",
        full_name="Inactive Person",
        role=UserRole.STUDENT.value,
        roll_number="CS-2026-999",
        hashed_password=get_cached_test_password_hash(),
        is_active=False,
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def other_institution_user(db_session, other_institution) -> User:
    user = User(
        id=uuid.uuid4(),
        institution_id=other_institution.id,
        email="teacher@horizon.edu",
        full_name="Prof. Grace Hopper",
        role=UserRole.TEACHER.value,
        hashed_password=get_cached_test_password_hash(),
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


def create_token_headers_for_user(user: User) -> dict:
    role_str = user.role.value if isinstance(user.role, UserRole) else str(user.role)
    token = create_access_token(
        data={
            "sub": str(user.id),
            "institution_id": str(user.institution_id),
            "role": role_str,
        }
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def admin_token_headers(admin_user) -> dict:
    return create_token_headers_for_user(admin_user)


@pytest.fixture
def teacher_token_headers(teacher_user) -> dict:
    return create_token_headers_for_user(teacher_user)


@pytest.fixture
def student_token_headers(student_user) -> dict:
    return create_token_headers_for_user(student_user)


@pytest.fixture
def other_institution_token_headers(other_institution_user) -> dict:
    return create_token_headers_for_user(other_institution_user)


@pytest.fixture
def inactive_token_headers(inactive_user) -> dict:
    return create_token_headers_for_user(inactive_user)

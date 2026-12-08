import os
import tempfile
from pathlib import Path

# Point the app at a throwaway database *before* app modules are imported.
_TMP_DIR = Path(tempfile.mkdtemp(prefix="cc-test-"))
TEST_DB_URL = f"sqlite:///{(_TMP_DIR / 'test.db').as_posix()}"
os.environ["CC_DATABASE_URL"] = TEST_DB_URL
os.environ["CC_ENVIRONMENT"] = "test"
UPLOAD_DIR = _TMP_DIR / "uploads"
os.environ["CC_UPLOAD_DIR"] = str(UPLOAD_DIR)

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parent.parent
CSRF = {"X-Requested-With": "campus-connection"}

PASSWORDS = {"admin": "Admin@1234", "faculty": "Faculty@1234", "student": "Student@1234"}
ADMIN = "admin@campus.local"
FACULTY_CSE = "faculty.cse@campus.local"
FACULTY_MBA = "faculty.mba@campus.local"
STUDENT_CSE = "student.cse@campus.local"
STUDENT_ECE = "student.ece@campus.local"
STUDENT_MBA = "student.mba@campus.local"
STUDENT_BCA = "student.bca@campus.local"


def password_for(email: str) -> str:
    return PASSWORDS[email.split("@")[0].split(".")[0]]


def alembic_config(url: str) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    return cfg


@pytest.fixture(scope="session", autouse=True)
def migrated_db():
    """Build the test schema with the real migrations, then seed once."""
    command.upgrade(alembic_config(TEST_DB_URL), "head")
    from app.db import SessionLocal
    from app.demo_documents import seed_demo_documents
    from app.demo_users import seed_demo_users
    from app.seed import seed_academics

    with SessionLocal() as db:
        seed_academics(db)
        seed_demo_users(db)
        from app.demo_users import seed_demo_profiles

        seed_demo_profiles(db)
        seed_demo_documents(db)
        from app.demo_announcements import seed_demo_announcements

        seed_demo_announcements(db)
        db.commit()
    yield


@pytest.fixture(autouse=True)
def _reset_login_throttle():
    from app.auth.deps import get_login_throttle

    get_login_throttle().reset()
    yield


@pytest.fixture
def db():
    from app.db import SessionLocal

    with SessionLocal() as session:
        yield session


@pytest.fixture
def isolated_db(tmp_path):
    """A separate, freshly migrated and seeded database for tests that change
    the academic structure, so they can't affect other tests. Yields a
    session factory; the app uses this database while the fixture is active."""
    from sqlalchemy.orm import sessionmaker

    from app.db import get_db, make_engine
    from app.demo_users import seed_demo_users
    from app.main import app
    from app.seed import seed_academics

    url = f"sqlite:///{(tmp_path / 'isolated.db').as_posix()}"
    command.upgrade(alembic_config(url), "head")
    engine = make_engine(url)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with factory() as s:
        seed_academics(s)
        seed_demo_users(s)
        s.commit()

    def _get_db():
        s = factory()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _get_db
    try:
        yield factory
    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()


@pytest.fixture
def ids(db):
    from tests.helpers import Ids

    return Ids(db)


@pytest.fixture
def client():
    """Anonymous client that sends the CSRF header like the real frontend."""
    from app.main import app

    with TestClient(app, headers=CSRF) as c:
        yield c


@pytest.fixture
def login_as():
    """Factory: ``login_as(email)`` returns a client with a fresh session cookie."""
    from app.main import app

    clients: list[TestClient] = []

    def _login(email: str, password: str | None = None) -> TestClient:
        c = TestClient(app, headers=CSRF)
        c.__enter__()
        clients.append(c)
        res = c.post("/api/auth/login", json={"email": email, "password": password or password_for(email)})
        assert res.status_code == 200, res.text
        return c

    yield _login
    for c in clients:
        c.__exit__(None, None, None)

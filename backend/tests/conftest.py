import os
import re
import tempfile
from urllib.parse import unquote

os.environ["ENVIRONMENT"] = "testing"
os.environ["DEBUG"] = "true"
os.environ["DATABASE_URL"] = "sqlite:///./unused-test.db"
os.environ["JWT_SECRET"] = "testing-secret-that-is-long-enough-for-hs256"
os.environ["EMAIL_BACKEND"] = "console"
os.environ["FRONTEND_BASE_URL"] = "http://localhost:3000"
os.environ["BCRYPT_ROUNDS"] = "4"
os.environ["UPLOAD_DIR"] = tempfile.mkdtemp(prefix="viralpilot-test-uploads-")
os.environ["AI_PROVIDER"] = "mock"
os.environ["SOCIAL_PROVIDER_MODE"] = "mock"
os.environ["PUBLISHER_WORKER_ENABLED"] = "false"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.core.database import Base, get_db  # noqa: E402
from app.core.email import outbox  # noqa: E402
from app.core.rate_limit import limiter  # noqa: E402
from app.main import app  # noqa: E402

limiter.enabled = False

DEFAULT_PASSWORD = "ViralPilot2026!"


@pytest.fixture()
def db_engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture()
def session_factory(db_engine):
    return sessionmaker(bind=db_engine, autoflush=False, autocommit=False, expire_on_commit=False)


@pytest.fixture()
def client(db_engine, session_factory):
    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    outbox.clear()
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    outbox.clear()


def register_payload(
    email: str = "owner@example.com",
    password: str = DEFAULT_PASSWORD,
    full_name: str = "Owner One",
    organization_name: str = "Acme Studio",
) -> dict:
    return {
        "full_name": full_name,
        "email": email,
        "password": password,
        "organization_name": organization_name,
        "accept_terms": True,
    }


def register(client: TestClient, **overrides) -> dict:
    response = client.post("/api/v1/auth/register", json=register_payload(**overrides))
    return response


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def token_from_outbox(subject_fragment: str) -> str:
    for message in reversed(outbox.messages):
        if subject_fragment.lower() in message.subject.lower():
            match = re.search(r"token=([A-Za-z0-9_%\-]+)", message.text_body)
            if match:
                return unquote(match.group(1))
    raise AssertionError(f"No email found containing subject fragment: {subject_fragment}")

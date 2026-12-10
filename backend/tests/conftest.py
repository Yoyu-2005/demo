import os
import tempfile
from functools import partial
from pathlib import Path

# Configure the environment before the application is imported. Real .env values never apply to tests.
_TMP = Path(tempfile.mkdtemp(prefix="claimclear-test-"))
os.environ.update(
    DATABASE_URL=f"sqlite:///{(_TMP / 'test.db').as_posix()}",
    JWT_SECRET="test-only-secret-0123456789-0123456789",
    LLM_PROVIDER="mock",
    GEMINI_API_KEY="",
    UPLOAD_DIR=str(_TMP / "uploads"),
    SAMPLE_DOCS_DIR=str(_TMP / "sample_docs"),
    MAX_UPLOAD_MB="1",
    CORS_ORIGINS="http://localhost:5173",
    LOG_LEVEL="WARNING",
)

import bcrypt  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import seed as seed_module  # noqa: E402

# Cheap hashing keeps the suite fast; production uses bcrypt's default cost.
bcrypt.gensalt = partial(bcrypt.gensalt, rounds=4)


@pytest.fixture(autouse=True)
def database():
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def seeded():
    """Users and policies from the demo seed (no claims)."""
    with SessionLocal() as session:
        users = seed_module.seed_users(session)
        policies = seed_module.seed_policies(session, users, seed_module.clock.today())
        session.commit()
        return {
            "users": {email: user.id for email, user in users.items()},
            "policies": {number: policy.id for number, policy in policies.items()},
        }


@pytest.fixture
def login(client: TestClient, seeded):
    def _login(email: str = "priya@demo.in") -> dict[str, str]:
        response = client.post("/api/v1/auth/login", json={"email": email, "password": "Demo@1234"})
        assert response.status_code == 200, response.text
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    return _login

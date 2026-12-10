import os
import tempfile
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

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db.base import Base  # noqa: E402
from app.db.session import engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def database():
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)

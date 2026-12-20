"""Shared pytest fixtures configuring isolated temp SQLite DB & private temp storage."""

import io
import os
import tempfile
from pathlib import Path

import pytest
from PIL import Image

# Configure safe test env BEFORE importing app modules
_TMP_DIR = tempfile.mkdtemp(prefix="civicsense_test_")
os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMP_DIR) / 'test.db'}"
os.environ["LOCAL_STORAGE_PATH"] = str(Path(_TMP_DIR) / "storage")
os.environ["VISION_BACKEND"] = "mock"
os.environ["LLM_ENABLED"] = "false"
os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ["SECRET_KEY"] = "test-secret-key-at-least-32-characters-long"
os.environ["MEDIA_SIGNING_SECRET"] = "test-media-signing-secret-32-chars-long"

from fastapi.testclient import TestClient  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models.department import Department  # noqa: E402
from app.models.enums import IssueCategory, UserRole  # noqa: E402
from app.models.user import User  # noqa: E402


@pytest.fixture(autouse=True)
def reset_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        for slug, name, cats in [
            ("roads", "Roads & Pavement Maintenance", [IssueCategory.POTHOLE.value]),
            ("sanitation", "Sanitation & Waste Management", [IssueCategory.GARBAGE.value]),
            ("electrical", "Street Lighting & Electrical", [IssueCategory.STREETLIGHT.value]),
            ("water", "Water Supply & Drainage", [IssueCategory.WATER_LEAK.value]),
            ("general", "General Triage Queue", [IssueCategory.OTHER.value]),
        ]:
            db.add(Department(slug=slug, name=name, supported_categories=cats))
        db.add(
            User(
                email="admin@test.local",
                password_hash=hash_password("TestPass123!"),
                role=UserRole.ADMIN.value,
                display_name="Test Admin",
            )
        )
        db.commit()
    finally:
        db.close()
    yield


@pytest.fixture()
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture()
def sample_jpeg_bytes() -> bytes:
    img = Image.new("RGB", (320, 240), color=(90, 120, 110))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()

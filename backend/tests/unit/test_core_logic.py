"""Unit tests for core pure-Python logic: state machine, routing, image sanitizer, duplicates."""

import io

import pytest
from PIL import Image

from app.core.errors import ConflictError, PayloadTooLargeError, ValidationDomainError
from app.core.security import (
    generate_tracking_token,
    sign_media_url_params,
    verify_media_signature,
    verify_tracking_token,
)
from app.services.duplicate_service import (
    compute_duplicate_score,
    haversine_meters,
    trigram_similarity,
)
from app.services.image_service import (
    compute_dhash,
    hamming_distance_hex,
    sanitize_uploaded_image,
)
from app.services.routing_service import decide_routing
from app.services.workflow_service import validate_transition


def test_tracking_token_roundtrip():
    raw, digest = generate_tracking_token()
    assert raw != digest
    assert verify_tracking_token(raw, digest) is True
    assert verify_tracking_token("wrong-token", digest) is False


def test_signed_media_url_verification():
    exp, sig = sign_media_url_params("abc-123", "my-secret", expire_seconds=60)
    assert verify_media_signature("abc-123", exp, sig, "my-secret") is True
    assert verify_media_signature("other-id", exp, sig, "my-secret") is False
    assert verify_media_signature("abc-123", exp - 120, sig, "my-secret") is False


def test_valid_and_invalid_status_transitions():
    validate_transition("submitted", "under_review")
    validate_transition("submitted", "assigned")
    validate_transition("in_progress", "resolved", note="Patched pothole")

    with pytest.raises(ConflictError):
        validate_transition("submitted", "resolved")

    with pytest.raises(ConflictError):
        validate_transition("rejected", "in_progress")

    with pytest.raises(ValidationDomainError):
        validate_transition("submitted", "rejected", note="no")


def test_routing_rules_deterministic():
    r1 = decide_routing("pothole", "pothole", 0.9)
    assert r1.department_slug == "roads"
    assert r1.needs_manual_review is False

    r2 = decide_routing("pothole", "garbage", 0.85)
    assert r2.department_slug == "roads"
    assert r2.needs_manual_review is True

    r3 = decide_routing("other", "pothole", 0.25)
    assert r3.department_slug == "general"
    assert r3.needs_manual_review is True


def test_image_sanitizer_strips_exif_and_resizes():
    img = Image.new("RGB", (2400, 1200), color=(40, 100, 120))
    exif = img.getexif()
    exif[271] = "FakePhoneBrand"
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif.tobytes())

    sanitized = sanitize_uploaded_image(buf.getvalue(), max_bytes=5 * 1024 * 1024, max_edge=1600)
    assert sanitized.mime_type == "image/jpeg"
    assert max(sanitized.width, sanitized.height) == 1600
    assert sanitized.exif_stripped is True

    with Image.open(io.BytesIO(sanitized.data)) as out_img:
        assert len(out_img.getexif()) == 0


def test_image_sanitizer_rejects_bad_and_oversized():
    with pytest.raises(ValidationDomainError):
        sanitize_uploaded_image(b"not-an-image", max_bytes=1024 * 1024)

    with pytest.raises(PayloadTooLargeError):
        sanitize_uploaded_image(b"x" * 2048, max_bytes=1024)


def test_dhash_and_duplicate_scoring():
    img1 = Image.new("RGB", (100, 100), color=(20, 40, 60))
    img2 = Image.new("RGB", (100, 100), color=(22, 42, 62))
    h1, h2 = compute_dhash(img1), compute_dhash(img2)
    assert hamming_distance_hex(h1, h2) == 0

    dist = haversine_meters(17.4435, 78.3772, 17.4437, 78.3774)
    assert 20 < dist < 40

    text_sim = trigram_similarity("large pothole near college gate", "deep pothole near college")
    assert text_sim > 0.35

    score, signals = compute_duplicate_score(
        distance_m=dist, radius_m=50.0, same_category=True, text_sim=text_sim, phash_distance=2
    )
    assert score >= 0.60
    assert len(signals["reasons"]) >= 3

"""Report creation, background AI enrichment, and response serialization helpers."""

import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.llm.gemini import GeminiTextAssistAdapter
from app.adapters.storage import StorageBackend
from app.adapters.vision import get_vision_adapter
from app.core.config import Settings
from app.core.security import (
    generate_ticket_code,
    generate_tracking_token,
    sign_media_url_params,
)
from app.db.session import SessionLocal
from app.models.assignment import Assignment
from app.models.department import Department
from app.models.enums import (
    AssignmentVia,
    MediaKind,
    PredictionMode,
    PredictionStatus,
    ReportSource,
    ReportStatus,
)
from app.models.media import Media
from app.models.prediction import Prediction
from app.models.report import Report
from app.models.status_event import StatusEvent
from app.schemas.report import (
    DepartmentOut,
    MediaOut,
    PredictionOut,
    StatusEventOut,
)
from app.services.duplicate_service import find_and_store_duplicates
from app.services.image_service import sanitize_uploaded_image
from app.services.routing_service import decide_routing

logger = logging.getLogger(__name__)


def build_signed_media_url(media_id: uuid.UUID, settings: Settings) -> str:
    """Return an expiring HMAC-signed API URL for streaming a private image."""
    exp, sig = sign_media_url_params(
        str(media_id), settings.media_signing_secret, settings.media_url_expire_seconds
    )
    return f"{settings.api_v1_prefix}/media/{media_id}?exp={exp}&sig={sig}"


def serialize_media(media: Media, settings: Settings) -> MediaOut:
    return MediaOut(
        id=media.id,
        kind=media.kind,
        mime_type=media.mime_type,
        width=media.width,
        height=media.height,
        size_bytes=media.size_bytes,
        url=build_signed_media_url(media.id, settings),
        created_at=media.created_at,
    )


def serialize_prediction(pred: Prediction | None) -> PredictionOut | None:
    if pred is None:
        return None
    return PredictionOut(
        id=pred.id,
        status=pred.status,
        mode=pred.mode,
        model_version=pred.model_version,
        suggested_category=pred.suggested_category,
        label=pred.label,
        confidence=pred.confidence,
        needs_review=pred.needs_review,
        summary=pred.summary,
        boxes=pred.boxes or [],
        inference_ms=pred.inference_ms,
        error_code=pred.error_code,
        created_at=pred.created_at,
        completed_at=pred.completed_at,
    )


def serialize_event(
    event: StatusEvent,
    settings: Settings,
) -> StatusEventOut:
    ev_url = (
        build_signed_media_url(event.evidence_media_id, settings)
        if event.evidence_media_id
        else None
    )
    return StatusEventOut(
        id=event.id,
        actor_role=event.actor_role,
        old_status=event.old_status,
        new_status=event.new_status,
        note=event.note,
        is_public=event.is_public,
        evidence_url=ev_url,
        created_at=event.created_at,
    )


def serialize_department(dept: Department | None) -> DepartmentOut | None:
    if dept is None:
        return None
    return DepartmentOut.model_validate(dept)


def _unique_ticket_code(db: Session) -> str:
    for _ in range(10):
        code = generate_ticket_code()
        if db.scalar(select(Report.id).where(Report.ticket_code == code)) is None:
            return code
    return f"CS-{uuid.uuid4().hex[:8].upper()}"


def save_report_photo(
    db: Session,
    report_id: uuid.UUID,
    raw_bytes: bytes,
    kind: MediaKind,
    storage: StorageBackend,
    settings: Settings,
) -> Media:
    """Sanitize, store privately, and register uploaded image metadata."""
    sanitized = sanitize_uploaded_image(
        raw_bytes=raw_bytes,
        max_bytes=settings.max_upload_bytes,
        key_prefix=kind.value,
    )
    storage.save(sanitized.object_key, sanitized.data, sanitized.mime_type)

    media = Media(
        report_id=report_id,
        kind=kind.value,
        object_key=sanitized.object_key,
        storage_backend=storage.name,
        mime_type=sanitized.mime_type,
        size_bytes=sanitized.size_bytes,
        width=sanitized.width,
        height=sanitized.height,
        sha256=sanitized.sha256,
        phash=sanitized.phash,
        exif_stripped=sanitized.exif_stripped,
    )
    db.add(media)
    db.flush()
    return media


def create_citizen_report(
    db: Session,
    *,
    category: str,
    description: str,
    latitude: float,
    longitude: float,
    location_accuracy_m: float | None,
    location_label: str,
    consent_accepted: bool,
    photo_bytes: bytes,
    idempotency_key: str | None,
    storage: StorageBackend,
    settings: Settings,
) -> tuple[Report, str, Department | None]:
    """Create a persisted citizen ticket atomically (no AI blocking on submission)."""
    raw_token, token_hash = generate_tracking_token()
    ticket_code = _unique_ticket_code(db)

    # Initial deterministic routing by citizen-selected category so ticket is immediately structured
    route = decide_routing(user_category=category)
    dept = db.scalar(select(Department).where(Department.slug == route.department_slug))

    report = Report(
        ticket_code=ticket_code,
        tracking_token_hash=token_hash,
        category=route.effective_category,
        user_category=category,
        description=description.strip(),
        geom=(latitude, longitude),
        latitude=latitude,
        longitude=longitude,
        location_accuracy_m=location_accuracy_m,
        location_label=location_label.strip(),
        status=ReportStatus.SUBMITTED.value,
        current_department_id=dept.id if dept else None,
        source=ReportSource.CITIZEN.value,
        idempotency_key=idempotency_key or None,
        consent_accepted=consent_accepted,
    )
    db.add(report)
    db.flush()

    # Validate, EXIF-strip, resize, hash, and store photo privately
    try:
        media = save_report_photo(
            db=db,
            report_id=report.id,
            raw_bytes=photo_bytes,
            kind=MediaKind.SUBMISSION,
            storage=storage,
            settings=settings,
        )
    except Exception:
        db.rollback()
        raise

    db.add(
        StatusEvent(
            report_id=report.id,
            actor_role="citizen",
            old_status=None,
            new_status=ReportStatus.SUBMITTED.value,
            note="Report received with photo and confirmed location pin.",
            is_public=True,
        )
    )
    if dept is not None:
        db.add(
            Assignment(
                report_id=report.id,
                department_id=dept.id,
                assigned_via=AssignmentVia.RULE.value,
                reason=route.reason,
            )
        )

    # Record initial DB-tracked pending prediction job (never lost silently!)
    db.add(
        Prediction(
            report_id=report.id,
            status=PredictionStatus.PENDING.value,
            mode=PredictionMode.REAL.value
            if settings.vision_backend == "yolo"
            else PredictionMode.MOCK.value,
            model_version=settings.cv_model_version
            if settings.vision_backend == "yolo"
            else "mock-v0",
            needs_review=True,
            summary="Queued for automated triage assistance.",
            boxes=[],
        )
    )

    db.commit()
    db.refresh(report)
    # Keep media object_key handy for enrichment without extra query
    _ = media.id
    return report, raw_token, dept


def run_report_enrichment(
    report_id: uuid.UUID,
    storage: StorageBackend,
    settings: Settings,
) -> None:
    """Isolated background enrichment: CV inference + optional LLM + duplicate search.

    Failures here NEVER break or delete the ticket; errors are recorded on Prediction.
    """
    db = SessionLocal()
    try:
        report = db.get(Report, report_id)
        if report is None:
            return

        pred = db.scalar(
            select(Prediction)
            .where(Prediction.report_id == report.id)
            .order_by(Prediction.created_at.desc())
        )
        if pred is None:
            pred = Prediction(
                report_id=report.id,
                status=PredictionStatus.RUNNING.value,
                mode=PredictionMode.REAL.value
                if settings.vision_backend == "yolo"
                else PredictionMode.MOCK.value,
                model_version="pending",
                needs_review=True,
                boxes=[],
            )
            db.add(pred)
        else:
            pred.status = PredictionStatus.RUNNING.value
        db.commit()

        # Load sanitized submission image
        media = db.scalar(
            select(Media)
            .where(Media.report_id == report.id, Media.kind == MediaKind.SUBMISSION.value)
            .order_by(Media.created_at.asc())
        )
        image_bytes = storage.read(media.object_key) if media else b""

        # 1. Computer vision suggestion (mock or real YOLO)
        adapter = get_vision_adapter(settings)
        vision_res = adapter.predict(
            image_bytes=image_bytes,
            user_category=report.user_category,
            description=report.description,
        )

        suggested_cat = vision_res.suggested_category
        confidence = vision_res.confidence
        needs_review = vision_res.needs_review
        summary = vision_res.summary

        # 2. Optional Gemini text assist (ONLY if explicitly enabled & ambiguous)
        if suggested_cat is None and settings.llm_enabled:
            llm = GeminiTextAssistAdapter(settings)
            llm_out = llm.classify(report.description)
            if llm_out is not None:
                suggested_cat = llm_out.category
                confidence = llm_out.confidence
                needs_review = True  # Always require human review for text-only LLM assist
                summary = f"[Optional LLM assist] {llm_out.summary}"

        # 3. Persist prediction record honestly
        pred.status = (
            PredictionStatus.FAILED.value
            if vision_res.error_code
            else PredictionStatus.COMPLETED.value
        )
        pred.mode = vision_res.mode
        pred.model_version = vision_res.model_version
        pred.suggested_category = suggested_cat
        pred.label = vision_res.label
        pred.confidence = confidence
        pred.needs_review = needs_review
        pred.summary = summary
        pred.boxes = vision_res.boxes
        pred.inference_ms = vision_res.inference_ms
        pred.error_code = vision_res.error_code
        pred.completed_at = datetime.now(UTC)

        if suggested_cat:
            report.ai_suggested_category = suggested_cat

        # 4. Run duplicate candidate detection (PostGIS + pg_trgm + dHash)
        find_and_store_duplicates(
            db=db,
            report=report,
            settings=settings,
            submission_phash=media.phash if media else None,
        )

        db.commit()
    except Exception as exc:
        logger.exception("Report enrichment failed safely for %s: %s", report_id, exc)
        db.rollback()
        try:
            pred = db.scalar(
                select(Prediction)
                .where(Prediction.report_id == report_id)
                .order_by(Prediction.created_at.desc())
            )
            if pred is not None:
                pred.status = PredictionStatus.FAILED.value
                pred.needs_review = True
                pred.error_code = type(exc).__name__
                pred.summary = (
                    "Automated triage failed safely; ticket remains open for manual review."
                )
                pred.completed_at = datetime.now(UTC)
                db.commit()
        except Exception:
            db.rollback()
    finally:
        db.close()

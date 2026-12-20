"""Citizen-facing report submission, tracking, prediction, and reopen endpoints."""

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    Header,
    Query,
    Request,
    UploadFile,
    status,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.storage import StorageBackend
from app.api.deps import authorize_report_access, get_storage
from app.core.config import Settings, get_settings
from app.core.errors import PayloadTooLargeError, ValidationDomainError
from app.core.rate_limit import limiter
from app.db.session import get_db
from app.models.audit_log import AuditLog
from app.models.enums import IssueCategory, MediaKind, ReportStatus
from app.models.report import Report
from app.models.status_event import StatusEvent
from app.schemas.report import (
    CitizenReportDetail,
    NearbySummaryOut,
    PredictionOut,
    ReportCreateResponse,
    StatusEventOut,
)
from app.services.duplicate_service import nearby_open_summary
from app.services.report_service import (
    create_citizen_report,
    run_report_enrichment,
    save_report_photo,
    serialize_department,
    serialize_event,
    serialize_media,
    serialize_prediction,
)
from app.services.workflow_service import validate_transition

router = APIRouter(prefix="/reports", tags=["Citizen Reports"])


async def _read_upload_limited(upload: UploadFile, max_bytes: int) -> bytes:
    """Read uploaded bytes in chunks and abort immediately if exceeding max_bytes."""
    chunks: list[bytes] = []
    total = 0
    chunk_size = 64 * 1024
    while True:
        chunk = await upload.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            max_mb = round(max_bytes / (1024 * 1024), 1)
            raise PayloadTooLargeError(f"Uploaded file exceeds the {max_mb} MB limit.")
        chunks.append(chunk)
    return b"".join(chunks)


@router.get("/nearby-summary", response_model=NearbySummaryOut)
@limiter.limit("30/minute")
def get_nearby_summary(
    request: Request,  # noqa: ARG001 - required by slowapi
    lat: float = Query(..., ge=-90.0, le=90.0),
    lon: float = Query(..., ge=-180.0, le=180.0),
    radius_m: float = Query(default=50.0, ge=10.0, le=500.0),
    db: Session = Depends(get_db),
) -> NearbySummaryOut:
    """Privacy-safe count of open reports near a map pin (no photos or PII exposed)."""
    total, categories = nearby_open_summary(db, lat=lat, lon=lon, radius_m=radius_m)
    msg = (
        f"{total} open report(s) already exist within {int(radius_m)} m. "
        "Please still submit if this is a distinct issue."
        if total > 0
        else f"No open reports found within {int(radius_m)} m."
    )
    return NearbySummaryOut(
        radius_meters=radius_m, open_count=total, categories=categories, message=msg
    )


@router.post("", response_model=ReportCreateResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("10/minute")
async def create_report(
    request: Request,  # noqa: ARG001 - required by slowapi
    background_tasks: BackgroundTasks,
    photo: UploadFile = File(...),
    category: IssueCategory = Form(...),
    description: str = Form(default="", max_length=1500),
    latitude: float = Form(..., ge=-90.0, le=90.0),
    longitude: float = Form(..., ge=-180.0, le=180.0),
    location_accuracy_m: float | None = Form(default=None, ge=0.0, le=10000.0),
    location_label: str = Form(default="", max_length=200),
    consent_accepted: bool = Form(default=False),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
    settings: Settings = Depends(get_settings),
) -> ReportCreateResponse:
    if not consent_accepted:
        raise ValidationDomainError(
            "Please accept the privacy & non-emergency notice before submitting.",
            code="consent_required",
        )

    # Idempotency replay protection (safe retry on unstable mobile networks)
    if idempotency_key:
        clean_key = idempotency_key.strip()[:128]
        existing = db.scalar(select(Report).where(Report.idempotency_key == clean_key))
        if existing is not None:
            return ReportCreateResponse(
                id=existing.id,
                ticket_code=existing.ticket_code,
                tracking_token="(already-issued-on-original-request)",
                tracking_path=f"/track/{existing.ticket_code}",
                status=existing.status,
                category=existing.category,
                department=serialize_department(existing.department),
                message="Duplicate submission ignored safely (idempotent replay).",
            )
    else:
        clean_key = None

    raw_bytes = await _read_upload_limited(photo, settings.max_upload_bytes)
    report, raw_token, dept = create_citizen_report(
        db=db,
        category=category.value,
        description=description,
        latitude=latitude,
        longitude=longitude,
        location_accuracy_m=location_accuracy_m,
        location_label=location_label,
        consent_accepted=consent_accepted,
        photo_bytes=raw_bytes,
        idempotency_key=clean_key,
        storage=storage,
        settings=settings,
    )

    # Run isolated AI triage & duplicate candidate scan asynchronously (never blocks 201)
    background_tasks.add_task(run_report_enrichment, report.id, storage, settings)

    return ReportCreateResponse(
        id=report.id,
        ticket_code=report.ticket_code,
        tracking_token=raw_token,
        tracking_path=f"/track/{report.ticket_code}?token={raw_token}",
        status=report.status,
        category=report.category,
        department=serialize_department(dept),
    )


@router.get("/{ticket_code}", response_model=CitizenReportDetail)
@limiter.limit("30/minute")
def get_report(
    request: Request,  # noqa: ARG001
    access: tuple[Report, bool] = Depends(authorize_report_access),
    settings: Settings = Depends(get_settings),
) -> CitizenReportDetail:
    report, is_admin = access
    visible_events = [
        serialize_event(ev, settings) for ev in report.status_events if is_admin or ev.is_public
    ]
    latest_pred = report.predictions[0] if report.predictions else None

    return CitizenReportDetail(
        id=report.id,
        ticket_code=report.ticket_code,
        category=report.category,
        user_category=report.user_category,
        ai_suggested_category=report.ai_suggested_category,
        description=report.description,
        location_label=report.location_label,
        latitude=report.latitude,
        longitude=report.longitude,
        location_accuracy_m=report.location_accuracy_m,
        status=report.status,
        department_name=report.department.name if report.department else None,
        source=report.source,
        media=[serialize_media(m, settings) for m in report.media_items],
        latest_prediction=serialize_prediction(latest_pred),
        events=visible_events,
        created_at=report.created_at,
        updated_at=report.updated_at,
    )


@router.get("/{ticket_code}/events", response_model=list[StatusEventOut])
def get_report_events(
    access: tuple[Report, bool] = Depends(authorize_report_access),
    settings: Settings = Depends(get_settings),
) -> list[StatusEventOut]:
    report, is_admin = access
    return [
        serialize_event(ev, settings) for ev in report.status_events if is_admin or ev.is_public
    ]


@router.get("/{ticket_code}/prediction", response_model=PredictionOut | None)
def get_report_prediction(
    access: tuple[Report, bool] = Depends(authorize_report_access),
) -> PredictionOut | None:
    report, _ = access
    latest = report.predictions[0] if report.predictions else None
    return serialize_prediction(latest)


@router.post("/{ticket_code}/reopen-request", response_model=StatusEventOut)
@limiter.limit("5/minute")
async def request_reopen(
    request: Request,  # noqa: ARG001
    reason: str = Form(..., min_length=5, max_length=1000),
    evidence: UploadFile | None = File(default=None),
    access: tuple[Report, bool] = Depends(authorize_report_access),
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
    settings: Settings = Depends(get_settings),
) -> StatusEventOut:
    report, _ = access
    validate_transition(report.status, ReportStatus.REOPENED.value, note=reason)

    evidence_media_id = None
    if evidence is not None and evidence.filename:
        raw_bytes = await _read_upload_limited(evidence, settings.max_upload_bytes)
        saved = save_report_photo(
            db=db,
            report_id=report.id,
            raw_bytes=raw_bytes,
            kind=MediaKind.REOPEN_EVIDENCE,
            storage=storage,
            settings=settings,
        )
        evidence_media_id = saved.id

    old_status = report.status
    report.status = ReportStatus.REOPENED.value
    event = StatusEvent(
        report_id=report.id,
        actor_role="citizen",
        old_status=old_status,
        new_status=ReportStatus.REOPENED.value,
        note=reason.strip(),
        is_public=True,
        evidence_media_id=evidence_media_id,
    )
    db.add(event)
    db.add(
        AuditLog(
            actor_id=None,
            action="reopen_requested",
            entity_type="report",
            entity_id=report.id,
            before_state={"status": old_status},
            after_state={"status": ReportStatus.REOPENED.value, "reason": reason.strip()},
        )
    )
    db.commit()
    db.refresh(event)
    return serialize_event(event, settings)

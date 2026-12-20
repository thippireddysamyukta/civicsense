"""Admin operations endpoints: stats, filtered queue, detail, overrides, dup review, bbox map."""

import math
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Query, UploadFile
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.adapters.storage import StorageBackend
from app.api.deps import get_storage, require_admin
from app.core.config import Settings, get_settings
from app.core.errors import NotFoundError, PayloadTooLargeError, ValidationDomainError
from app.db.session import get_db
from app.models.assignment import Assignment
from app.models.audit_log import AuditLog
from app.models.department import Department
from app.models.duplicate import DuplicateCandidate
from app.models.enums import (
    AssignmentVia,
    DuplicateReviewState,
    IssueCategory,
    MediaKind,
    ReportStatus,
)
from app.models.prediction import Prediction
from app.models.report import Report
from app.models.status_event import StatusEvent
from app.models.user import User
from app.schemas.report import (
    AdminReportDetail,
    AdminReportSummary,
    AdminStatsOut,
    AssignmentOut,
    AssignmentUpdateRequest,
    AuditLogOut,
    CategoryUpdateRequest,
    DepartmentOut,
    DuplicateCandidateOut,
    DuplicateReviewRequest,
    PaginatedResponse,
    StatusEventOut,
)
from app.services.report_service import (
    run_report_enrichment,
    save_report_photo,
    serialize_department,
    serialize_event,
    serialize_media,
    serialize_prediction,
)
from app.services.workflow_service import allowed_next_statuses, validate_transition

router = APIRouter(
    prefix="/admin", tags=["Admin Operations"], dependencies=[Depends(require_admin)]
)

MAX_BBOX_SPAN_DEG = 5.0


def _get_report_or_404(db: Session, report_id: uuid.UUID) -> Report:
    report = db.get(Report, report_id)
    if report is None:
        raise NotFoundError("Report not found.")
    return report


@router.get("/departments", response_model=list[DepartmentOut])
def list_departments(db: Session = Depends(get_db)) -> list[DepartmentOut]:
    depts = db.scalars(
        select(Department).where(Department.is_active.is_(True)).order_by(Department.name)
    ).all()
    return [DepartmentOut.model_validate(d) for d in depts]


@router.get("/stats", response_model=AdminStatsOut)
def get_stats(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AdminStatsOut:
    total = db.scalar(select(func.count(Report.id))) or 0

    by_status = {
        str(row[0]): int(row[1])
        for row in db.execute(
            select(Report.status, func.count(Report.id)).group_by(Report.status)
        ).all()
    }
    by_category = {
        str(row[0]): int(row[1])
        for row in db.execute(
            select(Report.category, func.count(Report.id)).group_by(Report.category)
        ).all()
    }
    by_source = {
        str(row[0]): int(row[1])
        for row in db.execute(
            select(Report.source, func.count(Report.id)).group_by(Report.source)
        ).all()
    }

    # Reports whose latest prediction needs human review
    reports_all = db.scalars(select(Report)).all()
    needs_review_count = sum(
        1 for r in reports_all if r.predictions and r.predictions[0].needs_review
    )
    pending_dups = (
        db.scalar(
            select(func.count(DuplicateCandidate.id)).where(
                DuplicateCandidate.review_state == DuplicateReviewState.CANDIDATE.value
            )
        )
        or 0
    )

    return AdminStatsOut(
        total=total,
        by_status=by_status,
        by_category=by_category,
        by_source=by_source,
        needs_review_count=needs_review_count,
        pending_duplicates_count=pending_dups,
        vision_backend=settings.vision_backend,
        llm_enabled=settings.llm_enabled,
    )


@router.get("/reports", response_model=PaginatedResponse[AdminReportSummary])
def list_reports(
    status: ReportStatus | None = Query(default=None),
    category: IssueCategory | None = Query(default=None),
    department: str | None = Query(default=None),
    source: str | None = Query(default=None),
    needs_review: bool | None = Query(default=None),
    q: str | None = Query(default=None, max_length=120),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedResponse[AdminReportSummary]:
    stmt = select(Report)
    if status is not None:
        stmt = stmt.where(Report.status == status.value)
    if category is not None:
        stmt = stmt.where(Report.category == category.value)
    if source is not None:
        stmt = stmt.where(Report.source == source)
    if department is not None:
        dept = db.scalar(select(Department).where(Department.slug == department))
        if dept is None:
            return PaginatedResponse(
                items=[], total=0, page=page, page_size=page_size, total_pages=0
            )
        stmt = stmt.where(Report.current_department_id == dept.id)
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Report.ticket_code.ilike(pattern),
                Report.description.ilike(pattern),
                Report.location_label.ilike(pattern),
            )
        )

    stmt = stmt.order_by(Report.created_at.desc())
    reports = db.scalars(stmt).all()

    # Optional in-Python filter on latest prediction needs_review flag
    if needs_review is not None:
        reports = [
            r
            for r in reports
            if (bool(r.predictions[0].needs_review) if r.predictions else True) == needs_review
        ]

    total = len(reports)
    start = (page - 1) * page_size
    page_rows = reports[start : start + page_size]

    # Duplicate counts for visible page
    page_ids = [r.id for r in page_rows]
    dup_counts: dict[uuid.UUID, int] = {}
    if page_ids:
        for row in db.execute(
            select(DuplicateCandidate.report_id, func.count(DuplicateCandidate.id))
            .where(
                DuplicateCandidate.report_id.in_(page_ids),
                DuplicateCandidate.review_state == DuplicateReviewState.CANDIDATE.value,
            )
            .group_by(DuplicateCandidate.report_id)
        ).all():
            dup_counts[row[0]] = int(row[1])

    items: list[AdminReportSummary] = []
    for r in page_rows:
        latest = r.predictions[0] if r.predictions else None
        items.append(
            AdminReportSummary(
                id=r.id,
                ticket_code=r.ticket_code,
                category=r.category,
                user_category=r.user_category,
                ai_suggested_category=r.ai_suggested_category,
                status=r.status,
                source=r.source,
                location_label=r.location_label,
                latitude=r.latitude,
                longitude=r.longitude,
                department_slug=r.department.slug if r.department else None,
                department_name=r.department.name if r.department else None,
                needs_review=latest.needs_review if latest else True,
                ai_confidence=latest.confidence if latest else None,
                ai_mode=latest.mode if latest else None,
                duplicate_count=dup_counts.get(r.id, 0),
                created_at=r.created_at,
                updated_at=r.updated_at,
            )
        )

    total_pages = math.ceil(total / page_size) if total else 0
    return PaginatedResponse(
        items=items, total=total, page=page, page_size=page_size, total_pages=total_pages
    )


@router.get("/reports/{report_id}", response_model=AdminReportDetail)
def get_report_detail(
    report_id: uuid.UUID,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AdminReportDetail:
    report = _get_report_or_404(db, report_id)
    latest_pred = report.predictions[0] if report.predictions else None

    dup_rows = db.scalars(
        select(DuplicateCandidate)
        .where(DuplicateCandidate.report_id == report.id)
        .order_by(DuplicateCandidate.similarity_score.desc())
    ).all()
    duplicates = [
        DuplicateCandidateOut(
            id=d.id,
            canonical_id=d.canonical_id,
            canonical_ticket_code=d.canonical_report.ticket_code,
            canonical_status=d.canonical_report.status,
            canonical_category=d.canonical_report.category,
            canonical_location_label=d.canonical_report.location_label,
            canonical_description=d.canonical_report.description,
            distance_m=d.distance_m,
            similarity_score=d.similarity_score,
            match_signals=d.match_signals,
            review_state=d.review_state,
            reviewed_at=d.reviewed_at,
        )
        for d in dup_rows
    ]

    audits = db.scalars(
        select(AuditLog)
        .where(AuditLog.entity_type == "report", AuditLog.entity_id == report.id)
        .order_by(AuditLog.created_at.desc())
        .limit(50)
    ).all()

    return AdminReportDetail(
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
        events=[serialize_event(ev, settings) for ev in report.status_events],
        assignments=[
            AssignmentOut(
                id=a.id,
                department=serialize_department(a.department),  # type: ignore[arg-type]
                assigned_via=a.assigned_via,
                reason=a.reason,
                assigned_at=a.assigned_at,
            )
            for a in report.assignments
        ],
        duplicates=duplicates,
        audit_logs=[
            AuditLogOut(
                id=a.id,
                action=a.action,
                entity_type=a.entity_type,
                before_state=a.before_state,
                after_state=a.after_state,
                created_at=a.created_at,
            )
            for a in audits
        ],
        allowed_next_statuses=allowed_next_statuses(report.status),
        created_at=report.created_at,
        updated_at=report.updated_at,
    )


@router.patch("/reports/{report_id}", response_model=AdminReportDetail)
def update_report_category(
    report_id: uuid.UUID,
    payload: CategoryUpdateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AdminReportDetail:
    report = _get_report_or_404(db, report_id)
    old_category = report.category
    report.category = payload.category.value

    db.add(
        AuditLog(
            actor_id=admin.id,
            action="category_override",
            entity_type="report",
            entity_id=report.id,
            before_state={"category": old_category},
            after_state={"category": payload.category.value, "reason": payload.reason},
        )
    )
    db.add(
        StatusEvent(
            report_id=report.id,
            actor_id=admin.id,
            actor_role=admin.role,
            old_status=report.status,
            new_status=report.status,
            note=(
                f"Category corrected from '{old_category}' to '{payload.category.value}': "
                f"{payload.reason}"
            ),
            is_public=False,
        )
    )
    db.commit()
    return get_report_detail(report_id, db=db, settings=settings)


@router.patch("/reports/{report_id}/assignment", response_model=AdminReportDetail)
def assign_department(
    report_id: uuid.UUID,
    payload: AssignmentUpdateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AdminReportDetail:
    report = _get_report_or_404(db, report_id)
    dept = db.scalar(select(Department).where(Department.slug == payload.department_slug))
    if dept is None:
        raise NotFoundError(f"Department '{payload.department_slug}' not found.")

    old_dept_id = str(report.current_department_id) if report.current_department_id else None
    report.current_department_id = dept.id

    db.add(
        Assignment(
            report_id=report.id,
            department_id=dept.id,
            assigned_by_id=admin.id,
            assigned_via=AssignmentVia.ADMIN.value,
            reason=payload.reason.strip(),
        )
    )
    db.add(
        AuditLog(
            actor_id=admin.id,
            action="department_assigned",
            entity_type="report",
            entity_id=report.id,
            before_state={"department_id": old_dept_id},
            after_state={"department_slug": dept.slug, "reason": payload.reason.strip()},
        )
    )
    if report.status in {
        ReportStatus.SUBMITTED.value,
        ReportStatus.UNDER_REVIEW.value,
        ReportStatus.REOPENED.value,
    }:
        old_status = report.status
        report.status = ReportStatus.ASSIGNED.value
        db.add(
            StatusEvent(
                report_id=report.id,
                actor_id=admin.id,
                actor_role=admin.role,
                old_status=old_status,
                new_status=ReportStatus.ASSIGNED.value,
                note=f"Assigned to {dept.name}. {payload.reason.strip()}".strip(),
                is_public=True,
            )
        )
    db.commit()
    return get_report_detail(report_id, db=db, settings=settings)


@router.patch("/reports/{report_id}/status", response_model=StatusEventOut)
async def update_status(
    report_id: uuid.UUID,
    new_status: ReportStatus = Form(...),
    note: str = Form(default="", max_length=1000),
    is_public: bool = Form(default=True),
    evidence: UploadFile | None = File(default=None),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
    settings: Settings = Depends(get_settings),
) -> StatusEventOut:
    report = _get_report_or_404(db, report_id)
    validate_transition(report.status, new_status.value, note=note)

    evidence_media_id = None
    if evidence is not None and evidence.filename:
        raw_bytes = await evidence.read(settings.max_upload_bytes + 1)
        if len(raw_bytes) > settings.max_upload_bytes:
            raise PayloadTooLargeError(f"Evidence image exceeds {settings.max_upload_mb} MB limit.")
        media = save_report_photo(
            db=db,
            report_id=report.id,
            raw_bytes=raw_bytes,
            kind=MediaKind.RESOLUTION_EVIDENCE,
            storage=storage,
            settings=settings,
        )
        evidence_media_id = media.id

    old_status = report.status
    report.status = new_status.value
    event = StatusEvent(
        report_id=report.id,
        actor_id=admin.id,
        actor_role=admin.role,
        old_status=old_status,
        new_status=new_status.value,
        note=note.strip() or f"Status updated to {new_status.value.replace('_', ' ')}.",
        is_public=is_public,
        evidence_media_id=evidence_media_id,
    )
    db.add(event)
    db.add(
        AuditLog(
            actor_id=admin.id,
            action="status_changed",
            entity_type="report",
            entity_id=report.id,
            before_state={"status": old_status},
            after_state={"status": new_status.value, "is_public": is_public},
        )
    )
    db.commit()
    db.refresh(event)
    return serialize_event(event, settings)


@router.get("/reports/{report_id}/duplicates", response_model=list[DuplicateCandidateOut])
def get_report_duplicates(
    report_id: uuid.UUID, db: Session = Depends(get_db)
) -> list[DuplicateCandidateOut]:
    _get_report_or_404(db, report_id)
    rows = db.scalars(
        select(DuplicateCandidate)
        .where(DuplicateCandidate.report_id == report_id)
        .order_by(DuplicateCandidate.similarity_score.desc())
    ).all()
    return [
        DuplicateCandidateOut(
            id=d.id,
            canonical_id=d.canonical_id,
            canonical_ticket_code=d.canonical_report.ticket_code,
            canonical_status=d.canonical_report.status,
            canonical_category=d.canonical_report.category,
            canonical_location_label=d.canonical_report.location_label,
            canonical_description=d.canonical_report.description,
            distance_m=d.distance_m,
            similarity_score=d.similarity_score,
            match_signals=d.match_signals,
            review_state=d.review_state,
            reviewed_at=d.reviewed_at,
        )
        for d in rows
    ]


@router.patch("/reports/{report_id}/duplicates/{dup_id}", response_model=DuplicateCandidateOut)
def review_duplicate(
    report_id: uuid.UUID,
    dup_id: uuid.UUID,
    payload: DuplicateReviewRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> DuplicateCandidateOut:
    dup = db.scalar(
        select(DuplicateCandidate).where(
            DuplicateCandidate.id == dup_id,
            DuplicateCandidate.report_id == report_id,
        )
    )
    if dup is None:
        raise NotFoundError("Duplicate candidate not found.")

    old_state = dup.review_state
    dup.review_state = payload.review_state.value
    dup.reviewed_by_id = admin.id
    dup.reviewed_at = datetime.now(UTC)

    db.add(
        AuditLog(
            actor_id=admin.id,
            action=f"duplicate_{payload.review_state.value}",
            entity_type="report",
            entity_id=report_id,
            before_state={"duplicate_id": str(dup_id), "review_state": old_state},
            after_state={
                "duplicate_id": str(dup_id),
                "canonical_id": str(dup.canonical_id),
                "review_state": payload.review_state.value,
            },
        )
    )
    db.commit()
    db.refresh(dup)
    return DuplicateCandidateOut(
        id=dup.id,
        canonical_id=dup.canonical_id,
        canonical_ticket_code=dup.canonical_report.ticket_code,
        canonical_status=dup.canonical_report.status,
        canonical_category=dup.canonical_report.category,
        canonical_location_label=dup.canonical_report.location_label,
        canonical_description=dup.canonical_report.description,
        distance_m=dup.distance_m,
        similarity_score=dup.similarity_score,
        match_signals=dup.match_signals,
        review_state=dup.review_state,
        reviewed_at=dup.reviewed_at,
    )


@router.post("/reports/{report_id}/retry-analysis")
def retry_analysis(
    report_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
    settings: Settings = Depends(get_settings),
) -> dict:
    report = _get_report_or_404(db, report_id)
    # Mark a new pending prediction so UI shows queued state immediately
    db.add(
        Prediction(
            report_id=report.id,
            status="pending",
            mode="real" if settings.vision_backend == "yolo" else "mock",
            model_version=settings.cv_model_version
            if settings.vision_backend == "yolo"
            else "mock-v0",
            needs_review=True,
            summary="Re-queued for automated triage analysis.",
            boxes=[],
        )
    )
    db.commit()
    background_tasks.add_task(run_report_enrichment, report.id, storage, settings)
    return {"status": "queued", "report_id": str(report.id)}


@router.get("/map")
def get_admin_map(
    bbox: str | None = Query(
        default=None,
        description="Bounding box: min_lon,min_lat,max_lon,max_lat",
    ),
    status: ReportStatus | None = Query(default=None),
    category: IssueCategory | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict:
    """Return GeoJSON FeatureCollection for Leaflet admin map with bounded bbox validation."""
    stmt = select(Report)
    if bbox:
        parts = bbox.split(",")
        if len(parts) != 4:
            raise ValidationDomainError(
                "bbox must have 4 comma-separated floats: min_lon,min_lat,max_lon,max_lat",
                code="invalid_bbox",
            )
        try:
            min_lon, min_lat, max_lon, max_lat = (float(p.strip()) for p in parts)
        except ValueError as exc:
            raise ValidationDomainError(
                "bbox values must be valid numbers.", code="invalid_bbox"
            ) from exc
        if min_lon >= max_lon or min_lat >= max_lat:
            raise ValidationDomainError(
                "bbox min values must be less than max values.", code="invalid_bbox"
            )
        if (max_lon - min_lon) > MAX_BBOX_SPAN_DEG or (max_lat - min_lat) > MAX_BBOX_SPAN_DEG:
            raise ValidationDomainError(
                f"bbox area exceeds maximum allowed span ({MAX_BBOX_SPAN_DEG} degrees). Zoom in.",
                code="bbox_too_large",
            )
        stmt = stmt.where(
            Report.longitude >= min_lon,
            Report.longitude <= max_lon,
            Report.latitude >= min_lat,
            Report.latitude <= max_lat,
        )

    if status is not None:
        stmt = stmt.where(Report.status == status.value)
    if category is not None:
        stmt = stmt.where(Report.category == category.value)

    rows = db.scalars(stmt.order_by(Report.created_at.desc()).limit(500)).all()
    features = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [r.longitude, r.latitude]},
            "properties": {
                "id": str(r.id),
                "ticket_code": r.ticket_code,
                "category": r.category,
                "status": r.status,
                "source": r.source,
                "location_label": r.location_label,
                "department_name": r.department.name if r.department else None,
                "created_at": r.created_at.isoformat(),
            },
        }
        for r in rows
    ]
    return {"type": "FeatureCollection", "features": features}

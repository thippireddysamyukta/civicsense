"""Report, prediction, duplicate, department, and pagination schemas."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import DuplicateReviewState, IssueCategory, ReportStatus


class PaginatedResponse[T](BaseModel):
    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int


class DepartmentOut(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    description: str
    supported_categories: list[str]

    model_config = {"from_attributes": True}


class MediaOut(BaseModel):
    id: uuid.UUID
    kind: str
    mime_type: str
    width: int
    height: int
    size_bytes: int
    url: str
    created_at: datetime


class PredictionBox(BaseModel):
    x1: float = Field(ge=0.0, le=1.0)
    y1: float = Field(ge=0.0, le=1.0)
    x2: float = Field(ge=0.0, le=1.0)
    y2: float = Field(ge=0.0, le=1.0)
    label: str
    confidence: float = Field(ge=0.0, le=1.0)


class PredictionOut(BaseModel):
    id: uuid.UUID
    status: str
    mode: str
    model_version: str
    suggested_category: str | None
    label: str | None
    confidence: float | None
    needs_review: bool
    summary: str | None
    boxes: list[PredictionBox] = Field(default_factory=list)
    inference_ms: int | None
    error_code: str | None
    disclaimer: str = "Model score is an uncalibrated detection score, not a guarantee."
    created_at: datetime
    completed_at: datetime | None


class StatusEventOut(BaseModel):
    id: uuid.UUID
    actor_role: str
    old_status: str | None
    new_status: str
    note: str
    is_public: bool
    evidence_url: str | None = None
    created_at: datetime


class AssignmentOut(BaseModel):
    id: uuid.UUID
    department: DepartmentOut
    assigned_via: str
    reason: str
    assigned_at: datetime


class ReportCreateResponse(BaseModel):
    id: uuid.UUID
    ticket_code: str
    tracking_token: str
    tracking_path: str
    status: str
    category: str
    department: DepartmentOut | None = None
    message: str = (
        "Report submitted. Save your tracking link — the secret token is shown only once."
    )


class CitizenReportDetail(BaseModel):
    id: uuid.UUID
    ticket_code: str
    category: str
    user_category: str
    ai_suggested_category: str | None
    description: str
    location_label: str
    latitude: float
    longitude: float
    location_accuracy_m: float | None
    status: str
    department_name: str | None = None
    source: str
    media: list[MediaOut] = Field(default_factory=list)
    latest_prediction: PredictionOut | None = None
    events: list[StatusEventOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class AdminReportSummary(BaseModel):
    id: uuid.UUID
    ticket_code: str
    category: str
    user_category: str
    ai_suggested_category: str | None
    status: str
    source: str
    location_label: str
    latitude: float
    longitude: float
    department_slug: str | None = None
    department_name: str | None = None
    needs_review: bool = False
    ai_confidence: float | None = None
    ai_mode: str | None = None
    duplicate_count: int = 0
    created_at: datetime
    updated_at: datetime


class DuplicateCandidateOut(BaseModel):
    id: uuid.UUID
    canonical_id: uuid.UUID
    canonical_ticket_code: str
    canonical_status: str
    canonical_category: str
    canonical_location_label: str
    canonical_description: str
    distance_m: float
    similarity_score: float
    match_signals: dict[str, Any]
    review_state: str
    reviewed_at: datetime | None


class AuditLogOut(BaseModel):
    id: uuid.UUID
    action: str
    entity_type: str
    before_state: dict[str, Any] | None
    after_state: dict[str, Any] | None
    created_at: datetime


class AdminReportDetail(CitizenReportDetail):
    assignments: list[AssignmentOut] = Field(default_factory=list)
    duplicates: list[DuplicateCandidateOut] = Field(default_factory=list)
    audit_logs: list[AuditLogOut] = Field(default_factory=list)
    allowed_next_statuses: list[str] = Field(default_factory=list)


class CategoryUpdateRequest(BaseModel):
    category: IssueCategory
    reason: str = Field(min_length=3, max_length=500)


class AssignmentUpdateRequest(BaseModel):
    department_slug: str = Field(min_length=2, max_length=64)
    reason: str = Field(default="Assigned by municipal operations staff.", max_length=500)


class StatusUpdateRequest(BaseModel):
    new_status: ReportStatus
    note: str = Field(default="", max_length=1000)
    is_public: bool = True


class DuplicateReviewRequest(BaseModel):
    review_state: DuplicateReviewState


class NearbySummaryOut(BaseModel):
    radius_meters: float
    open_count: int
    categories: dict[str, int]
    message: str


class AdminStatsOut(BaseModel):
    total: int
    by_status: dict[str, int]
    by_category: dict[str, int]
    by_source: dict[str, int]
    needs_review_count: int
    pending_duplicates_count: int
    vision_backend: str
    llm_enabled: bool

"""Civic report entity with spatial geography, token auth, and preserved AI/user categories."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, Float, ForeignKey, Index, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import GeoPoint
from app.models.enums import IssueCategory, ReportSource, ReportStatus


class Report(Base):
    __tablename__ = "reports"
    __table_args__ = (
        Index("ix_reports_status_created", "status", "created_at"),
        Index("ix_reports_category_status", "category", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    ticket_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    tracking_token_hash: Mapped[str] = mapped_column(String(64), nullable=False)

    reporter_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    # Preserve original user input & AI suggestion separately from canonical category
    # so admin overrides never overwrite ground truth used for evaluation.
    category: Mapped[str] = mapped_column(
        String(32), nullable=False, default=IssueCategory.OTHER.value, index=True
    )
    user_category: Mapped[str] = mapped_column(
        String(32), nullable=False, default=IssueCategory.OTHER.value
    )
    ai_suggested_category: Mapped[str | None] = mapped_column(String(32), nullable=True)

    description: Mapped[str] = mapped_column(Text, nullable=False, default="")

    # Stored as geography(Point, 4326) in PostgreSQL for accurate meter-based ST_DWithin
    geom: Mapped[tuple[float, float]] = mapped_column(GeoPoint, nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    location_accuracy_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    location_label: Mapped[str] = mapped_column(String(200), nullable=False, default="")

    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=ReportStatus.SUBMITTED.value, index=True
    )
    current_department_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("departments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    source: Mapped[str] = mapped_column(
        String(32), nullable=False, default=ReportSource.CITIZEN.value, index=True
    )
    idempotency_key: Mapped[str | None] = mapped_column(
        String(128), unique=True, nullable=True, index=True
    )
    consent_accepted: Mapped[bool] = mapped_column(nullable=False, default=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    department = relationship("Department", foreign_keys=[current_department_id])
    media_items = relationship("Media", back_populates="report", cascade="all, delete-orphan")
    predictions = relationship(
        "Prediction",
        back_populates="report",
        cascade="all, delete-orphan",
        order_by="Prediction.created_at.desc()",
    )
    assignments = relationship(
        "Assignment",
        back_populates="report",
        cascade="all, delete-orphan",
        order_by="Assignment.assigned_at.desc()",
    )
    status_events = relationship(
        "StatusEvent",
        back_populates="report",
        cascade="all, delete-orphan",
        order_by="StatusEvent.created_at.asc()",
    )

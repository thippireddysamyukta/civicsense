"""Duplicate report candidates requiring human review (never silently merged)."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import FlexibleJSON
from app.models.enums import DuplicateReviewState


class DuplicateCandidate(Base):
    __tablename__ = "duplicates"
    __table_args__ = (
        UniqueConstraint("report_id", "canonical_id", name="uq_duplicates_pair"),
        CheckConstraint("report_id <> canonical_id", name="ck_duplicates_not_self"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    report_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    canonical_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    distance_m: Mapped[float] = mapped_column(Float, nullable=False)
    similarity_score: Mapped[float] = mapped_column(Float, nullable=False)
    match_signals: Mapped[dict] = mapped_column(FlexibleJSON, nullable=False, default=dict)
    review_state: Mapped[str] = mapped_column(
        String(32), nullable=False, default=DuplicateReviewState.CANDIDATE.value, index=True
    )
    reviewed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )

    report = relationship("Report", foreign_keys=[report_id])
    canonical_report = relationship("Report", foreign_keys=[canonical_id])

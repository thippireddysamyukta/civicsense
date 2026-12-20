"""Export all ORM models so SQLAlchemy metadata & Alembic stay synchronized."""

from app.models.assignment import Assignment
from app.models.audit_log import AuditLog
from app.models.department import Department
from app.models.duplicate import DuplicateCandidate
from app.models.media import Media
from app.models.prediction import Prediction
from app.models.report import Report
from app.models.status_event import StatusEvent
from app.models.user import User

__all__ = [
    "Assignment",
    "AuditLog",
    "Department",
    "DuplicateCandidate",
    "Media",
    "Prediction",
    "Report",
    "StatusEvent",
    "User",
]

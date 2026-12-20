"""Explicit ticket lifecycle state machine and permission rules."""

from app.core.enums import ReportStatus
from app.core.errors import ConflictError, ValidationDomainError

# Explicit allowed transitions matching proposal Slide 14
ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    ReportStatus.SUBMITTED.value: {
        ReportStatus.UNDER_REVIEW.value,
        ReportStatus.ASSIGNED.value,
        ReportStatus.REJECTED.value,
    },
    ReportStatus.UNDER_REVIEW.value: {
        ReportStatus.ASSIGNED.value,
        ReportStatus.REJECTED.value,
    },
    ReportStatus.ASSIGNED.value: {
        ReportStatus.UNDER_REVIEW.value,
        ReportStatus.IN_PROGRESS.value,
        ReportStatus.REJECTED.value,
    },
    ReportStatus.IN_PROGRESS.value: {
        ReportStatus.ASSIGNED.value,
        ReportStatus.RESOLVED.value,
    },
    ReportStatus.RESOLVED.value: {
        ReportStatus.REOPENED.value,
    },
    ReportStatus.REJECTED.value: {
        ReportStatus.REOPENED.value,
    },
    ReportStatus.REOPENED.value: {
        ReportStatus.UNDER_REVIEW.value,
        ReportStatus.ASSIGNED.value,
        ReportStatus.REJECTED.value,
    },
}

# Transitions that MUST carry an explanatory note for accountability
NOTE_REQUIRED_STATUSES: set[str] = {
    ReportStatus.REJECTED.value,
    ReportStatus.REOPENED.value,
}

# Open statuses considered during duplicate candidate search
OPEN_STATUSES: set[str] = {
    ReportStatus.SUBMITTED.value,
    ReportStatus.UNDER_REVIEW.value,
    ReportStatus.ASSIGNED.value,
    ReportStatus.IN_PROGRESS.value,
    ReportStatus.REOPENED.value,
}


def allowed_next_statuses(current_status: str) -> list[str]:
    """Return sorted list of valid next states from current_status."""
    return sorted(ALLOWED_TRANSITIONS.get(current_status, set()))


def validate_transition(current_status: str, new_status: str, note: str = "") -> None:
    """Raise ConflictError/ValidationDomainError if a status transition is invalid."""
    allowed = ALLOWED_TRANSITIONS.get(current_status, set())
    if new_status == current_status:
        raise ConflictError(
            message=f"Ticket is already in status '{current_status}'.",
            code="status_unchanged",
            details=[{"allowed_next": sorted(allowed)}],
        )
    if new_status not in allowed:
        raise ConflictError(
            message=f"Cannot transition ticket from '{current_status}' to '{new_status}'.",
            code="invalid_status_transition",
            details=[{"allowed_next": sorted(allowed)}],
        )
    if new_status in NOTE_REQUIRED_STATUSES and len(note.strip()) < 5:
        raise ValidationDomainError(
            message=(
                f"A brief reason (at least 5 characters) is required when moving to '{new_status}'."
            ),
            code="reason_required",
        )

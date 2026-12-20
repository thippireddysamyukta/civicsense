"""Shared domain enumerations (pure Python stdlib — zero ORM/framework coupling)."""

from enum import StrEnum


class UserRole(StrEnum):
    CITIZEN = "citizen"
    OPS = "ops"
    ADMIN = "admin"


class IssueCategory(StrEnum):
    POTHOLE = "pothole"
    GARBAGE = "garbage"
    STREETLIGHT = "streetlight"
    WATER_LEAK = "water_leak"
    OTHER = "other"


class ReportStatus(StrEnum):
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    REJECTED = "rejected"
    REOPENED = "reopened"


class ReportSource(StrEnum):
    CITIZEN = "citizen"
    SYNTHETIC_SEED = "synthetic_seed"


class MediaKind(StrEnum):
    SUBMISSION = "submission"
    RESOLUTION_EVIDENCE = "resolution_evidence"
    REOPEN_EVIDENCE = "reopen_evidence"


class PredictionStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class PredictionMode(StrEnum):
    MOCK = "mock"
    REAL = "real"


class AssignmentVia(StrEnum):
    RULE = "rule"
    ADMIN = "admin"


class DuplicateReviewState(StrEnum):
    CANDIDATE = "candidate"
    CONFIRMED = "confirmed"
    DISMISSED = "dismissed"

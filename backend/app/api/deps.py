"""FastAPI dependencies for DB session, storage, auth/RBAC, and guest tracking token access."""

import uuid

import jwt
from fastapi import Depends, Header, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.storage import StorageBackend, get_storage_backend
from app.core.config import Settings, get_settings
from app.core.errors import ForbiddenError, NotFoundError, UnauthorizedError
from app.core.security import decode_access_token, verify_tracking_token
from app.db.session import get_db
from app.models.enums import UserRole
from app.models.report import Report
from app.models.user import User


def get_storage(settings: Settings = Depends(get_settings)) -> StorageBackend:
    return get_storage_backend(settings)


def _extract_token(request: Request, settings: Settings) -> str | None:
    """Read JWT from HttpOnly cookie first, or Authorization: Bearer header."""
    cookie_token = request.cookies.get(settings.cookie_name)
    if cookie_token:
        return cookie_token
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    return None


def get_optional_user(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User | None:
    token = _extract_token(request, settings)
    if not token:
        return None
    try:
        payload = decode_access_token(token, settings.secret_key, settings.jwt_algorithm)
        user_id = uuid.UUID(str(payload.get("sub")))
    except (jwt.PyJWTError, ValueError, TypeError):
        return None
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        return None
    return user


def require_user(user: User | None = Depends(get_optional_user)) -> User:
    if user is None:
        raise UnauthorizedError("Valid authentication session required.")
    return user


def require_admin(user: User = Depends(require_user)) -> User:
    if user.role not in {UserRole.ADMIN.value, UserRole.OPS.value}:
        raise ForbiddenError("Municipal admin or operations role required.")
    return user


def authorize_report_access(
    ticket_code: str,
    db: Session = Depends(get_db),
    optional_user: User | None = Depends(get_optional_user),
    token_header: str | None = Header(default=None, alias="X-Tracking-Token"),
    token_query: str | None = Query(default=None, alias="token"),
) -> tuple[Report, bool]:
    """Authorize citizen tracking token OR authenticated admin; returns (report, is_admin)."""
    report = db.scalar(select(Report).where(Report.ticket_code == ticket_code))
    if report is None:
        raise NotFoundError(f"Ticket '{ticket_code}' was not found.")

    if optional_user and optional_user.role in {UserRole.ADMIN.value, UserRole.OPS.value}:
        return report, True

    candidate_token = token_header or token_query
    if verify_tracking_token(candidate_token, report.tracking_token_hash):
        return report, False

    raise UnauthorizedError(
        "A valid tracking token is required to view this ticket.",
        code="invalid_tracking_token",
    )

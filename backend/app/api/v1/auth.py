"""Authentication endpoints (admin/ops login with HttpOnly cookie + Bearer support)."""

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_user
from app.core.config import Settings, get_settings
from app.core.errors import UnauthorizedError
from app.core.rate_limit import limiter
from app.core.security import create_access_token, verify_password
from app.db.session import get_db
from app.models.audit_log import AuditLog
from app.models.user import User
from app.schemas.auth import LoginRequest, LoginResponse, UserProfile

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=LoginResponse)
@limiter.limit("5/minute")
def login(
    request: Request,  # noqa: ARG001 - required by slowapi
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> LoginResponse:
    user = db.scalar(select(User).where(User.email == payload.email.lower().strip()))
    if (
        user is None
        or not user.is_active
        or not verify_password(payload.password, user.password_hash or "")
    ):
        db.add(
            AuditLog(
                actor_id=user.id if user else None,
                action="login_failed",
                entity_type="user",
                entity_id=user.id if user else None,
                after_state={"email": payload.email.lower().strip()},
            )
        )
        db.commit()
        raise UnauthorizedError("Invalid email or password.", code="invalid_credentials")

    access_token = create_access_token(
        subject=str(user.id),
        role=user.role,
        secret_key=settings.secret_key,
        algorithm=settings.jwt_algorithm,
        expire_minutes=settings.access_token_expire_minutes,
    )
    response.set_cookie(
        key=settings.cookie_name,
        value=access_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )
    return LoginResponse(user=UserProfile.model_validate(user), access_token=access_token)


@router.post("/logout")
def logout(response: Response, settings: Settings = Depends(get_settings)) -> dict:
    response.delete_cookie(key=settings.cookie_name, path="/")
    return {"status": "signed_out"}


@router.get("/me", response_model=UserProfile)
def get_me(user: User = Depends(require_user)) -> UserProfile:
    return UserProfile.model_validate(user)

"""Signed private media streaming endpoint (prevents direct unauthenticated access)."""

import uuid

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.adapters.storage import StorageBackend
from app.api.deps import get_storage
from app.core.config import Settings, get_settings
from app.core.errors import ForbiddenError, NotFoundError
from app.core.security import verify_media_signature
from app.db.session import get_db
from app.models.media import Media

router = APIRouter(prefix="/media", tags=["Media"])


@router.get("/{media_id}")
def stream_media(
    media_id: uuid.UUID,
    exp: int = Query(..., description="Unix expiry timestamp"),
    sig: str = Query(..., description="HMAC-SHA256 signature"),
    db: Session = Depends(get_db),
    storage: StorageBackend = Depends(get_storage),
    settings: Settings = Depends(get_settings),
) -> Response:
    if not verify_media_signature(str(media_id), exp, sig, settings.media_signing_secret):
        raise ForbiddenError(
            "Media link is invalid or has expired.", code="invalid_media_signature"
        )

    media = db.get(Media, media_id)
    if media is None:
        raise NotFoundError("Media file not found.")

    try:
        content = storage.read(media.object_key)
    except FileNotFoundError as exc:
        raise NotFoundError("Stored media file is missing.") from exc

    return Response(
        content=content,
        media_type=media.mime_type,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=300",
            "Content-Disposition": "inline",
        },
    )

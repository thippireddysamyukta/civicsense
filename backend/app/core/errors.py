"""Consistent domain exception hierarchy mapped to clean HTTP JSON errors."""

from typing import Any


class AppError(Exception):
    """Base application exception rendered into a uniform error response."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        details: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or []


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found.", code: str = "not_found") -> None:
        super().__init__(code=code, message=message, status_code=404)


class UnauthorizedError(AppError):
    def __init__(
        self, message: str = "Authentication required.", code: str = "unauthorized"
    ) -> None:
        super().__init__(code=code, message=message, status_code=401)


class ForbiddenError(AppError):
    def __init__(
        self, message: str = "You do not have permission for this action.", code: str = "forbidden"
    ) -> None:
        super().__init__(code=code, message=message, status_code=403)


class ConflictError(AppError):
    def __init__(
        self,
        message: str = "Action conflicts with current resource state.",
        code: str = "conflict",
        details: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(code=code, message=message, status_code=409, details=details)


class PayloadTooLargeError(AppError):
    def __init__(self, message: str = "Uploaded file exceeds size limit.") -> None:
        super().__init__(code="payload_too_large", message=message, status_code=413)


class ValidationDomainError(AppError):
    def __init__(
        self,
        message: str,
        code: str = "validation_error",
        details: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(code=code, message=message, status_code=422, details=details)

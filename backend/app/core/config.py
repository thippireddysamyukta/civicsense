"""Application settings loaded from environment variables (never hardcoded secrets)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_INSECURE_PLACEHOLDERS = {
    "change-me",
    "change-me-to-a-long-random-secret-at-least-32-chars",
    "change-me-to-another-long-random-secret-for-media",
    "secret",
    "dev-secret",
}


class Settings(BaseSettings):
    """Typed application settings validated at startup."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "CivicSense"
    app_env: Literal["development", "test", "production"] = "development"
    app_debug: bool = False
    api_v1_prefix: str = "/api/v1"

    # Security
    secret_key: str = Field(
        default="dev-only-insecure-key-override-via-env-32chars",
        min_length=16,
    )
    media_signing_secret: str = Field(
        default="dev-only-media-signing-key-override-via-env",
        min_length=16,
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    cookie_name: str = "civicsense_session"
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Database
    database_url: str = (
        "postgresql+psycopg://civicsense:change-me-local-db-password@localhost:5432/civicsense"
    )

    # Storage
    storage_backend: Literal["local", "s3"] = "local"
    local_storage_path: str = "./storage"
    max_upload_mb: int = 5
    media_url_expire_seconds: int = 300

    # Optional S3-compatible storage
    s3_endpoint_url: str | None = None
    s3_bucket_name: str | None = None
    s3_access_key_id: str | None = None
    s3_secret_access_key: str | None = None
    s3_region: str = "auto"

    # AI / Computer Vision adapter
    vision_backend: Literal["mock", "yolo"] = "mock"
    yolo_model_path: str = "./ml/weights/rdd2022_best.pt"
    cv_model_version: str = "rdd2022-yolov8n-v1"
    cv_confidence_threshold: float = 0.55

    # Optional LLM text classifier (disabled by default)
    llm_enabled: bool = False
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.0-flash"

    # Duplicate detection
    duplicate_radius_meters: float = 50.0
    duplicate_text_threshold: float = 0.35
    duplicate_phash_max_distance: int = 12
    duplicate_min_combined_score: float = 0.45

    # Rate limiting
    rate_limit_enabled: bool = True
    rate_limit_report_create: str = "10/minute"
    rate_limit_auth_login: str = "5/minute"
    rate_limit_lookup: str = "30/minute"

    # Optional seed script config
    seed_admin_email: str | None = None
    seed_admin_password: str | None = None
    seed_admin_name: str = "CivicSense Demo Admin"
    seed_synthetic_reports: bool = True

    @field_validator("cors_origins")
    @classmethod
    def _strip_cors(cls, value: str) -> str:
        return value.strip()

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")

    @model_validator(mode="after")
    def _validate_production_secrets(self) -> "Settings":
        if self.app_env == "production":
            for field_name in ("secret_key", "media_signing_secret"):
                val = getattr(self, field_name)
                if (
                    len(val) < 32
                    or val in _INSECURE_PLACEHOLDERS
                    or val.startswith("dev-only-")
                    or val.startswith("change-me")
                ):
                    raise ValueError(
                        f"{field_name.upper()} must be a strong random value "
                        "(>=32 chars) in production."
                    )
            if not self.cookie_secure:
                raise ValueError("COOKIE_SECURE must be true in production.")
            if "*" in self.cors_origin_list:
                raise ValueError("CORS_ORIGINS cannot contain '*' in production.")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance (call get_settings.cache_clear() in tests)."""
    return Settings()

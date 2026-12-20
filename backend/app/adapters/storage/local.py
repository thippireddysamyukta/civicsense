"""Private local filesystem storage backend (never served directly as static files)."""

from pathlib import Path

from app.core.config import Settings


class LocalStorageBackend:
    """Stores images outside the web root with strict path-traversal guards."""

    name = "local"

    def __init__(self, root_dir: str) -> None:
        self.root = Path(root_dir).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _safe_path(self, object_key: str) -> Path:
        candidate = (self.root / object_key).resolve()
        if not str(candidate).startswith(str(self.root)):
            raise ValueError("Invalid object_key path traversal attempt.")
        return candidate

    def save(self, object_key: str, data: bytes, content_type: str) -> None:  # noqa: ARG002
        target = self._safe_path(object_key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def read(self, object_key: str) -> bytes:
        target = self._safe_path(object_key)
        if not target.is_file():
            raise FileNotFoundError(object_key)
        return target.read_bytes()

    def delete(self, object_key: str) -> None:
        target = self._safe_path(object_key)
        if target.is_file():
            target.unlink()

    def is_healthy(self) -> bool:
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            probe = self.root / ".health_probe"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
            return True
        except OSError:
            return False


class S3StorageBackend:
    """Optional S3-compatible private storage (AWS S3 / Cloudflare R2 / MinIO)."""

    name = "s3"

    def __init__(self, settings: Settings) -> None:
        try:
            import boto3  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError(
                "boto3 is required when STORAGE_BACKEND=s3. Install with: pip install '.[s3]'"
            ) from exc

        if not settings.s3_bucket_name:
            raise RuntimeError("S3_BUCKET_NAME must be set when STORAGE_BACKEND=s3.")

        self.bucket = settings.s3_bucket_name
        self.client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url or None,
            aws_access_key_id=settings.s3_access_key_id or None,
            aws_secret_access_key=settings.s3_secret_access_key or None,
            region_name=settings.s3_region,
        )

    def save(self, object_key: str, data: bytes, content_type: str) -> None:
        self.client.put_object(
            Bucket=self.bucket, Key=object_key, Body=data, ContentType=content_type
        )

    def read(self, object_key: str) -> bytes:
        obj = self.client.get_object(Bucket=self.bucket, Key=object_key)
        return obj["Body"].read()

    def delete(self, object_key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=object_key)

    def is_healthy(self) -> bool:
        try:
            self.client.head_bucket(Bucket=self.bucket)
            return True
        except Exception:
            return False


def get_storage_backend(settings: Settings) -> LocalStorageBackend | S3StorageBackend:
    """Factory selecting storage backend from environment settings."""
    if settings.storage_backend == "s3":
        return S3StorageBackend(settings)
    return LocalStorageBackend(settings.local_storage_path)

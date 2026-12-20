"""Computer vision adapter protocol keeping ML models isolated from core ticket logic."""

from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class VisionResult:
    """Structured output returned by any VisionModelAdapter."""

    mode: str  # "mock" | "real"
    model_version: str
    suggested_category: str | None
    label: str | None
    confidence: float | None
    needs_review: bool
    summary: str
    boxes: list[dict] = field(default_factory=list)
    inference_ms: int = 0
    error_code: str | None = None


class VisionModelAdapter(Protocol):
    """Protocol implemented by mock, YOLO-RDD2022, or future Apache-2.0 detectors."""

    mode: str
    model_version: str

    def predict(
        self,
        image_bytes: bytes,
        user_category: str,
        description: str,
    ) -> VisionResult:
        """Analyze a sanitized image and return a structured suggestion."""

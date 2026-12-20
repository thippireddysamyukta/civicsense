"""Vision adapter exports and factory."""

from typing import TYPE_CHECKING

from app.adapters.vision.base import VisionModelAdapter, VisionResult
from app.adapters.vision.mock import MockVisionAdapter
from app.adapters.vision.yolo_rdd import YoloRddVisionAdapter

if TYPE_CHECKING:
    from app.core.config import Settings


def get_vision_adapter(settings: "Settings") -> VisionModelAdapter:
    """Select vision adapter from VISION_BACKEND env var."""
    if settings.vision_backend == "yolo":
        return YoloRddVisionAdapter(
            model_path=settings.yolo_model_path,
            model_version=settings.cv_model_version,
            confidence_threshold=settings.cv_confidence_threshold,
        )
    return MockVisionAdapter(confidence_threshold=settings.cv_confidence_threshold)


__all__ = [
    "MockVisionAdapter",
    "VisionModelAdapter",
    "VisionResult",
    "YoloRddVisionAdapter",
    "get_vision_adapter",
]

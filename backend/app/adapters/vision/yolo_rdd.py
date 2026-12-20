"""Optional Ultralytics YOLO adapter fine-tuned on RDD2022 road damage dataset.

IMPORTANT LICENSE NOTICE:
Ultralytics YOLO is licensed under AGPL-3.0. Verify license compatibility before
deploying inside a closed-source commercial product. This adapter is strictly isolated
behind VisionModelAdapter so an Apache-2.0/MIT model (e.g. RT-DETR/YOLOX) can replace it.

RDD2022 class mapping:
- D00: Longitudinal crack -> pothole/road_damage (manual review recommended)
- D10: Transverse crack   -> pothole/road_damage (manual review recommended)
- D20: Alligator crack    -> pothole/road_damage
- D40: Pothole            -> pothole
"""

import io
import logging
import time
from pathlib import Path

from PIL import Image

from app.adapters.vision.base import VisionResult
from app.core.enums import IssueCategory, PredictionMode

logger = logging.getLogger(__name__)

RDD_CLASS_TO_CATEGORY: dict[str, str] = {
    "D00": IssueCategory.POTHOLE.value,
    "D10": IssueCategory.POTHOLE.value,
    "D20": IssueCategory.POTHOLE.value,
    "D40": IssueCategory.POTHOLE.value,
    "pothole": IssueCategory.POTHOLE.value,
}


class YoloRddVisionAdapter:
    """Lazy-loading CPU/GPU Ultralytics YOLO inference adapter."""

    mode = PredictionMode.REAL.value

    def __init__(
        self,
        model_path: str,
        model_version: str = "rdd2022-yolov8n-v1",
        confidence_threshold: float = 0.55,
    ) -> None:
        self.model_path = Path(model_path)
        self.model_version = model_version
        self.confidence_threshold = confidence_threshold
        self._model = None

    def _load_model(self):
        if self._model is not None:
            return self._model
        if not self.model_path.is_file():
            raise FileNotFoundError(f"YOLO weights not found at: {self.model_path}")
        try:
            from ultralytics import YOLO  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError(
                "ultralytics is not installed. Install optional ML deps with: pip install '.[ml]'"
            ) from exc
        self._model = YOLO(str(self.model_path))
        logger.info("Loaded YOLO model from %s (%s)", self.model_path, self.model_version)
        return self._model

    def predict(
        self,
        image_bytes: bytes,
        user_category: str,  # noqa: ARG002
        description: str,  # noqa: ARG002
    ) -> VisionResult:
        start = time.perf_counter()
        try:
            model = self._load_model()
            with Image.open(io.BytesIO(image_bytes)) as img:
                rgb = img.convert("RGB")
                results = model.predict(source=rgb, verbose=False, conf=0.20, imgsz=640)
            elapsed_ms = int((time.perf_counter() - start) * 1000)

            boxes_out: list[dict] = []
            best_conf = 0.0
            best_label: str | None = None
            best_category: str | None = None

            if results and results[0].boxes is not None:
                res = results[0]
                names = res.names or {}
                for box in res.boxes:
                    conf = float(box.conf.item())
                    cls_id = int(box.cls.item())
                    label = str(names.get(cls_id, cls_id))
                    x1, y1, x2, y2 = (float(v) for v in box.xyxyn[0].tolist())
                    boxes_out.append(
                        {
                            "x1": round(max(0.0, min(1.0, x1)), 4),
                            "y1": round(max(0.0, min(1.0, y1)), 4),
                            "x2": round(max(0.0, min(1.0, x2)), 4),
                            "y2": round(max(0.0, min(1.0, y2)), 4),
                            "label": label,
                            "confidence": round(conf, 4),
                        }
                    )
                    if conf > best_conf:
                        best_conf = conf
                        best_label = label
                        best_category = RDD_CLASS_TO_CATEGORY.get(label)

            if not boxes_out:
                return VisionResult(
                    mode=self.mode,
                    model_version=self.model_version,
                    suggested_category=None,
                    label=None,
                    confidence=None,
                    needs_review=True,
                    summary=(
                        "No road damage detected above minimum threshold; "
                        "manual selection preserved."
                    ),
                    boxes=[],
                    inference_ms=elapsed_ms,
                )

            needs_review = best_conf < self.confidence_threshold or best_category is None
            return VisionResult(
                mode=self.mode,
                model_version=self.model_version,
                suggested_category=best_category,
                label=best_label,
                confidence=round(best_conf, 4),
                needs_review=needs_review,
                summary=(
                    f"Detected {best_label} (score={best_conf:.2f}). "
                    + (
                        "Below threshold — human review required."
                        if needs_review
                        else "Suggested road-damage category; human confirmation preserved."
                    )
                ),
                boxes=boxes_out,
                inference_ms=elapsed_ms,
            )

        except Exception as exc:
            elapsed_ms = int((time.perf_counter() - start) * 1000)
            logger.exception("YOLO inference failed safely: %s", exc)
            return VisionResult(
                mode=self.mode,
                model_version=self.model_version,
                suggested_category=None,
                label=None,
                confidence=None,
                needs_review=True,
                summary="Model inference unavailable; ticket remains usable for manual triage.",
                boxes=[],
                inference_ms=elapsed_ms,
                error_code=type(exc).__name__,
            )

"""Explicitly labeled deterministic mock vision adapter for MVP, CI, and CPU-only demos.

Never impersonates real ML inference: always sets mode='mock' and model_version='mock-v0'.
"""

import time

from app.adapters.vision.base import VisionResult
from app.core.enums import IssueCategory, PredictionMode


class MockVisionAdapter:
    """Predictable adapter for testing high-confidence, low-confidence, and unsupported flows."""

    mode = PredictionMode.MOCK.value
    model_version = "mock-v0"

    def __init__(self, confidence_threshold: float = 0.55) -> None:
        self.confidence_threshold = confidence_threshold

    def predict(
        self,
        image_bytes: bytes,  # noqa: ARG002
        user_category: str,
        description: str,
    ) -> VisionResult:
        start = time.perf_counter()
        desc_lower = (description or "").lower()
        elapsed_ms = max(1, int((time.perf_counter() - start) * 1000))

        # Road damage is the only category covered by the planned RDD2022 CV model.
        if user_category == IssueCategory.POTHOLE.value or "pothole" in desc_lower:
            uncertain = "blur" in desc_lower or "dark" in desc_lower or "maybe" in desc_lower
            score = 0.41 if uncertain else 0.82
            return VisionResult(
                mode=self.mode,
                model_version=self.model_version,
                suggested_category=IssueCategory.POTHOLE.value,
                label="D40_pothole",
                confidence=score,
                needs_review=score < self.confidence_threshold,
                summary=(
                    "MOCK adapter output (not real ML). Low-confidence simulated road damage — "
                    "manual review recommended."
                    if uncertain
                    else "MOCK adapter output (not real ML). Simulated pothole detection."
                ),
                boxes=[
                    {
                        "x1": 0.25,
                        "y1": 0.40,
                        "x2": 0.72,
                        "y2": 0.78,
                        "label": "D40_pothole",
                        "confidence": score,
                    }
                ],
                inference_ms=elapsed_ms,
            )

        # Honest fallback: do NOT fabricate CV confidence for unsupported categories
        return VisionResult(
            mode=self.mode,
            model_version=self.model_version,
            suggested_category=None,
            label="unsupported_for_cv",
            confidence=None,
            needs_review=True,
            summary=(
                f"MOCK adapter output. Category '{user_category}' is outside the road-damage "
                "CV model scope (RDD2022); relying on citizen selection & human triage."
            ),
            boxes=[],
            inference_ms=elapsed_ms,
        )

# Known Limitations (Honest Scope)

Being transparent about what an MVP *does not* solve is essential for responsible engineering:

1. **No Live Municipal Integration:** The Admin Portal simulates municipal operations. Tickets are not transmitted to GHMC or any external government API.
2. **Road-Damage-Only CV Coverage:** The optional real YOLO pipeline is trained on **RDD2022** (`D00`, `D10`, `D20`, `D40`). Overflowing bins, broken streetlights, and water leaks rely on citizen selection, deterministic rules, and human triage.
3. **Domain Shift & Uncalibrated Confidence:** Public datasets like RDD2022 may underperform on local road textures, monsoon puddles, shadows, or night photos. Raw YOLO confidence scores are *not* calibrated probabilities; thresholds must be tuned on a held-out local validation set.
4. **No Automatic Face / License-Plate Blurring in MVP:** Rather than claiming incomplete anonymization, CivicSense keeps all raw citizen photos **private by default** (owner token + authorized admins only) with no public photo gallery.
5. **Perceptual Hashing Limits:** `dHash` catches identical or near-identical reposts (spam/double-uploads), not photos of the same pothole from different angles. Spatial distance (`ST_DWithin`) + text similarity (`pg_trgm`) compensate for different-angle reports.
6. **Single-Process Background Runner:** `BackgroundTasks` paired with DB-tracked `predictions.status` is ideal for MVP/demo scale. Multi-instance production should move enrichment to Redis/RQ or Celery.
7. **Ultralytics AGPL-3.0 License:** Review AGPL-3.0 obligations before commercial closed-source deployment, or swap `VisionModelAdapter` to an Apache-2.0/MIT detector.
8. **Synthetic Demo Data:** Seeded Hyderabad reports are clearly marked `source="synthetic_seed"` and displayed with a `Synthetic Seed` badge.

# CivicSense ML Workspace (RDD2022 Road Damage Detection)

This directory stays **completely decoupled** from the FastAPI runtime so datasets and training runs never bloat the backend container or git repository.

## Dataset & Licensing Notices
- **RDD2022**: https://github.com/sekilab/RoadDamageDetector — verify the latest dataset license and terms before redistribution or commercial use.
- **Coverage limitation**: RDD2022 covers **road damage classes only** (`D00` longitudinal crack, `D10` transverse crack, `D20` alligator crack, `D40` pothole). It does **not** detect overflowing garbage bins or broken streetlights.
- **Ultralytics YOLO**: Licensed under **AGPL-3.0**. This project isolates YOLO behind `backend/app/adapters/vision/yolo_rdd.py` so Apache-2.0/MIT alternatives (e.g., RT-DETR or YOLOX) can replace it if commercial closed-source licensing is needed.

## Leakage-Safe Training Workflow (Run on Colab/Kaggle GPU or Local GPU)
1. Download RDD2022 (start with the India subset + consented local photos if collected).
2. Group images by road/location/country prefix to prevent near-duplicate leakage across train/val/test:
   ```bash
   python ml/scripts/prepare_rdd2022.py --source ./ml/datasets/RDD2022_raw --out ./ml/datasets/rdd_yolo
   ```
3. Fine-tune a small model (`yolov8n.pt` or `yolo11n.pt`):
   ```bash
   python ml/scripts/train_yolo.py --data ./ml/datasets/rdd_yolo/data.yaml --epochs 50
   ```
4. Evaluate strictly on the held-out test split (reports Precision, Recall, F1, mAP50, mAP50-95):
   ```bash
   python ml/scripts/evaluate_yolo.py --weights ./ml/weights/rdd2022_best.pt --data ./ml/datasets/rdd_yolo/data.yaml
   ```
5. Switch the backend `.env` to:
   ```env
   VISION_BACKEND=yolo
   YOLO_MODEL_PATH=/app/ml/weights/rdd2022_best.pt
   ```

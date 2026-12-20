"""Evaluate a trained YOLO checkpoint strictly on the held-out test split."""

import argparse
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--weights", type=Path, required=True, help="Trained best.pt weights")
    parser.add_argument("--data", type=Path, required=True, help="Path to data.yaml")
    parser.add_argument("--imgsz", type=int, default=640)
    args = parser.parse_args()

    from ultralytics import YOLO  # type: ignore[import-not-found]

    model = YOLO(str(args.weights))
    metrics = model.val(data=str(args.data), split="test", imgsz=args.imgsz)
    print(f"mAP50:    {metrics.box.map50:.4f}")
    print(f"mAP50-95: {metrics.box.map:.4f}")
    print(f"Precision:{metrics.box.mp:.4f}")
    print(f"Recall:   {metrics.box.mr:.4f}")


if __name__ == "__main__":
    main()

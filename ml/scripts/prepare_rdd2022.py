"""Prepare RDD2022 Pascal-VOC XML annotations into YOLO format with grouped splits.

Grouped splitting (by road/sequence prefix when available) reduces train/test data
leakage compared to naive random shuffling of consecutive road-camera frames.
"""

import argparse
import hashlib
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

CLASS_MAP = {"D00": 0, "D10": 1, "D20": 2, "D40": 3}


def _convert_voc_to_yolo(xml_path: Path, out_txt: Path) -> bool:
    tree = ET.parse(xml_path)
    root = tree.getroot()
    size = root.find("size")
    if size is None:
        return False
    img_w = float(size.findtext("width", "0"))
    img_h = float(size.findtext("height", "0"))
    if img_w <= 0 or img_h <= 0:
        return False

    lines: list[str] = []
    for obj in root.findall("object"):
        cls_name = (obj.findtext("name") or "").strip()
        if cls_name not in CLASS_MAP:
            continue
        bnd = obj.find("bndbox")
        if bnd is None:
            continue
        xmin = float(bnd.findtext("xmin", "0"))
        ymin = float(bnd.findtext("ymin", "0"))
        xmax = float(bnd.findtext("xmax", "0"))
        ymax = float(bnd.findtext("ymax", "0"))
        cx = max(0.0, min(1.0, ((xmin + xmax) / 2.0) / img_w))
        cy = max(0.0, min(1.0, ((ymin + ymax) / 2.0) / img_h))
        bw = max(0.0, min(1.0, (xmax - xmin) / img_w))
        bh = max(0.0, min(1.0, (ymax - ymin) / img_h))
        lines.append(f"{CLASS_MAP[cls_name]} {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}")

    out_txt.write_text("\n".join(lines), encoding="utf-8")
    return True


def _assign_split(group_key: str) -> str:
    """Deterministic 70/15/15 split by group hash so runs are reproducible."""
    bucket = int(hashlib.md5(group_key.encode("utf-8")).hexdigest()[:8], 16) % 100
    if bucket < 70:
        return "train"
    if bucket < 85:
        return "val"
    return "test"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True, help="RDD2022 raw directory")
    parser.add_argument("--out", type=Path, required=True, help="Output YOLO dataset directory")
    args = parser.parse_args()

    for split in ("train", "val", "test"):
        (args.out / "images" / split).mkdir(parents=True, exist_ok=True)
        (args.out / "labels" / split).mkdir(parents=True, exist_ok=True)

    counts = {"train": 0, "val": 0, "test": 0}
    for xml_path in sorted(args.source.rglob("*.xml")):
        # Support both RDD2022's annotations/xmls/*.xml + images/* and flat xmls/ + images/
        img_candidates = list((xml_path.parent.parent / "images").glob(f"{xml_path.stem}.*"))
        if not img_candidates:
            img_candidates = list(
                (xml_path.parent.parent.parent / "images").glob(f"{xml_path.stem}.*")
            )
        if not img_candidates:
            continue
        img_path = img_candidates[0]

        # Group by filename prefix (e.g. India_000123 -> India_0001) to limit sequence leakage
        group_key = xml_path.stem[:-2] if len(xml_path.stem) > 4 else xml_path.stem
        split = _assign_split(group_key)

        out_img = args.out / "images" / split / img_path.name
        out_txt = args.out / "labels" / split / f"{xml_path.stem}.txt"
        if _convert_voc_to_yolo(xml_path, out_txt):
            shutil.copy2(img_path, out_img)
            counts[split] += 1

    yaml_text = (
        f"path: {args.out.resolve()}\n"
        "train: images/train\n"
        "val: images/val\n"
        "test: images/test\n"
        "names:\n"
        "  0: D00\n"
        "  1: D10\n"
        "  2: D20\n"
        "  3: D40\n"
    )
    (args.out / "data.yaml").write_text(yaml_text, encoding="utf-8")
    print(f"Prepared YOLO dataset at {args.out}: {counts}")


if __name__ == "__main__":
    main()

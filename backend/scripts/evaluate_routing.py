"""Benchmark deterministic routing accuracy against labeled test cases (Slide 16 target: >=90%).

Usage:
    python scripts/evaluate_routing.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.routing_service import decide_routing

LABELED_CASES = [
    # (user_cat, ai_cat, ai_conf, expected_dept, expected_needs_review)
    ("pothole", "pothole", 0.85, "roads", False),
    ("pothole", "pothole", 0.35, "roads", False),  # Low AI score does not break citizen choice
    ("pothole", "garbage", 0.78, "roads", True),  # Disagreement flags human review
    ("garbage", None, None, "sanitation", False),
    ("streetlight", None, None, "electrical", False),
    ("water_leak", None, None, "water", False),
    ("other", "pothole", 0.72, "roads", True),  # High-conf AI assists 'other', still reviewed
    ("other", "pothole", 0.30, "general", True),  # Low-conf AI -> manual general queue
    ("other", None, None, "general", True),
    ("unknown_cat", None, None, "general", True),
]


def main() -> int:
    passed = 0
    for idx, (user_cat, ai_cat, ai_conf, exp_dept, exp_review) in enumerate(LABELED_CASES, start=1):
        res = decide_routing(user_cat, ai_cat, ai_conf, confidence_threshold=0.55)
        ok = res.department_slug == exp_dept and res.needs_manual_review == exp_review
        status = "PASS" if ok else "FAIL"
        print(
            f"[{status}] Case {idx:02d}: user={user_cat} ai={ai_cat}({ai_conf}) "
            f"-> dept={res.department_slug} (exp {exp_dept}), "
            f"review={res.needs_manual_review} (exp {exp_review})"
        )
        if ok:
            passed += 1

    acc = (passed / len(LABELED_CASES)) * 100
    print(f"\nRouting accuracy: {passed}/{len(LABELED_CASES)} ({acc:.1f}%) — Target >= 90.0%")
    return 0 if acc >= 90.0 else 1


if __name__ == "__main__":
    raise SystemExit(main())

"""Idempotent seed script for departments, demo admin (from env), and synthetic Hyderabad tickets.

Usage:
    python scripts/seed.py

Safety rules:
- Never hardcodes passwords or secrets; reads SEED_ADMIN_EMAIL & SEED_ADMIN_PASSWORD from env.
- Clearly marks seeded sample reports as source="synthetic_seed".
- Safe to run multiple times without creating duplicate records.
"""

import logging
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import hash_password, hash_tracking_token
from app.db.session import SessionLocal
from app.models.assignment import Assignment
from app.models.department import Department
from app.models.enums import (
    AssignmentVia,
    IssueCategory,
    PredictionMode,
    PredictionStatus,
    ReportSource,
    ReportStatus,
    UserRole,
)
from app.models.prediction import Prediction
from app.models.report import Report
from app.models.status_event import StatusEvent
from app.models.user import User

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger("civicsense.seed")

DEPARTMENTS = [
    {
        "slug": "roads",
        "name": "Roads & Pavement Maintenance",
        "description": "Potholes, cracks, damaged footpaths, and road surface hazards.",
        "supported_categories": [IssueCategory.POTHOLE.value],
    },
    {
        "slug": "sanitation",
        "name": "Sanitation & Waste Management",
        "description": "Overflowing bins, illegal dumping, and street cleanliness.",
        "supported_categories": [IssueCategory.GARBAGE.value],
    },
    {
        "slug": "electrical",
        "name": "Street Lighting & Electrical",
        "description": "Non-functional streetlights, flickering poles, and dark junctions.",
        "supported_categories": [IssueCategory.STREETLIGHT.value],
    },
    {
        "slug": "water",
        "name": "Water Supply & Drainage",
        "description": "Burst pipes, leaking mains, and blocked storm drains.",
        "supported_categories": [IssueCategory.WATER_LEAK.value],
    },
    {
        "slug": "general",
        "name": "General Triage Queue",
        "description": "Fallback manual review queue for ambiguous or uncategorized reports.",
        "supported_categories": [IssueCategory.OTHER.value],
    },
]

# Illustrative synthetic tickets in Hyderabad (proposal Slide 4 scenario)
SYNTHETIC_REPORTS = [
    {
        "ticket_code": "CS-SEED-1001",
        "category": IssueCategory.POTHOLE.value,
        "dept": "roads",
        "status": ReportStatus.ASSIGNED.value,
        "lat": 17.4435,
        "lon": 78.3772,
        "label": "Near HITEC City College Gate (Synthetic Demo)",
        "description": "Large pothole near the pedestrian crossing causing two-wheelers to swerve.",
        "days_ago": 3,
        "confidence": 0.84,
        "needs_review": False,
        "boxes": [
            {
                "x1": 0.24,
                "y1": 0.42,
                "x2": 0.72,
                "y2": 0.78,
                "label": "D40_pothole",
                "confidence": 0.84,
            }
        ],
    },
    {
        "ticket_code": "CS-SEED-1002",
        "category": IssueCategory.POTHOLE.value,
        "dept": "roads",
        "status": ReportStatus.UNDER_REVIEW.value,
        "lat": 17.4437,
        "lon": 78.3774,
        "label": "Main Road outside College Bus Stop (Synthetic Demo)",
        "description": "Deep pothole near bus stop crossing right outside the college gate.",
        "days_ago": 1,
        "confidence": 0.61,
        "needs_review": False,
        "boxes": [
            {
                "x1": 0.28,
                "y1": 0.46,
                "x2": 0.68,
                "y2": 0.75,
                "label": "D40_pothole",
                "confidence": 0.61,
            }
        ],
    },
    {
        "ticket_code": "CS-SEED-1003",
        "category": IssueCategory.GARBAGE.value,
        "dept": "sanitation",
        "status": ReportStatus.IN_PROGRESS.value,
        "lat": 17.4399,
        "lon": 78.4983,
        "label": "Secunderabad Market Corner (Synthetic Demo)",
        "description": (
            "Overflowing municipal bin blocking half the sidewalk since yesterday morning."
        ),
        "days_ago": 2,
        "confidence": None,
        "needs_review": True,
        "boxes": [],
    },
    {
        "ticket_code": "CS-SEED-1004",
        "category": IssueCategory.STREETLIGHT.value,
        "dept": "electrical",
        "status": ReportStatus.SUBMITTED.value,
        "lat": 17.4126,
        "lon": 78.4071,
        "label": "Jubilee Hills Road 36 Lane (Synthetic Demo)",
        "description": "Two consecutive streetlights completely dark along the residential lane.",
        "days_ago": 0,
        "confidence": None,
        "needs_review": True,
        "boxes": [],
    },
    {
        "ticket_code": "CS-SEED-1005",
        "category": IssueCategory.WATER_LEAK.value,
        "dept": "water",
        "status": ReportStatus.RESOLVED.value,
        "lat": 17.4239,
        "lon": 78.4738,
        "label": "Hussain Sagar East Approach (Synthetic Demo)",
        "description": "Continuous clean water seepage from roadside valve pooling onto the lane.",
        "days_ago": 6,
        "confidence": None,
        "needs_review": False,
        "boxes": [],
    },
    {
        "ticket_code": "CS-SEED-1006",
        "category": IssueCategory.OTHER.value,
        "dept": "general",
        "status": ReportStatus.UNDER_REVIEW.value,
        "lat": 17.4504,
        "lon": 78.3811,
        "label": "Madhapur Side Alley (Synthetic Demo)",
        "description": (
            "Loose cable bundle hanging low near a footpath corner, unsure which department."
        ),
        "days_ago": 1,
        "confidence": 0.34,
        "needs_review": True,
        "boxes": [],
    },
]


def seed() -> None:
    settings = get_settings()
    db = SessionLocal()
    try:
        # 1. Seed departments
        dept_map: dict[str, Department] = {}
        for d in DEPARTMENTS:
            existing = db.scalar(select(Department).where(Department.slug == d["slug"]))
            if existing is None:
                existing = Department(**d)
                db.add(existing)
                db.flush()
                logger.info("Created department: %s", d["slug"])
            dept_map[d["slug"]] = existing

        # 2. Seed demo admin only if configured via env vars (no hardcoded passwords!)
        if settings.seed_admin_email and settings.seed_admin_password:
            admin = db.scalar(select(User).where(User.email == settings.seed_admin_email))
            if admin is None:
                admin = User(
                    email=settings.seed_admin_email,
                    password_hash=hash_password(settings.seed_admin_password),
                    role=UserRole.ADMIN.value,
                    display_name=settings.seed_admin_name,
                    is_active=True,
                )
                db.add(admin)
                db.flush()
                logger.info("Created demo admin user: %s", settings.seed_admin_email)
        else:
            logger.info("SEED_ADMIN_EMAIL / SEED_ADMIN_PASSWORD not set; skipping admin seed.")

        # 3. Seed clearly labeled synthetic demo reports
        if settings.seed_synthetic_reports:
            now = datetime.now(UTC)
            for item in SYNTHETIC_REPORTS:
                exists = db.scalar(select(Report).where(Report.ticket_code == item["ticket_code"]))
                if exists is not None:
                    continue

                created_at = now - timedelta(days=item["days_ago"])
                dept = dept_map[item["dept"]]
                report = Report(
                    ticket_code=item["ticket_code"],
                    # Synthetic demo items; unusable dummy hash blocks guest lookup
                    tracking_token_hash=hash_tracking_token(
                        f"synthetic-locked-{item['ticket_code']}"
                    ),
                    category=item["category"],
                    user_category=item["category"],
                    ai_suggested_category=(
                        item["category"]
                        if item["confidence"] and item["confidence"] >= 0.55
                        else None
                    ),
                    description=item["description"],
                    geom=(item["lat"], item["lon"]),
                    latitude=item["lat"],
                    longitude=item["lon"],
                    location_accuracy_m=12.0,
                    location_label=item["label"],
                    status=item["status"],
                    current_department_id=dept.id
                    if item["status"] != ReportStatus.SUBMITTED.value
                    else None,
                    source=ReportSource.SYNTHETIC_SEED.value,
                    consent_accepted=True,
                    created_at=created_at,
                    updated_at=created_at,
                )
                db.add(report)
                db.flush()

                db.add(
                    StatusEvent(
                        report_id=report.id,
                        actor_role="citizen",
                        old_status=None,
                        new_status=ReportStatus.SUBMITTED.value,
                        note="Synthetic seed ticket created for demo exploration.",
                        is_public=True,
                        created_at=created_at,
                    )
                )
                if item["status"] != ReportStatus.SUBMITTED.value:
                    db.add(
                        Assignment(
                            report_id=report.id,
                            department_id=dept.id,
                            assigned_via=AssignmentVia.RULE.value,
                            reason=(
                                "Auto-routed synthetic ticket by category rule "
                                f"({item['category']})."
                            ),
                            assigned_at=created_at + timedelta(minutes=2),
                        )
                    )
                    db.add(
                        StatusEvent(
                            report_id=report.id,
                            actor_role="system",
                            old_status=ReportStatus.SUBMITTED.value,
                            new_status=item["status"],
                            note=f"Seeded demo state: {item['status'].replace('_', ' ')}.",
                            is_public=True,
                            created_at=created_at + timedelta(minutes=5),
                        )
                    )

                db.add(
                    Prediction(
                        report_id=report.id,
                        status=PredictionStatus.COMPLETED.value,
                        mode=PredictionMode.MOCK.value,
                        model_version="mock-v0",
                        suggested_category=(
                            item["category"] if item["confidence"] is not None else None
                        ),
                        label=(
                            "D40_pothole"
                            if item["category"] == IssueCategory.POTHOLE.value
                            else "unsupported_for_cv"
                        ),
                        confidence=item["confidence"],
                        needs_review=item["needs_review"],
                        summary=(
                            "Mock CV suggestion for demo UI — not a real model inference."
                            if item["confidence"] is not None
                            else "Category outside road-damage CV scope; manual review recommended."
                        ),
                        boxes=item["boxes"],
                        inference_ms=18,
                        created_at=created_at,
                        completed_at=created_at + timedelta(seconds=1),
                    )
                )
                logger.info("Seeded synthetic report: %s", item["ticket_code"])

        db.commit()
        logger.info("Seed completed successfully.")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed()

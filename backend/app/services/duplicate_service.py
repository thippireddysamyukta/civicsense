"""Duplicate candidate detection combining spatial distance, text similarity, and pHash.

PostgreSQL path (production / Docker):
- Uses PostGIS ST_DWithin on geography(Point, 4326) with GiST index for exact meter radius.
- Uses pg_trgm similarity() for fast trigram text overlap (no extra ML model needed).
- Compares 64-bit perceptual image hashes (dHash) for near-identical reposts.

SQLite fallback path (local pure-Python unit tests only):
- Uses Haversine distance + Python trigram Jaccard similarity.

Important rule (Slide 10): NEVER silently merge tickets — only create reviewable candidates.
"""

import math
import re
from dataclasses import dataclass

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.duplicate import DuplicateCandidate
from app.models.enums import DuplicateReviewState
from app.models.media import Media
from app.models.report import Report
from app.services.image_service import hamming_distance_hex
from app.services.workflow_service import OPEN_STATUSES

_EARTH_RADIUS_M = 6_371_000.0
_WORD_RE = re.compile(r"[a-z0-9]+")


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two EPSG:4326 points in meters."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * _EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(a)))


def trigram_similarity(a: str, b: str) -> float:
    """Lightweight character trigram Jaccard similarity matching pg_trgm intuition."""

    def _trigrams(s: str) -> set[str]:
        cleaned = " ".join(_WORD_RE.findall(s.lower()))
        if not cleaned:
            return set()
        padded = f"  {cleaned} "
        return {padded[i : i + 3] for i in range(max(0, len(padded) - 2))}

    ta, tb = _trigrams(a), _trigrams(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


@dataclass(frozen=True)
class ScoredCandidate:
    canonical_id: object
    distance_m: float
    similarity_score: float
    signals: dict


def compute_duplicate_score(
    distance_m: float,
    radius_m: float,
    same_category: bool,
    text_sim: float,
    phash_distance: int | None,
    phash_max_distance: int = 12,
) -> tuple[float, dict]:
    """Combine transparent spatial, category, text, and perceptual-hash signals into [0, 1]."""
    spatial_score = max(0.0, min(1.0, 1.0 - (distance_m / max(radius_m, 1.0))))
    category_score = 1.0 if same_category else 0.25

    phash_score = 0.0
    if phash_distance is not None:
        if phash_distance <= phash_max_distance:
            phash_score = 1.0 - (phash_distance / max(phash_max_distance, 1))
        else:
            phash_score = 0.0

    # Weighted sum; if image hash strongly matches, give it strong bonus
    if phash_distance is not None and phash_distance <= phash_max_distance:
        combined = (
            0.35 * spatial_score + 0.15 * category_score + 0.20 * text_sim + 0.30 * phash_score
        )
    else:
        combined = 0.45 * spatial_score + 0.25 * category_score + 0.30 * text_sim

    combined = round(min(1.0, combined), 4)
    reasons: list[str] = [f"Within {distance_m:.1f} m"]
    if same_category:
        reasons.append("Same category")
    if text_sim >= 0.30:
        reasons.append(f"Similar text ({text_sim:.2f})")
    if phash_distance is not None and phash_distance <= phash_max_distance:
        reasons.append(f"Near-duplicate photo (dHash diff={phash_distance})")

    signals = {
        "spatial_score": round(spatial_score, 3),
        "category_match": same_category,
        "text_similarity": round(text_sim, 3),
        "phash_distance": phash_distance,
        "reasons": reasons,
    }
    return combined, signals


def find_and_store_duplicates(
    db: Session,
    report: Report,
    settings: Settings,
    submission_phash: str | None = None,
) -> list[DuplicateCandidate]:
    """Find nearby open candidate duplicates and persist them for admin review."""
    radius = settings.duplicate_radius_meters
    is_pg = db.bind is not None and db.bind.dialect.name == "postgresql"

    candidates_raw: list[tuple[Report, float, float]] = []

    if is_pg:
        # Real PostGIS geography ST_DWithin (meters) + pg_trgm similarity
        rows = db.execute(
            text(
                """
                SELECT
                    r.id,
                    ST_Distance(
                        r.geom,
                        ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography
                    ) AS distance_m,
                    COALESCE(similarity(r.description, :desc), 0.0) AS text_sim
                FROM reports r
                WHERE r.id <> :report_id
                  AND r.status = ANY(:open_statuses)
                  AND ST_DWithin(
                      r.geom,
                      ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography,
                      :radius
                  )
                ORDER BY distance_m ASC
                LIMIT 20
                """
            ),
            {
                "lon": report.longitude,
                "lat": report.latitude,
                "desc": report.description or "",
                "report_id": report.id,
                "open_statuses": list(OPEN_STATUSES),
                "radius": radius,
            },
        ).fetchall()

        if rows:
            ids = [r.id for r in rows]
            fetched = {
                rep.id: rep for rep in db.scalars(select(Report).where(Report.id.in_(ids))).all()
            }
            for r in rows:
                rep = fetched.get(r.id)
                if rep is not None:
                    candidates_raw.append((rep, float(r.distance_m), float(r.text_sim)))
    else:
        # Pure-Python Haversine + trigram fallback (SQLite tests)
        others = db.scalars(
            select(Report).where(
                Report.id != report.id,
                Report.status.in_(list(OPEN_STATUSES)),
            )
        ).all()
        for other in others:
            dist = haversine_meters(
                report.latitude, report.longitude, other.latitude, other.longitude
            )
            if dist <= radius:
                sim = trigram_similarity(report.description or "", other.description or "")
                candidates_raw.append((other, dist, sim))

    if not candidates_raw:
        return []

    # Fetch submission perceptual hashes for candidate comparison
    cand_ids = [c[0].id for c in candidates_raw]
    media_hashes: dict = {}
    for m in db.scalars(
        select(Media).where(Media.report_id.in_(cand_ids), Media.kind == "submission")
    ).all():
        media_hashes.setdefault(m.report_id, m.phash)

    created: list[DuplicateCandidate] = []
    for cand, dist_m, text_sim in candidates_raw:
        same_cat = cand.category == report.category
        phash_dist = (
            hamming_distance_hex(submission_phash, media_hashes.get(cand.id))
            if submission_phash
            else None
        )
        score, signals = compute_duplicate_score(
            distance_m=dist_m,
            radius_m=radius,
            same_category=same_cat,
            text_sim=text_sim,
            phash_distance=phash_dist,
            phash_max_distance=settings.duplicate_phash_max_distance,
        )
        if score < settings.duplicate_min_combined_score:
            continue

        # Skip if pair already recorded
        existing = db.scalar(
            select(DuplicateCandidate).where(
                DuplicateCandidate.report_id == report.id,
                DuplicateCandidate.canonical_id == cand.id,
            )
        )
        if existing is not None:
            continue

        dup = DuplicateCandidate(
            report_id=report.id,
            canonical_id=cand.id,
            distance_m=round(dist_m, 2),
            similarity_score=score,
            match_signals=signals,
            review_state=DuplicateReviewState.CANDIDATE.value,
        )
        db.add(dup)
        created.append(dup)

    return created


def nearby_open_summary(
    db: Session,
    lat: float,
    lon: float,
    radius_m: float,
) -> tuple[int, dict[str, int]]:
    """Return privacy-safe count & category breakdown of open reports near (lat, lon)."""
    is_pg = db.bind is not None and db.bind.dialect.name == "postgresql"
    counts: dict[str, int] = {}

    if is_pg:
        rows = db.execute(
            text(
                """
                SELECT r.category, COUNT(*) AS cnt
                FROM reports r
                WHERE r.status = ANY(:open_statuses)
                  AND ST_DWithin(
                      r.geom,
                      ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography,
                      :radius
                  )
                GROUP BY r.category
                """
            ),
            {
                "lon": lon,
                "lat": lat,
                "radius": radius_m,
                "open_statuses": list(OPEN_STATUSES),
            },
        ).fetchall()
        for row in rows:
            counts[str(row.category)] = int(row.cnt)
    else:
        open_reports = db.scalars(
            select(Report).where(Report.status.in_(list(OPEN_STATUSES)))
        ).all()
        for rep in open_reports:
            if haversine_meters(lat, lon, rep.latitude, rep.longitude) <= radius_m:
                counts[rep.category] = counts.get(rep.category, 0) + 1

    return sum(counts.values()), counts

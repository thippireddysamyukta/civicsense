"""Deterministic rule-based routing engine (Slide 9: rules decide, AI only assists)."""

from dataclasses import dataclass

from app.core.enums import IssueCategory

CATEGORY_TO_DEPARTMENT_SLUG: dict[str, str] = {
    IssueCategory.POTHOLE.value: "roads",
    IssueCategory.GARBAGE.value: "sanitation",
    IssueCategory.STREETLIGHT.value: "electrical",
    IssueCategory.WATER_LEAK.value: "water",
    IssueCategory.OTHER.value: "general",
}


@dataclass(frozen=True)
class RoutingDecision:
    department_slug: str
    needs_manual_review: bool
    reason: str
    effective_category: str


def decide_routing(
    user_category: str,
    ai_suggested_category: str | None = None,
    ai_confidence: float | None = None,
    confidence_threshold: float = 0.55,
) -> RoutingDecision:
    """Apply deterministic routing rules.

    Safety rules:
    - Never silently override an explicit citizen category with a low-confidence AI prediction.
    - If user chose 'other' AND AI has high-confidence supported suggestion, suggest route
      but still keep needs_manual_review=True for human verification.
    - Unknown categories always route to the 'general' manual review queue.
    """
    normalized_user = (user_category or IssueCategory.OTHER.value).lower().strip()
    normalized_ai = ai_suggested_category.lower().strip() if ai_suggested_category else None

    if (
        normalized_user in CATEGORY_TO_DEPARTMENT_SLUG
        and normalized_user != IssueCategory.OTHER.value
    ):
        dept_slug = CATEGORY_TO_DEPARTMENT_SLUG[normalized_user]
        disagrees = (
            normalized_ai is not None
            and normalized_ai != normalized_user
            and ai_confidence is not None
            and ai_confidence >= confidence_threshold
        )
        if disagrees:
            return RoutingDecision(
                department_slug=dept_slug,
                needs_manual_review=True,
                effective_category=normalized_user,
                reason=(
                    f"Routed by citizen category '{normalized_user}' -> '{dept_slug}'. "
                    f"Flagged for review because AI suggested '{normalized_ai}' "
                    f"(score={ai_confidence:.2f})."
                ),
            )
        return RoutingDecision(
            department_slug=dept_slug,
            needs_manual_review=False,
            effective_category=normalized_user,
            reason=f"Deterministic rule: '{normalized_user}' -> '{dept_slug}'.",
        )

    # User chose 'other' or an unrecognized category
    if (
        normalized_ai in CATEGORY_TO_DEPARTMENT_SLUG
        and normalized_ai != IssueCategory.OTHER.value
        and ai_confidence is not None
        and ai_confidence >= confidence_threshold
    ):
        dept_slug = CATEGORY_TO_DEPARTMENT_SLUG[normalized_ai]
        return RoutingDecision(
            department_slug=dept_slug,
            needs_manual_review=True,
            effective_category=normalized_ai,
            reason=(
                f"Citizen selected 'other'; high-confidence AI suggestion '{normalized_ai}' "
                f"(score={ai_confidence:.2f}) routed to '{dept_slug}' pending human review."
            ),
        )

    return RoutingDecision(
        department_slug="general",
        needs_manual_review=True,
        effective_category=IssueCategory.OTHER.value,
        reason="Unknown or ambiguous category routed to general manual review queue.",
    )

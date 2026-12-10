"""Policy Agent – the master gate.

The Grievance Category Master is the single source of truth. Nothing here hard-codes a category list:
we read ``sensitive``, ``identity_hiding``, ``auto_resolution_allowed`` and ``policy_note`` from the row and
may only make handling *stricter* (extra safety-net signals), never looser.

CRITICAL RULE: a sensitive case is never auto-resolved. ``Grievance.save`` enforces this again at model level.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

from django.conf import settings

from core.models import Category


@dataclass
class PolicyDecision:
    human_review: bool
    auto_resolve_allowed: bool
    sensitive: bool
    identity_hiding: bool
    rule: str
    reasons: list = field(default_factory=list)
    confidence: float = 0.0
    threshold: float = 0.0
    escalating_signals: list = field(default_factory=list)

    def as_dict(self) -> dict:
        return asdict(self)


def evaluate(category: Category | None, confidence: float, indicators: list[str], alternatives: list[dict],
             rag_cases: list[dict]) -> PolicyDecision:
    threshold = settings.NIVARAN["CONFIDENCE_THRESHOLD"]
    reasons: list[str] = []
    signals: list[str] = []

    if category is None:
        return PolicyDecision(
            human_review=True, auto_resolve_allowed=False, sensitive=bool(indicators), identity_hiding=bool(indicators),
            rule="No category could be determined -> human review (the AI never rejects or guesses a closure).",
            reasons=["category undetermined"], confidence=confidence, threshold=threshold,
            escalating_signals=list(indicators),
        )

    sensitive = category.sensitive
    identity = category.identity_hiding
    auto_ok = category.auto_resolution_allowed

    rule = (f"Category Master {category.category_id} ({category.label}): sensitive={category.sensitive}, "
            f"identity_hiding={category.identity_hiding}, auto_resolution_allowed={category.auto_resolution_allowed}"
            f" -> “{category.policy_note}”")
    if category.sensitive:
        reasons.append("Category is flagged sensitive in the Category Master")
    if not category.auto_resolution_allowed:
        reasons.append("auto_resolution_allowed=False in the Category Master")

    # --- safety-net signals: can only tighten the decision ------------------------------------
    if indicators and not sensitive:
        signals.append(f"text mentions sensitive indicators: {', '.join(indicators)}")
    alt_sensitive = [a["category_id"] for a in alternatives
                     if a.get("score", 0) >= 0.25 and Category.objects.filter(category_id=a["category_id"], sensitive=True).exists()]
    if alt_sensitive and not sensitive:
        signals.append(f"a sensitive category is a close alternative: {', '.join(alt_sensitive)}")
    if rag_cases and not sensitive:
        weight = sum(max(c["similarity"], 0) ** 2 for c in rag_cases) or 1.0
        s_share = sum(max(c["similarity"], 0) ** 2 for c in rag_cases if c.get("sensitive")) / weight
        top3_sensitive = sum(1 for c in rag_cases[:3] if c.get("sensitive"))
        if s_share >= 0.4 or top3_sensitive >= 2:
            signals.append(f"{s_share:.0%} of the most similar past cases were sensitive ({top3_sensitive} of the top 3)")
    if signals:
        sensitive = True
        identity = True  # conservative: protect the complainant while a human decides
        reasons.extend(signals)

    low_conf = confidence < threshold
    if low_conf:
        reasons.append(f"confidence {confidence:.2f} is below the threshold {threshold:.2f}")

    human = sensitive or (not auto_ok) or low_conf
    if sensitive:
        auto_ok = False
    if not human:
        reasons.append("Non-sensitive category, auto-resolution allowed, confidence above threshold")
    return PolicyDecision(
        human_review=human, auto_resolve_allowed=not human, sensitive=sensitive, identity_hiding=identity, rule=rule,
        reasons=reasons, confidence=round(confidence, 3), threshold=threshold, escalating_signals=signals,
    )

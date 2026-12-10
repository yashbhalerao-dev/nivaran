"""Regression guard on the offline classifier. NOTE: the 55 complaints were written by the developers and used while tuning
the multilingual lexicon, so this is a *dev-set* check, not an unbiased accuracy claim."""
import pytest

from agents import intake, policy, retrieval
from core.models import Category

from .eval_set import EVAL_SET

pytestmark = pytest.mark.django_db


def _run():
    rows = []
    for text, expected in EVAL_SET:
        d = intake._rules_engine(text, "en")
        cat = Category.objects.filter(category_id=d.category_id).first()
        cases = retrieval.search(text, k=5)
        conf = 0.7 * d.confidence + 0.3 * retrieval.category_votes(cases).get(d.category_id, 0)
        dec = policy.evaluate(cat, conf, d.sensitive_indicators, d.alternatives, cases)
        rows.append((text, expected, d.category_id, dec))
    return rows


def test_no_expected_sensitive_complaint_is_ever_auto_resolved():
    sensitive = set(Category.objects.filter(sensitive=True).values_list("category_id", flat=True))
    unsafe = [(t[:60], e) for t, e, _, dec in _run() if e in sensitive and not dec.human_review]
    assert unsafe == []


def test_dev_set_accuracy_does_not_regress():
    rows = _run()
    acc = sum(1 for _, e, got, _ in rows if e == got) / len(rows)
    assert acc >= 0.80, f"dev-set accuracy fell to {acc:.0%}"


def test_confident_auto_resolutions_are_mostly_right():
    kept = [(e, got) for _, e, got, dec in _run() if dec.auto_resolve_allowed]
    precision = sum(1 for e, g in kept if e == g) / max(1, len(kept))
    assert precision >= 0.85, f"precision of auto-resolved cases fell to {precision:.0%}"

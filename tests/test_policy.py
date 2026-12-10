"""The master gate: the Category Master is the source of truth and the AI can only ever be stricter."""
import pytest

from agents import policy
from core.models import Category

pytestmark = pytest.mark.django_db


def test_master_has_the_official_shape():
    assert Category.objects.count() == 30
    assert Category.objects.filter(sensitive=True).exists()
    assert Category.objects.filter(auto_resolution_allowed=True).exists()


def test_every_sensitive_category_always_goes_to_a_human():
    for cat in Category.objects.filter(sensitive=True):
        for conf in (0.0, 0.7, 0.99, 1.0):
            d = policy.evaluate(cat, conf, [], [], [])
            assert d.human_review and not d.auto_resolve_allowed, (cat.category_id, conf)


def test_every_category_that_forbids_auto_resolution_goes_to_a_human():
    for cat in Category.objects.filter(auto_resolution_allowed=False):
        d = policy.evaluate(cat, 0.99, [], [], [])
        assert d.human_review and not d.auto_resolve_allowed, cat.category_id


def test_routine_category_with_high_confidence_may_auto_resolve():
    cat = Category.objects.filter(sensitive=False, auto_resolution_allowed=True).first()
    d = policy.evaluate(cat, 0.95, [], [], [])
    assert d.auto_resolve_allowed and not d.human_review


def test_low_confidence_goes_to_a_human():
    cat = Category.objects.filter(sensitive=False, auto_resolution_allowed=True).first()
    d = policy.evaluate(cat, 0.40, [], [], [])
    assert d.human_review and any("below the threshold" in r for r in d.reasons)


def test_safety_indicators_can_only_tighten():
    cat = Category.objects.filter(sensitive=False, auto_resolution_allowed=True).first()
    d = policy.evaluate(cat, 0.99, ["women_safety"], [], [])
    assert d.human_review and d.sensitive and d.identity_hiding and d.escalating_signals


def test_undetermined_category_is_never_guessed_or_rejected():
    d = policy.evaluate(None, 0.1, [], [], [])
    assert d.human_review and not d.auto_resolve_allowed
    assert "never rejects" in d.rule


def test_sensitive_alternative_category_tightens():
    routine = Category.objects.filter(sensitive=False, auto_resolution_allowed=True).first()
    sens = Category.objects.filter(sensitive=True).first()
    d = policy.evaluate(routine, 0.99, [], [{"category_id": sens.category_id, "score": 0.4}], [])
    assert d.human_review and d.sensitive


def test_threshold_is_configurable(settings):
    settings.NIVARAN = {**settings.NIVARAN, "CONFIDENCE_THRESHOLD": 0.9}
    cat = Category.objects.filter(sensitive=False, auto_resolution_allowed=True).first()
    assert policy.evaluate(cat, 0.85, [], [], []).human_review
    assert not policy.evaluate(cat, 0.95, [], [], []).human_review

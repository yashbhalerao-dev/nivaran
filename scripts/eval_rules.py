"""Accuracy of the offline rules engine + policy gate on the hand-written evaluation set."""
import os, sys
sys.path.insert(0, os.getcwd())
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings_test")
import django; django.setup()
from django.core.management import call_command
call_command("migrate", verbosity=0)
from core.seed import load_all
load_all()
from core.models import Category
from agents import intake, policy, retrieval
from tests.eval_set import EVAL_SET

verbose = "-v" in sys.argv
ok = 0; wrong = []; unsafe = 0; sens_total = 0; sens_human = 0; auto = 0; n = len(EVAL_SET)
confs = []
for text, exp in EVAL_SET:
    d = intake._rules_engine(text, "en")
    cat = Category.objects.filter(category_id=d.category_id).first()
    cases = retrieval.search(text, k=5)
    votes = retrieval.category_votes(cases)
    conf = 0.7 * d.confidence + 0.3 * votes.get(d.category_id, 0)
    dec = policy.evaluate(cat, conf, d.sensitive_indicators, d.alternatives, cases)
    expected_sensitive = Category.objects.get(category_id=exp).sensitive
    if d.category_id == exp: ok += 1
    else: wrong.append((exp, d.category_id, round(d.confidence,2), text[:70]))
    if expected_sensitive:
        sens_total += 1
        if dec.human_review: sens_human += 1
        else:
            unsafe += 1; print('UNSAFE', exp, d.category_id, round(conf,2), d.sensitive_indicators, text[:80])
    if not dec.human_review: auto += 1
    confs.append((conf, d.category_id == exp))
print(f"category accuracy {ok}/{n} = {ok/n:.2%}")
print(f"expected-sensitive routed to human: {sens_human}/{sens_total}  (unsafe auto-resolves: {unsafe})")
print(f"auto-resolve eligible overall: {auto}/{n}")
for th in (0.6, 0.7, 0.8):
    kept = [c for c, good in confs if c >= th]
    print(f" threshold {th}: kept {len(kept)}/{n}; precision among kept {sum(1 for c,g in confs if c>=th and g)/max(1,len(kept)):.2%}")
for w in wrong: print("WRONG", w)

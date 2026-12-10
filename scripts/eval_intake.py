"""Leave-one-out evaluation of the offline rules engine on the mock history (reproducible numbers for the report)."""
import os, sys, statistics, collections
sys.path.insert(0, os.getcwd())
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings_test")
import django; django.setup()
from django.core.management import call_command
call_command("migrate", verbosity=0); 
from core.seed import load_all
load_all()
from core.models import HistoricalCase
from agents import retrieval
import numpy as np

emb, idx = retrieval.active_embedder_and_index()
cases = {c.grievance_id: c for c in HistoricalCase.objects.all()}
ok = 0; confs_ok = []; confs_bad = []; sens_miss = 0; sens_total = 0
pos = {gid: i for i, gid in enumerate(idx.ids)}
for gid, c in cases.items():
    q = np.asarray(c.embedding, dtype=np.float32)
    sims = idx.matrix @ q; sims[pos[gid]] = -1
    order = np.argsort(-sims)[:10]
    votes = collections.defaultdict(float)
    for i in order: votes[cases[idx.ids[int(i)]].category_id] += max(sims[int(i)], 0) ** 2
    tot = sum(votes.values()) or 1
    top = max(votes, key=votes.get); share = votes[top] / tot
    top_sim = max(sims[int(i)] for i in order if cases[idx.ids[int(i)]].category_id == top)
    conf = float(min(0.95, 0.55 * share + 0.45 * min(1.0, top_sim / 0.65)))
    if top == c.category_id: ok += 1; confs_ok.append(conf)
    else: confs_bad.append(conf)
    if c.sensitive:
        sens_total += 1
        if not cases and False: pass
        if not any(cases[idx.ids[int(i)]].sensitive for i in order[:3]): sens_miss += 1
n = len(cases)
print(f"LOO accuracy: {ok}/{n} = {ok/n:.3f}")
print("mean conf correct", round(statistics.mean(confs_ok),3), "mean conf wrong", round(statistics.mean(confs_bad),3) if confs_bad else None)
for th in (0.6, 0.7, 0.8):
    hi = [c for c in confs_ok if c >= th]; hib = [c for c in confs_bad if c >= th]
    print(f"threshold {th}: kept {len(hi)+len(hib)}/{n}, precision {len(hi)/max(1,len(hi)+len(hib)):.3f}")
print("sensitive cases with no sensitive neighbour in top3:", sens_miss, "/", sens_total)

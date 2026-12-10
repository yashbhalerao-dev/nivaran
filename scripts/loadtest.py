#!/usr/bin/env python3
"""Small load test: many people reading and a share of them filing complaints at the same moment.

    NIVARAN_OFFICER_KEY=load-key NIVARAN_THROTTLE_ANON=100000/min gunicorn config.wsgi -w 4 --threads 2 -b 127.0.0.1:8000   # throttling off for the test
    python scripts/loadtest.py --base http://127.0.0.1:8000 --users 40 --seconds 30 --key load-key

Complaints can only be filed by a confirmed citizen, so the simulated visitors file with the service key (`X-Officer-Key`, set above);
that exercises the same pipeline. Reading, tracking and the public figures need nothing.

Reports requests per second, error count and latency percentiles for each kind of request. Results depend on the machine and the
database (SQLite serialises writes; PostgreSQL does not), so compare runs on the same setup. Complaints created here are synthetic.
"""
import argparse
import random
import statistics
import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

import requests

TEXTS = [
    "Big pothole on the main road near Bhokar bus stand since last week, many bikes are slipping",
    "No water supply in our lane in Kinwat for four days, tankers are not coming",
    "Garbage has not been collected in Deglur market area for a week and it smells badly",
    "Street light not working near Hadgaon bus stand for two weeks, the road is dark at night",
    "The primary school in Mukhed has a broken toilet door and no water for children",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--key", default="demo-officer", help="service key the server was started with (NIVARAN_OFFICER_KEY); filing needs it")
    ap.add_argument("--users", type=int, default=40)
    ap.add_argument("--seconds", type=int, default=30)
    ap.add_argument("--write-share", type=float, default=0.25, help="share of iterations that file a complaint")
    args = ap.parse_args()
    lat = defaultdict(list)
    errors = defaultdict(int)
    lock = threading.Lock()
    stop = time.time() + args.seconds
    refs: list[str] = []

    def timed(kind, fn):
        t = time.perf_counter()
        try:
            r = fn()
            ok = r.status_code < 400
        except requests.RequestException:
            ok = False
        dt = (time.perf_counter() - t) * 1000
        with lock:
            lat[kind].append(dt)
            if not ok:
                errors[kind] += 1
        return r if ok else None

    def user(_):
        s = requests.Session()
        s.headers["X-Officer-Key"] = args.key
        while time.time() < stop:
            roll = random.random()
            if roll < args.write_share:
                r = timed("file a complaint (full pipeline)", lambda: s.post(f"{args.base}/api/grievances/submit/", timeout=60, json={
                    "text": random.choice(TEXTS), "confirmed": True, "contact": {"name": "Load Test", "email": "", "phone": "", "consent": False}}))
                if r is not None:
                    ref = (r.json().get("tracking") or {}).get("reference_no")
                    if ref:
                        with lock:
                            refs.append(ref)
            elif roll < 0.55 and refs:
                ref = random.choice(refs)
                timed("track a complaint", lambda ref=ref: s.get(f"{args.base}/api/track/{ref}/", timeout=30))
            elif roll < 0.8:
                timed("public figures", lambda: s.get(f"{args.base}/api/public/stats/", timeout=30))
            else:
                timed("home page", lambda: s.get(f"{args.base}/", timeout=30))
            time.sleep(random.uniform(0.05, 0.25))

    def pct(vals, p):
        return vals[min(len(vals) - 1, int(len(vals) * p))]

    t0 = time.time()
    with ThreadPoolExecutor(args.users) as pool:
        list(pool.map(user, range(args.users)))
    wall = time.time() - t0
    total = sum(len(v) for v in lat.values())
    print(f"{args.users} simulated people for {wall:.0f}s: {total} requests, {total / wall:.1f} requests/s, {sum(errors.values())} errors\n")
    print(f"{'request':<38}{'count':>7}{'errors':>8}{'p50 ms':>9}{'p95 ms':>9}{'p99 ms':>9}")
    for kind, vals in sorted(lat.items()):
        vals.sort()
        print(f"{kind:<38}{len(vals):>7}{errors[kind]:>8}{pct(vals, 0.5):>9.0f}{pct(vals, 0.95):>9.0f}{pct(vals, 0.99):>9.0f}")
    print(f"\nmedian of all requests: {statistics.median(x for v in lat.values() for x in v):.0f} ms")


if __name__ == "__main__":
    main()

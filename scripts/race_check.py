"""Files several complaints about one incident at the same moment and checks they all end up in ONE incident group.

Run it against PostgreSQL (SQLite takes turns by itself, so it proves little there), with the reference data loaded:
    DATABASE_URL=postgres://user:pass@host/db python manage.py migrate && python manage.py load_seed_data
    DATABASE_URL=... python scripts/race_check.py [--rounds 12] [--reports 6]

It uses invented complaints in four talukas and marks the earlier ones closed between rounds, so run it on a test database,
not on one that holds real complaints. Exit code 1 if any round splits an incident.
"""
import argparse
import os
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.db import connection  # noqa: E402
from django.utils import timezone  # noqa: E402

from agents import intake, orchestrator  # noqa: E402
from grievances.models import Grievance, Status  # noqa: E402

TEMPLATES = [
    "Big pothole on the main road near {t} bus stand since last week, many bikes are slipping",
    "There is a big pothole on the main road near the {t} bus stand, bikes are slipping every day",
    "Huge pothole on main road close to {t} bus stand for a week, bikes slipping daily",
    "Pothole on the main road at {t} bus stand, very big, since last week and bikes slip",
    "Main road near {t} bus stand has a big pothole since a week and bikes are slipping",
    "{t} bus stand main road big pothole, many bikes slipping since last week",
]
TALUKAS = ["Mahur", "Mudkhed", "Kinwat", "Himayatnagar"]
problems: list[str] = []


def file_one(taluka: str, i: int, tag: str) -> None:
    try:
        draft = intake.analyze(TEMPLATES[i % len(TEMPLATES)].format(t=taluka)).as_dict()
        orchestrator.create_grievance(draft, contact={}, channel="api", citizen=None, session_id=f"race-{tag}-{i}")
    except Exception as exc:  # noqa: BLE001 - report every failure, do not stop the other threads
        problems.append(f"{taluka} report {i}: {type(exc).__name__}: {str(exc)[:120]}")
    finally:
        connection.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rounds", type=int, default=12)
    ap.add_argument("--reports", type=int, default=6, help="complaints per round (the first is filed alone, the rest all at once)")
    a = ap.parse_args()
    if connection.vendor != "postgresql":
        print("Note: this is not PostgreSQL, so the check is much weaker than on the real database.")
    split = 0
    for n in range(a.rounds):
        t = TALUKAS[n % len(TALUKAS)]
        Grievance.objects.filter(taluka=t).update(status=Status.CLOSED)  # earlier test reports are no longer candidates
        start = timezone.now()
        file_one(t, 0, n)
        threads = [threading.Thread(target=file_one, args=(t, i, n)) for i in range(1, a.reports)]
        [x.start() for x in threads]
        [x.join() for x in threads]
        groups = list(Grievance.objects.filter(taluka=t, created_at__gte=start).values_list("group__code", flat=True))
        ok = len(groups) == a.reports and len(set(groups)) == 1 and None not in groups
        split += not ok
        print(f"round {n + 1:2d} {t:13s} reports={len(groups)} incident groups={sorted({g or 'NONE' for g in groups})} {'OK' if ok else 'SPLIT'}")
    for p in problems:
        print("ERROR", p)
    print(f"\n{'FAILED' if split or problems else 'OK'}: {split} of {a.rounds} rounds split an incident, {len(problems)} errors")
    return 1 if split or problems else 0


if __name__ == "__main__":
    sys.exit(main())

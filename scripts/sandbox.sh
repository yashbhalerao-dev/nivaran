#!/usr/bin/env bash
# Build a throw-away database with the seed data, demo accounts and demo complaints, then print how to run against it.
# usage: scripts/sandbox.sh /tmp/my-sandbox.sqlite3
set -euo pipefail
DB="${1:?give a path for the sqlite file}"
cd "$(dirname "$0")/.."
rm -f "$DB" "$DB-wal" "$DB-shm"
export DATABASE_URL="sqlite:///$DB" DJANGO_SECRET_KEY="${DJANGO_SECRET_KEY:-sandbox-key}" LLM_PROVIDER=none NIVARAN_OFFICER_KEY=demo-officer
PY="${PYTHON:-.venv/bin/python}"
$PY manage.py migrate -v 0
$PY manage.py load_seed_data >/dev/null
$PY manage.py create_demo_users --password demo-pass-123 >/dev/null
$PY manage.py create_demo_cases >/dev/null
echo "sandbox ready: $DB"
echo "run:  DATABASE_URL=sqlite:///$DB DJANGO_SECRET_KEY=x LLM_PROVIDER=none $PY manage.py runserver 127.0.0.1:PORT"
echo "citizen: citizen@nivaran.demo / demo-pass-123   officer: officer.works@nivaran.demo   supervisor: supervisor@nivaran.demo (same password)"

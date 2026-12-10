"""Load and validate the three reference CSV datasets into the database."""
from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

from django.conf import settings
from django.db import transaction

from .models import Category, Department, HistoricalCase

SEED_DIR = Path(settings.BASE_DIR) / "data" / "seed"

REQUIRED = {
    "department_directory.csv": {"department_id", "department_name", "service_scope", "mock_webhook_id", "is_real_contact"},
    "grievance_category_master.csv": {
        "category_id", "category", "subcategory", "responsible_department_id", "default_assignee", "sla_days",
        "sensitive", "identity_hiding", "default_priority", "auto_resolution_allowed",
    },
    "mock_grievance_history.csv": {
        "grievance_id", "complaint_text", "category_id", "department_id", "broad_location_taluka",
        "broad_location_locality", "submission_date", "status", "priority", "sla_days", "sensitive",
        "identity_hiding", "resolution_actor", "ai_auto_closed",
    },
}


PRIMARY_KEY = {
    "department_directory.csv": "department_id",
    "grievance_category_master.csv": "category_id",
    "mock_grievance_history.csv": "grievance_id",
}


class SeedError(Exception):
    pass


def _b(value) -> bool:
    return str(value).strip().lower() in {"true", "1", "yes"}


def _d(value) -> date | None:
    value = (value or "").strip()
    return date.fromisoformat(value) if value else None


def _read(name: str, seed_dir: Path) -> list[dict]:
    path = seed_dir / name
    if not path.exists():
        raise SeedError(f"missing dataset file: {path}")
    with open(path, encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        missing = REQUIRED[name] - set(reader.fieldnames or [])
        if missing:
            raise SeedError(f"{name}: missing columns {sorted(missing)}")
        rows = list(reader)
    key = PRIMARY_KEY[name]
    ids = [r[key] for r in rows]
    if len(ids) != len(set(ids)):
        raise SeedError(f"{name}: duplicate values in {key}")
    return rows


@transaction.atomic
def load_all(seed_dir: Path | str | None = None, reset: bool = False, embed: bool = True) -> dict:
    seed_dir = Path(seed_dir or SEED_DIR)
    depts = _read("department_directory.csv", seed_dir)
    cats = _read("grievance_category_master.csv", seed_dir)
    hist = _read("mock_grievance_history.csv", seed_dir)

    dept_ids = {d["department_id"] for d in depts}
    cat_ids = {c["category_id"] for c in cats}
    for c in cats:
        if c["responsible_department_id"] not in dept_ids:
            raise SeedError(f"category {c['category_id']} points to unknown department {c['responsible_department_id']}")
    for h in hist:
        if h["category_id"] not in cat_ids:
            raise SeedError(f"{h['grievance_id']}: unknown category {h['category_id']}")
        if h["department_id"] not in dept_ids:
            raise SeedError(f"{h['grievance_id']}: unknown department {h['department_id']}")

    if reset:
        HistoricalCase.objects.all().delete()

    for d in depts:
        Department.objects.update_or_create(
            department_id=d["department_id"],
            defaults=dict(
                name=d["department_name"], service_scope=d["service_scope"],
                jurisdiction_type=d.get("jurisdiction_type", ""), jurisdiction_mapping=d.get("jurisdiction_mapping", ""),
                contact_email_demo=d.get("contact_email_demo", ""), contact_channel=d.get("contact_channel", ""),
                mock_webhook_id=d["mock_webhook_id"], is_real_contact=_b(d["is_real_contact"]), notes=d.get("notes", ""),
            ),
        )
    for c in cats:
        Category.objects.update_or_create(
            category_id=c["category_id"],
            defaults=dict(
                category=c["category"], subcategory=c["subcategory"], department_id=c["responsible_department_id"],
                default_assignee=c["default_assignee"], sla_days=int(c["sla_days"]), sensitive=_b(c["sensitive"]),
                identity_hiding=_b(c["identity_hiding"]), default_priority=c["default_priority"].upper(),
                auto_resolution_allowed=_b(c["auto_resolution_allowed"]), policy_note=c.get("policy_note", ""),
            ),
        )
    existing = set(HistoricalCase.objects.values_list("grievance_id", flat=True))
    new_rows = []
    for h in hist:
        if h["grievance_id"] in existing:
            continue
        new_rows.append(HistoricalCase(
            grievance_id=h["grievance_id"], complaint_text=h["complaint_text"], category_id=h["category_id"],
            department_id=h["department_id"], taluka=h["broad_location_taluka"],
            locality=h.get("broad_location_locality", ""), submission_date=_d(h["submission_date"]),
            resolution_date=_d(h.get("resolution_date")), status=h["status"], resolution_text=h.get("resolution_text", ""),
            citizen_feedback=h.get("citizen_feedback", ""), priority=h["priority"].upper(), sla_days=int(h["sla_days"]),
            sensitive=_b(h["sensitive"]), identity_hiding=_b(h["identity_hiding"]),
            resolution_actor=h.get("resolution_actor", ""), ai_auto_closed=_b(h["ai_auto_closed"]),
            data_origin=h.get("data_origin", ""),
        ))
    HistoricalCase.objects.bulk_create(new_rows, batch_size=200)

    from agents import places, retrieval

    places.clear_cache()
    retrieval.clear_cache()
    embedded = retrieval.embed_history() if embed else 0
    return {
        "departments": Department.objects.count(),
        "categories": Category.objects.count(),
        "history": HistoricalCase.objects.count(),
        "embedded": embedded,
    }

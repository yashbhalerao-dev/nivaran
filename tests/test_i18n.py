"""Every word a person reads exists in English, Hindi and Marathi, and nothing refers to a key that is missing."""
import re
from pathlib import Path

import pytest

from core import i18n

ROOT = Path(__file__).resolve().parent.parent
PLACEHOLDER = re.compile(r"\{(\w+)\}")
DEVANAGARI = re.compile(r"[ऀ-ॿ]")
# strings that are intentionally the same in every language (examples typed in the language people speak, product and file names)
SAME_EVERYWHERE = {"chat.chip.1", "chat.chip.2", "chat.chip.3", "chat.chip.4"}


def entries():
    return i18n.catalogue()


def test_every_key_has_three_filled_languages():
    for key, row in entries().items():
        texts = [row[lang] for lang in ("en", "hi", "mr")] if isinstance(row, dict) else list(row)
        assert len(texts) == 3 and all(isinstance(t, str) and t.strip() for t in texts), key


def test_placeholders_match_in_all_languages():
    for key, row in entries().items():
        texts = [row[lang] for lang in ("en", "hi", "mr")] if isinstance(row, dict) else list(row)
        found = [sorted(set(PLACEHOLDER.findall(t))) for t in texts]
        assert found[0] == found[1] == found[2], f"{key}: {found}"


def test_hindi_and_marathi_are_really_translated():
    missing = []
    for key, row in entries().items():
        en, hi, mr = ([row[lang] for lang in ("en", "hi", "mr")] if isinstance(row, dict) else list(row))
        if key in SAME_EVERYWHERE:
            continue
        for lang, text in (("hi", hi), ("mr", mr)):
            if not DEVANAGARI.search(text) and re.search(r"[A-Za-z]{4,}", PLACEHOLDER.sub("", text)):
                missing.append(f"{key}[{lang}]")
    assert not missing, missing


def _used_keys():
    literal, dynamic = set(), set()
    for path in list((ROOT / "web" / "templates").rglob("*.html")):
        text = path.read_text(encoding="utf-8")
        literal |= set(re.findall(r"{%\s*t\s+'([\w.]+)'", text))
        literal |= set(re.findall(r"{%\s*t\s+\"([\w.]+)\"", text))
    for path in (ROOT / "web" / "static" / "web" / "js").glob("*.js"):
        text = path.read_text(encoding="utf-8")
        literal |= set(re.findall(r"\bT\(\s*[\"']([\w.]+)[\"']", text))
        literal |= set(re.findall(r"\bhasT\(\s*[\"']([\w.]+)[\"']", text))
        dynamic |= {m.split("${")[0] for m in re.findall(r"\bT\(\s*`([\w.]*\$\{[^`]*)`", text)}
        dynamic |= {m.split("${")[0] for m in re.findall(r"\bhasT\(\s*`([\w.]*\$\{[^`]*)`", text)}
    return literal, dynamic


def test_every_key_used_in_templates_and_scripts_exists():
    literal, dynamic = _used_keys()
    cat = entries()
    missing = sorted(k for k in literal if k not in cat)
    assert not missing, missing
    empty_prefix = sorted(p for p in dynamic if p and not any(k.startswith(p) for k in cat))
    assert not empty_prefix, empty_prefix


def test_scripts_do_not_use_page_only_keys():
    """page.* keys are rendered by the server and are not sent to the browser."""
    for path in (ROOT / "web" / "static" / "web" / "js").glob("*.js"):
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"\bT\(\s*[\"']page\.", text), path.name


def test_every_status_level_and_actor_has_a_name():
    cat = entries()
    for key in ("status.SUBMITTED", "status.UNDER_HUMAN_REVIEW", "status.ROUTED", "status.RESOLVED_PENDING", "status.CLOSED",
                "level.LOW", "level.MEDIUM", "level.HIGH", "level.CRITICAL", "actor.AI_SYSTEM", "actor.CITIZEN", "actor.HUMAN_OFFICER", "actor.SYSTEM"):
        assert key in cat, key


def test_every_photo_signal_has_text():
    """A new provenance signal without a translation would show a raw code to an officer."""
    source = (ROOT / "agents" / "provenance.py").read_text(encoding="utf-8")
    codes = set(re.findall(r'add\(\s*"([a-z_]+)"', source))
    codes |= set(re.findall(r'"((?:reused|similar)_(?:same|other)_account)"', source))
    assert len(codes) >= 12, codes
    missing = sorted(c for c in codes if f"prov.{c}" not in entries())
    assert not missing, missing


def test_faq_has_ten_questions_in_every_language():
    cat = entries()
    for n in range(1, 11):
        assert f"page.faq.{n}.q" in cat and f"page.faq.{n}.a" in cat


@pytest.mark.parametrize("lang", ["en", "hi", "mr"])
def test_labels_cover_every_category_department_and_taluka(lang):
    import json
    import csv
    from core import geo

    labels = json.loads((ROOT / "data" / "seed" / "labels_i18n.json").read_text(encoding="utf-8"))
    cats = list(csv.DictReader((ROOT / "data" / "seed" / "grievance_category_master.csv").open(encoding="utf-8-sig")))
    deps = list(csv.DictReader((ROOT / "data" / "seed" / "department_directory.csv").open(encoding="utf-8-sig")))
    if lang == "en":
        return
    for c in cats:
        row = labels["categories"][c["category_id"]]
        assert DEVANAGARI.search(row["category"][lang]) and DEVANAGARI.search(row["subcategory"][lang]), c["category_id"]
    for d in deps:
        assert DEVANAGARI.search(labels["departments"][d["department_id"]][lang]), d["department_id"]
    for name in geo.TALUKA_POSITIONS:
        assert DEVANAGARI.search(labels["talukas"][name][lang]), name

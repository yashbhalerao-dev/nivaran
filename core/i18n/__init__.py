"""Translations for English, Hindi and Marathi, used by templates, JavaScript, e-mails and API messages.

One catalogue, many small files: every module in ``core/i18n/strings/`` defines ``S = {"key": ("English", "हिन्दी", "मराठी")}``.
Keys are dotted (``nav.report``). Text may contain ``{name}`` placeholders; all three languages must use the same ones
(tests/test_i18n.py checks this, and that no key is missing a language).

The reader's language is decided once per request (see ``request_lang``): the ``nv_lang`` cookie, then the signed-in
account's saved language, then English. Switching language is a plain form post to ``/lang/`` so it works without JavaScript.
"""
from __future__ import annotations

import importlib
import json
import pkgutil
from functools import lru_cache
from pathlib import Path

LANGS = ("en", "hi", "mr")
LANG_COOKIE = "nv_lang"
LANG_NAMES = {"en": "English", "hi": "हिन्दी", "mr": "मराठी"}
SEED = Path(__file__).resolve().parents[2] / "data" / "seed"


@lru_cache(maxsize=1)
def catalogue() -> dict[str, tuple[str, str, str]]:
    from . import strings

    out: dict[str, tuple[str, str, str]] = {}
    for mod in pkgutil.iter_modules(strings.__path__):
        data = importlib.import_module(f"{strings.__name__}.{mod.name}").S
        for key, value in data.items():
            if key in out:
                raise RuntimeError(f"Duplicate translation key {key!r} in strings/{mod.name}.py")
            out[key] = tuple(value)  # type: ignore[assignment]
    return out


def clear_cache() -> None:
    catalogue.cache_clear()
    version.cache_clear()
    _labels.cache_clear()


def normalise(lang: str | None) -> str:
    lang = (lang or "en").lower()[:2]
    return lang if lang in LANGS else "en"


def tr(key: str, lang: str = "en", **kw) -> str:
    """Text for ``key`` in ``lang``. An unknown key returns the key itself so a typo is visible, never silent."""
    entry = catalogue().get(key)
    if entry is None:
        return key
    text = entry[LANGS.index(normalise(lang))] or entry[0]
    return text.format(**kw) if kw else text


def for_js(lang: str) -> dict[str, str]:
    """Everything the browser scripts may need. Long static page text (``page.*``) stays on the server."""
    i = LANGS.index(normalise(lang))
    return {k: (v[i] or v[0]) for k, v in catalogue().items() if not k.startswith("page.")}


@lru_cache(maxsize=1)
def version() -> str:
    """Short hash of the whole catalogue; the browser fetches /i18n/<lang>.json?v=<this>, so a deploy with new text is picked up at once."""
    import hashlib

    return hashlib.sha1(json.dumps(sorted(catalogue().items()), ensure_ascii=False).encode()).hexdigest()[:10]


def request_lang(request) -> str:
    """An explicit ?lang=, else the cookie, then the signed-in citizen's saved language, then English. Cached on the request."""
    cached = getattr(request, "_nv_lang", None)
    if cached:
        return cached
    lang = request.GET.get("lang")
    if lang not in LANGS:
        lang = request.COOKIES.get(LANG_COOKIE)
    if lang not in LANGS:
        lang = None
        user = getattr(request, "user", None)
        if user is not None and getattr(user, "is_authenticated", False):
            profile = getattr(user, "profile", None)
            lang = profile.language if profile and profile.language in LANGS else None
    lang = lang or "en"
    try:
        request._nv_lang = lang
    except AttributeError:  # DRF request wrappers pass attribute writes through to the Django request
        pass
    return lang


# ---- names of things that come from the reference data (categories, departments, talukas) ----------------------------------------
@lru_cache(maxsize=1)
def _labels() -> dict:
    path = SEED / "labels_i18n.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"categories": {}, "departments": {}, "talukas": {}}


def category_parts(category, lang: str = "en") -> tuple[str, str]:
    """(category, subcategory) in the reader's language; English when a translation is missing."""
    lang = normalise(lang)
    if lang == "en" or category is None:
        return (category.category, category.subcategory) if category else ("", "")
    row = _labels()["categories"].get(category.category_id) or {}
    return (row.get("category", {}).get(lang) or category.category, row.get("subcategory", {}).get(lang) or category.subcategory)


def category_label(category, lang: str = "en") -> str:
    if category is None:
        return ""
    top, sub = category_parts(category, lang)
    return f"{top} / {sub}"


def department_name(department, lang: str = "en") -> str:
    if department is None:
        return ""
    lang = normalise(lang)
    if lang == "en":
        return department.name
    return (_labels()["departments"].get(department.department_id) or {}).get(lang) or department.name


def taluka_name(name: str, lang: str = "en") -> str:
    lang = normalise(lang)
    if lang == "en" or not name:
        return name or ""
    return (_labels()["talukas"].get(name) or {}).get(lang) or name

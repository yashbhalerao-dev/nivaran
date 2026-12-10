"""Place knowledge (talukas + localities) derived from the datasets, never hard-coded."""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from functools import lru_cache

from .lexicon import TALUKA_DEVANAGARI
from .text import normalize


@lru_cache(maxsize=1)
def _load():
    from core.models import HistoricalCase

    talukas: set[str] = set()
    loc_counter: dict[str, Counter] = defaultdict(Counter)
    for taluka, locality in HistoricalCase.objects.values_list("taluka", "locality").distinct():
        talukas.add(taluka)
        if locality:
            loc_counter[locality][taluka] += 1
    locality_to_taluka = {loc: c.most_common(1)[0][0] for loc, c in loc_counter.items()}
    names = sorted({*talukas, *locality_to_taluka}, key=len, reverse=True)
    pattern = re.compile(r"(?<![a-z0-9])(" + "|".join(re.escape(normalize(n)) for n in names) + r")(?![a-z0-9])") if names else None
    return sorted(talukas), locality_to_taluka, names, pattern


def clear_cache() -> None:
    _load.cache_clear()


def talukas() -> list[str]:
    return list(_load()[0])


def localities() -> dict[str, str]:
    return dict(_load()[1])


def strip_places(text: str) -> str:
    """Remove place names so semantic similarity focuses on *what* happened, not *where*."""
    norm = normalize(text)
    pattern = _load()[3]
    if pattern:
        norm = pattern.sub(" ", norm)
    for dev in TALUKA_DEVANAGARI:
        norm = norm.replace(dev, " ")
    return re.sub(r"\s+", " ", norm).strip()


def extract_location(text: str) -> tuple[str | None, str | None]:
    """Return (taluka, locality) found in free text, or (None, None)."""
    norm = normalize(text)
    tal_list, loc_map, names, pattern = _load()
    lookup = {normalize(n): n for n in names}
    taluka = locality = None
    if pattern:
        for m in pattern.finditer(norm):
            real = lookup.get(m.group(1))
            if real in loc_map and not locality:
                locality = real
                taluka = taluka or loc_map[real]
            elif real in tal_list and not taluka:
                taluka = real
    if not taluka:
        for dev, eng in TALUKA_DEVANAGARI.items():
            if dev in norm:
                taluka = eng
                break
    # "Bhokar Town" style localities count as both
    if locality and not taluka:
        taluka = loc_map.get(locality)
    return taluka, locality

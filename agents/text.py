"""Small text utilities shared by the agents: normalisation, tokenising, language detection."""
from __future__ import annotations

import re
import unicodedata

DEVANAGARI = re.compile(r"[ऀ-ॿ]")
TOKEN = re.compile(r"[a-z0-9ऀ-ॿ]+")
_ZERO_WIDTH = dict.fromkeys(map(ord, "​‌‍﻿"), None)
_DEV_DIGITS = {ord(c): str(i) for i, c in enumerate("०१२३४५६७८९")}

# Words that appear far more in Marathi than Hindi, and vice-versa (Devanagari + romanised).
_MARATHI = {
    "आहे", "आहेत", "नाही", "नाहीत", "झाले", "झाली", "झाला", "आमच्या", "माझ्या", "मला", "त्यामुळे", "गेले",
    "पासून", "येथे", "कृपया", "करावी", "करा", "तुंबले", "साचले", "मिळत", "होत", "आम्ही", "तुमच्या", "बंद",
    "aahe", "ahe", "aahet", "aamhi", "aamchya", "amchya", "majhya", "gelya", "zale", "zali", "nahiye",
}
_HINDI = {
    "है", "हैं", "नहीं", "मेरे", "हमारे", "लेकिन", "रहा", "रही", "रहे", "हुआ", "हुई", "कृपया", "करें", "कीजिए",
    "में", "का", "की", "के", "से", "को", "पर", "बहुत", "कई", "दिनों",
    "hai", "hain", "nahin", "mera", "hamare", "raha", "rahi", "kripya", "karen",
}


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "")
    text = text.translate(_ZERO_WIDTH).translate(_DEV_DIGITS).lower()
    return re.sub(r"\s+", " ", text).strip()


def tokenize(text: str) -> list[str]:
    return TOKEN.findall(normalize(text))


def detect_language(text: str) -> str:
    """Return 'en', 'hi' or 'mr'. Script first, then a marker-word vote for Devanagari/romanised text."""
    norm = normalize(text)
    tokens = set(TOKEN.findall(norm))
    mr = len(tokens & _MARATHI)
    hi = len(tokens & _HINDI)
    if DEVANAGARI.search(norm):
        return "mr" if mr > hi else "hi"
    # Romanised Hindi / Marathi ("Hinglish"): only trust strong markers.
    roman_mr = len(tokens & {"aahe", "ahe", "aahet", "aamhi", "aamchya", "amchya", "majhya", "gelya", "zale", "zali"})
    roman_hi = len(tokens & {"hai", "hain", "nahin", "mera", "hamare", "raha", "rahi", "kripya", "karen"})
    if roman_mr > roman_hi and roman_mr >= 1:
        return "mr"
    if roman_hi >= 1:
        return "hi"
    return "en"


def first_sentence(text: str, limit: int = 160) -> str:
    text = re.sub(r"\s+", " ", (text or "").strip())
    m = re.search(r"(.+?[.!?।])(\s|$)", text)
    out = m.group(1) if m else text
    return out if len(out) <= limit else out[: limit - 1].rstrip() + "…"

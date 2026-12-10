"""Text embeddings.

Two interchangeable embedders:

* ``LocalHashEmbedder`` – deterministic, offline, multilingual-friendly (Devanagari concept expansion + hashed
  word/bigram/char n-grams). It is what the test-suite and the offline demo use.
* ``GeminiEmbedder`` – dense semantic embeddings from the Gemini API (used automatically when a key is set and
  the history has been embedded with it: ``python manage.py embed_history``).
"""
from __future__ import annotations

import hashlib
import logging
import math

import numpy as np
from django.conf import settings

from .lexicon import STOPWORDS, expand_concepts
from .places import strip_places
from .text import tokenize

log = logging.getLogger(__name__)


class LocalHashEmbedder:
    name = "local-hash-1024"
    dim = 1024

    @staticmethod
    def _h(feature: str) -> tuple[int, float]:
        d = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
        n = int.from_bytes(d, "big")
        return n % LocalHashEmbedder.dim, 1.0 if (n >> 40) & 1 else -1.0

    def embed(self, text: str) -> list[float]:
        prepared = expand_concepts(strip_places(text))
        words = [w for w in tokenize(prepared) if w not in STOPWORDS and len(w) > 1]
        vec = np.zeros(self.dim, dtype=np.float32)
        feats: list[tuple[str, float]] = [(f"w:{w}", 1.0) for w in words]
        feats += [(f"b:{a}_{b}", 0.6) for a, b in zip(words, words[1:], strict=False)]
        for w in words:
            if len(w) >= 5:
                feats += [(f"c:{w[i:i + 4]}", 0.25) for i in range(len(w) - 3)]
        for feat, weight in feats:
            idx, sign = self._h(feat)
            vec[idx] += sign * weight
        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec /= norm
        return [round(float(x), 4) for x in vec]

    def embed_many(self, texts: list[str]) -> list[list[float]]:
        return [self.embed(t) for t in texts]


class GeminiEmbedder:
    def __init__(self) -> None:
        cfg = settings.NIVARAN
        self.model = cfg["GEMINI_EMBED_MODEL"]
        self.dim = cfg["GEMINI_EMBED_DIM"]
        self.name = f"gemini:{self.model}:{self.dim}"
        self.key = cfg["GEMINI_API_KEY"]
        self.timeout = cfg["LLM_TIMEOUT"]

    def _post(self, texts: list[str]) -> list[list[float]]:
        import requests

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:batchEmbedContents"
        body = {
            "requests": [
                {
                    "model": f"models/{self.model}",
                    "content": {"parts": [{"text": t}]},
                    "outputDimensionality": self.dim,
                }
                for t in texts
            ]
        }
        resp = requests.post(url, json=body, headers={"x-goog-api-key": self.key}, timeout=self.timeout)
        resp.raise_for_status()
        out = []
        for item in resp.json()["embeddings"]:
            v = np.asarray(item["values"], dtype=np.float32)
            n = float(np.linalg.norm(v)) or 1.0
            out.append([round(float(x), 5) for x in (v / n)])
        return out

    def embed(self, text: str) -> list[float]:
        return self._post([text])[0]

    def embed_many(self, texts: list[str]) -> list[list[float]]:
        out: list[list[float]] = []
        for i in range(0, len(texts), 50):
            out.extend(self._post(texts[i:i + 50]))
        return out


def remote_available() -> bool:
    cfg = settings.NIVARAN
    return bool(cfg["GEMINI_API_KEY"]) and cfg["LLM_PROVIDER"] in {"auto", "gemini"}


def get_embedder(prefer_remote: bool = True):
    if prefer_remote and remote_available():
        return GeminiEmbedder()
    return LocalHashEmbedder()


def cosine(a, b) -> float:
    a = np.asarray(a, dtype=np.float32)
    b = np.asarray(b, dtype=np.float32)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    return float(a @ b / denom) if denom else 0.0


def safe_exp(x: float) -> float:
    return math.exp(max(-30.0, min(30.0, x)))

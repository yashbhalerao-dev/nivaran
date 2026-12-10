"""Case memory (RAG): top-k semantic retrieval over the Mock Grievance History.

Retrieved cases are *supporting evidence only* – the policy gate never lets a retrieved case override the
Category Master. Vectors are held in a NumPy matrix (800 rows is tiny); on Neon the same vectors can be moved
to a pgvector column, see docs/DEPLOYMENT.md.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np

from core.models import HistoricalCase

from .embeddings import LocalHashEmbedder, get_embedder

log = logging.getLogger(__name__)


@dataclass
class _Index:
    model: str
    ids: list[str]
    matrix: np.ndarray
    key: tuple


_CACHE: dict[str, _Index] = {}


def _load_index(model: str) -> _Index | None:
    rows = list(HistoricalCase.objects.filter(embedding_model=model).exclude(embedding=None).values_list("grievance_id", "embedding"))
    if not rows:
        return None
    key = (model, len(rows))
    cached = _CACHE.get(model)
    if cached and cached.key == key:
        return cached
    ids = [r[0] for r in rows]
    matrix = np.asarray([r[1] for r in rows], dtype=np.float32)
    idx = _Index(model, ids, matrix, key)
    _CACHE[model] = idx
    return idx


def clear_cache() -> None:
    _CACHE.clear()


def active_embedder_and_index():
    """Use the remote embedder only if history was embedded with it; otherwise fall back to the local one."""
    emb = get_embedder()
    idx = _load_index(emb.name)
    if idx is None and not isinstance(emb, LocalHashEmbedder):
        emb = LocalHashEmbedder()
        idx = _load_index(emb.name)
    if idx is None:  # history never embedded yet -> do it now (fast for the local embedder)
        emb = LocalHashEmbedder()
        embed_history(emb)
        idx = _load_index(emb.name)
    return emb, idx


def embed_history(embedder=None, batch: int = 200) -> int:
    embedder = embedder or get_embedder()
    qs = list(HistoricalCase.objects.all())
    for i in range(0, len(qs), batch):
        chunk = qs[i:i + batch]
        vecs = embedder.embed_many([c.complaint_text for c in chunk])
        for case, vec in zip(chunk, vecs, strict=False):
            case.embedding = vec
            case.embedding_model = embedder.name
        HistoricalCase.objects.bulk_update(chunk, ["embedding", "embedding_model"], batch_size=100)
    clear_cache()
    return len(qs)


def _case_dict(case: HistoricalCase, similarity: float) -> dict:
    return {
        "case_id": case.grievance_id,
        "similarity": round(float(similarity), 4),
        "category_id": case.category_id,
        "category": case.category.label,
        "taluka": case.taluka,
        "status": case.status,
        "text": case.complaint_text,
        "resolution_text": case.resolution_text,
        "resolution_actor": case.resolution_actor,
        "days_to_resolve": case.days_to_resolve,
        "sla_days": case.sla_days,
        "sensitive": case.sensitive,
    }


def search(query_text: str, k: int = 5, exclude_ids: set[str] | None = None) -> list[dict]:
    emb, idx = active_embedder_and_index()
    q = np.asarray(emb.embed(query_text), dtype=np.float32)
    sims = idx.matrix @ q
    order = np.argsort(-sims)
    picked: list[tuple[str, float]] = []
    for i in order:
        cid = idx.ids[int(i)]
        if exclude_ids and cid in exclude_ids:
            continue
        picked.append((cid, float(sims[int(i)])))
        if len(picked) >= k:
            break
    cases = {c.grievance_id: c for c in HistoricalCase.objects.select_related("category").filter(grievance_id__in=[p[0] for p in picked])}
    return [_case_dict(cases[cid], s) for cid, s in picked if cid in cases]


def category_votes(cases: list[dict]) -> dict[str, float]:
    """Similarity-weighted vote share per category among retrieved cases (sums to 1)."""
    votes: dict[str, float] = {}
    for c in cases:
        w = max(c["similarity"], 0.0) ** 2
        votes[c["category_id"]] = votes.get(c["category_id"], 0.0) + w
    total = sum(votes.values())
    return {k: v / total for k, v in votes.items()} if total else {}

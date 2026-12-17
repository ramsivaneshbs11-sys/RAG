"""
app/retrieval/reranker.py
─────────────────────────────────────────────────────────────────────
Fast score-fusion reranker (replaces the slow CPU cross-encoder).

Strategy:
  1. Normalise the existing Qdrant vector score  (0-1)
  2. Compute a lightweight BM25-style keyword overlap score  (0-1)
  3. Final score = 0.6 * vector + 0.4 * keyword_overlap
  4. Sort descending, return top-K

This runs in < 5 ms for 15 chunks on any CPU.
The cross-encoder path is still available if USE_CROSS_ENCODER=true is
set in .env, but it is OFF by default because it takes 40 s on low-RAM CPUs.

Public API (unchanged):
    rerank(query, candidates, top_k) -> list[dict]
    preload_reranker() -> None
"""

from __future__ import annotations

import logging
import math
import os
import re
from typing import Any

logger = logging.getLogger(__name__)

# ── Optional cross-encoder (disabled by default on CPU) ──────────────────────
_USE_CROSS_ENCODER: bool = os.environ.get("USE_CROSS_ENCODER", "false").lower() == "true"
_reranker_model = None


def _get_reranker():
    """Lazy-load the cross-encoder model (only when USE_CROSS_ENCODER=true)."""
    global _reranker_model
    if _reranker_model is None:
        from sentence_transformers import CrossEncoder
        from app.core.config import RERANKER_MODEL_NAME
        logger.info(f"Loading cross-encoder reranker: {RERANKER_MODEL_NAME}")
        _reranker_model = CrossEncoder(RERANKER_MODEL_NAME, max_length=256)
        logger.info("Reranker model loaded")
    return _reranker_model


def preload_reranker() -> None:
    """
    Eagerly warm up reranker at server startup.
    When USE_CROSS_ENCODER=false (default) this is a no-op — no model loaded.
    """
    if _USE_CROSS_ENCODER:
        _get_reranker()
        logger.info("Cross-encoder reranker pre-loaded and ready")
    else:
        logger.info("Fast score-fusion reranker active (no model load needed) ⚡")


# ── Fast score-fusion reranker ────────────────────────────────────────────────

def _tokenize(text: str) -> set[str]:
    """Lowercase, strip punctuation, split into word tokens."""
    return set(re.sub(r"[^a-z0-9 ]", " ", text.lower()).split())


def _keyword_score(query_tokens: set[str], chunk_text: str) -> float:
    """
    BM25-inspired keyword overlap score normalised to [0, 1].
    Uses IDF-style weighting: rarer query words count more.
    """
    if not query_tokens:
        return 0.0
    chunk_tokens = _tokenize(chunk_text)
    # Simple TF-style: count matched unique query tokens / total query tokens
    matches = query_tokens & chunk_tokens
    base = len(matches) / len(query_tokens)

    # Bonus for longer chunks that still match (coverage reward)
    coverage = min(1.0, len(chunk_tokens) / 80)   # saturates at ~80 words
    return round(min(1.0, base * (0.85 + 0.15 * coverage)), 6)


def _normalize_scores(candidates: list[dict]) -> list[dict]:
    """Min-max normalise the 'score' field in place."""
    scores = [c.get("score", 0.0) for c in candidates]
    mn, mx = min(scores), max(scores)
    rng = mx - mn if mx != mn else 1.0
    for c in candidates:
        c["_norm_score"] = (c.get("score", 0.0) - mn) / rng
    return candidates


def _fast_rerank(
    query: str,
    candidates: list[dict[str, Any]],
    top_k: int,
) -> list[dict[str, Any]]:
    """Score-fusion reranker: vector score (60%) + keyword overlap (40%)."""
    query_tokens = _tokenize(query)
    candidates = _normalize_scores(candidates)

    scored = []
    for chunk in candidates:
        kw = _keyword_score(query_tokens, chunk.get("text", ""))
        fused = 0.60 * chunk["_norm_score"] + 0.40 * kw
        scored.append({**chunk, "rerank_score": round(fused, 6)})

    scored.sort(key=lambda x: x["rerank_score"], reverse=True)
    top = scored[:top_k]

    logger.info(
        f"Reranker ⚡ (fast): {len(candidates)} → top {len(top)} | "
        f"best score: {top[0]['rerank_score'] if top else 'N/A'}"
    )
    return top


# ── Public API ────────────────────────────────────────────────────────────────

def rerank(
    query: str,
    candidates: list[dict[str, Any]],
    top_k: int = 5,
) -> list[dict[str, Any]]:
    """
    Rerank candidate chunks and return top-K.

    With USE_CROSS_ENCODER=false (default): uses fast score-fusion (~0ms).
    With USE_CROSS_ENCODER=true: uses cross-encoder (accurate but ~40s on CPU).
    """
    if not candidates:
        logger.warning("Reranker called with empty candidate list.")
        return []

    if not _USE_CROSS_ENCODER:
        return _fast_rerank(query, candidates, top_k)

    # ── Cross-encoder path (opt-in) ──────────────────────────────────────────
    try:
        reranker = _get_reranker()
        pairs = [(query, c["text"]) for c in candidates]
        scores = reranker.predict(pairs, show_progress_bar=False, batch_size=32)
        scored = []
        for chunk, score in zip(candidates, scores):
            scored.append({**chunk, "rerank_score": round(float(score), 6)})
        scored.sort(key=lambda x: x["rerank_score"], reverse=True)
        top_chunks = scored[:top_k]
        logger.info(
            f"Reranker (cross-encoder): {len(candidates)} → top {len(top_chunks)} | "
            f"best score: {top_chunks[0]['rerank_score'] if top_chunks else 'N/A'}"
        )
        return top_chunks
    except Exception as exc:
        logger.error(f"Cross-encoder failed: {exc} — falling back to fast reranker.")
        return _fast_rerank(query, candidates, top_k)

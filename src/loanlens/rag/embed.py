"""Dense text embeddings for hybrid retrieval (BAAI/bge-small-en-v1.5 via fastembed, CPU).

Loaded lazily: keyword-only retrieval (the default) never imports or downloads the model.
Embeddings are cached by text, so rebuilding the index after a new application only embeds
the new chunks.
"""

from __future__ import annotations

import os

import numpy as np

MODEL_NAME = os.getenv("LOANLENS_EMBED_MODEL", "BAAI/bge-small-en-v1.5")
_model = None
_cache: dict[str, np.ndarray] = {}


def _get_model():
    global _model
    if _model is None:
        from fastembed import TextEmbedding

        _model = TextEmbedding(MODEL_NAME)
    return _model


def _unit(v: np.ndarray) -> np.ndarray:
    return v / max(float(np.linalg.norm(v)), 1e-12)


def embed_passages(texts: list[str]) -> np.ndarray:
    """One unit vector per text (rows), embedding only texts not seen before."""
    todo = [t for t in dict.fromkeys(texts) if t not in _cache]
    if todo:
        for text, vec in zip(todo, _get_model().passage_embed(todo)):
            _cache[text] = _unit(np.asarray(vec, dtype=np.float32))
    return np.vstack([_cache[t] for t in texts]) if texts else np.zeros((0, 1), np.float32)


def embed_query(text: str) -> np.ndarray:
    # bge models expect a search instruction on queries; fastembed's query_embed adds it
    return _unit(np.asarray(next(iter(_get_model().query_embed(text))), dtype=np.float32))

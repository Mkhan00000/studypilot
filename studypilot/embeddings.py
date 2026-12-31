"""Turn text into vectors with a small model that runs on your own computer.

Model: BAAI/bge-small-en-v1.5 (384 numbers per text, about 65 MB). It runs through
ONNX Runtime, so there is no PyTorch download and no API key.
"""

from __future__ import annotations

import os
import warnings
from typing import Protocol

import numpy as np
from loguru import logger  # the log that fastembed writes to

from . import config
from .errors import EmbeddingError


class Embedder(Protocol):
    """Anything with these two methods can be used (the tests use a tiny fake)."""

    def embed_documents(self, texts: list[str]) -> np.ndarray: ...

    def embed_query(self, text: str) -> np.ndarray: ...


class LocalEmbedder:
    def __init__(self, model_name: str = config.EMBEDDING_MODEL):
        os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
        cache_dir = config.model_cache_dir()
        try:
            cache_dir.mkdir(parents=True, exist_ok=True)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                from fastembed import TextEmbedding  # imported late: it is slow to load

                self._model = _load_model(TextEmbedding, model_name, str(cache_dir))
        except Exception as error:
            raise EmbeddingError(
                "The local embedding model could not be loaded. The first run downloads it "
                "(about 65 MB), so check your internet connection and try again."
            ) from error

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.empty((0, 0), dtype=np.float32)
        return normalise(np.vstack(list(self._model.passage_embed(texts))))

    def embed_query(self, text: str) -> np.ndarray:
        # BGE models expect a short instruction in front of search queries.
        prompt = f"Represent this sentence for searching relevant passages: {text}"
        return normalise(np.vstack(list(self._model.embed([prompt]))))[0]


def _load_model(model_class, model_name: str, cache_dir: str):
    """Use the copy on disk when there is one, so later runs work offline."""
    logger.disable("fastembed")  # "not on disk yet" is normal on the first run, not an error
    try:
        return model_class(model_name, cache_dir=cache_dir, local_files_only=True)
    except Exception:
        logger.enable("fastembed")  # a failed download is a real error, so show it
        return model_class(model_name, cache_dir=cache_dir)
    finally:
        logger.enable("fastembed")


def normalise(vectors: np.ndarray) -> np.ndarray:
    """Scale every vector to length 1, so a dot product equals cosine similarity."""
    lengths = np.linalg.norm(vectors, axis=1, keepdims=True)
    return (vectors / np.maximum(lengths, 1e-12)).astype(np.float32)

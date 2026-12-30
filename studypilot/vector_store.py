"""A small vector database: one matrix of vectors plus the chunks they came from.

Searching is a single matrix multiplication. For a few thousand chunks that takes
well under a millisecond, so a separate database server would add nothing here.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .chunking import Chunk

VECTORS_FILE = "vectors.npy"
CHUNKS_FILE = "chunks.json"


@dataclass(frozen=True)
class Hit:
    chunk: Chunk
    score: float  # cosine similarity: 1.0 means the same direction


class VectorStore:
    def __init__(self, chunks: list[Chunk], vectors: np.ndarray):
        if len(chunks) != len(vectors):
            raise ValueError("There must be exactly one vector per chunk")
        self.chunks = chunks
        self.vectors = vectors

    def search(self, query_vector: np.ndarray, top_k: int) -> list[Hit]:
        """The `top_k` most similar chunks, best first."""
        if not self.chunks or top_k <= 0:
            return []
        scores = self.vectors @ query_vector
        best = np.argsort(-scores, kind="stable")[:top_k]
        return [Hit(self.chunks[i], float(scores[i])) for i in best]

    def save(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        np.save(folder / VECTORS_FILE, self.vectors)
        text = json.dumps([chunk.to_dict() for chunk in self.chunks], ensure_ascii=False)
        (folder / CHUNKS_FILE).write_text(text, encoding="utf-8")

    @classmethod
    def load(cls, folder: Path) -> VectorStore:
        records = json.loads((folder / CHUNKS_FILE).read_text(encoding="utf-8"))
        return cls([Chunk(**record) for record in records], np.load(folder / VECTORS_FILE))

    @classmethod
    def merge(cls, stores: list[VectorStore]) -> VectorStore:
        """Search several documents as if they were one."""
        filled = [store for store in stores if store.chunks]
        if not filled:
            return cls([], np.empty((0, 0), dtype=np.float32))
        chunks = [chunk for store in filled for chunk in store.chunks]
        return cls(chunks, np.vstack([store.vectors for store in filled]))

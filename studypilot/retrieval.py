"""Find the chunks that matter: for a question, or as fair coverage of a document."""

from __future__ import annotations

import numpy as np

from . import config
from .chunking import Chunk
from .embeddings import Embedder
from .keyword_search import KeywordIndex
from .vector_store import Hit, VectorStore


class Retriever:
    """Hybrid search: meaning (vectors) and exact words (BM25), merged into one ranking."""

    def __init__(self, store: VectorStore, embedder: Embedder):
        self.store = store
        self.embedder = embedder
        self.keywords = KeywordIndex([chunk.text_for_embedding() for chunk in store.chunks])

    def search(
        self,
        query: str,
        top_k: int = config.TOP_K,
        min_similarity: float = config.MIN_SIMILARITY,
        keyword_weight: float = config.KEYWORD_WEIGHT,
    ) -> list[Hit]:
        """The best chunks for a query, best first.

        Returns nothing when even the closest chunk is unrelated in meaning. That empty
        list is a real answer: the material does not cover this.
        """
        chunks = self.store.chunks
        if not query.strip() or not chunks or top_k <= 0:
            return []
        similarity = self.store.vectors @ self.embedder.embed_query(query)
        if float(similarity.max()) < min_similarity:
            return []

        fused = reciprocal_rank_fusion(
            [(similarity, 1.0), (np.array(self.keywords.scores(query)), keyword_weight)]
        )
        best = np.argsort(-fused, kind="stable")[:top_k]
        return [Hit(chunks[i], float(similarity[i])) for i in best]


def reciprocal_rank_fusion(rankings: list[tuple[np.ndarray, float]], k: int = 60) -> np.ndarray:
    """Merge rankings by position, because their raw scores use different scales.

    Each list gives an item weight / (k + its rank). Items that score zero or less in a
    list get nothing from that list.
    """
    fused = np.zeros(len(rankings[0][0]))
    for scores, weight in rankings:
        for rank, index in enumerate(np.argsort(-scores, kind="stable"), start=1):
            if scores[index] > 0:
                fused[index] += weight / (k + rank)
    return fused


def spread_sample(
    chunks: list[Chunk], max_words: int, offset: int = 0, max_chunks: int | None = None
) -> list[Chunk]:
    """Pick chunks evenly across a document, within a word budget.

    Used to write exams and flashcards about the whole lecture instead of only its
    first pages. A different `offset` picks different chunks for the next batch.
    """
    if not chunks or max_words <= 0:
        return []
    average_words = sum(len(chunk.text.split()) for chunk in chunks) / len(chunks)
    count = max(1, min(len(chunks), int(max_words / max(average_words, 1))))
    count = min(count, max_chunks or count)
    step = len(chunks) / count
    picked = {(int(i * step) + offset) % len(chunks) for i in range(count)}

    sample: list[Chunk] = []
    used = 0
    for index in sorted(picked):
        words = len(chunks[index].text.split())
        if sample and used + words > max_words:
            continue
        sample.append(chunks[index])
        used += words
    return sample

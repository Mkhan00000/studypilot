"""Measure how good retrieval is, using questions with known answer pages.

Run from the project root:  python scripts/evaluate_retrieval.py

It compares vector search alone with hybrid search at several keyword weights, then
shows how the similarity cut-off treats on-topic and off-topic questions.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from studypilot import config  # noqa: E402
from studypilot.chunking import chunk_pages  # noqa: E402
from studypilot.embeddings import LocalEmbedder  # noqa: E402
from studypilot.extraction import extract  # noqa: E402
from studypilot.retrieval import Retriever  # noqa: E402
from studypilot.vector_store import VectorStore  # noqa: E402

FILES = {"ml": "Machine Learning Foundations.pdf", "nn": "Neural Networks Basics.pptx"}
QUESTIONS = json.loads((ROOT / "tests" / "retrieval_questions.json").read_text("utf-8"))


def build_retriever() -> Retriever:
    """Both sample files are searched together, which is harder than one at a time."""
    embedder = LocalEmbedder()
    chunks = []
    for doc_id, name in FILES.items():
        document = extract(name, (config.SAMPLE_DIR / name).read_bytes())
        chunks += chunk_pages(document.pages, doc_id)
    vectors = embedder.embed_documents([chunk.text_for_embedding() for chunk in chunks])
    return Retriever(VectorStore(chunks, vectors), embedder)


def rank_of_answer(retriever: Retriever, item: dict, keyword_weight: float) -> int | None:
    """Position of the first chunk from a correct page (1 is best)."""
    hits = retriever.search(item["q"], top_k=10, min_similarity=0, keyword_weight=keyword_weight)
    for position, hit in enumerate(hits, start=1):
        if f"{hit.chunk.doc_id}:{hit.chunk.page}" in item["pages"]:
            return position
    return None


def measure(retriever: Retriever, group: str, keyword_weight: float) -> dict:
    ranks = [rank_of_answer(retriever, item, keyword_weight) for item in QUESTIONS[group]]
    total = len(ranks)
    return {
        "hit@1": sum(rank == 1 for rank in ranks) / total,
        "hit@3": sum(rank is not None and rank <= 3 for rank in ranks) / total,
        "hit@5": sum(rank is not None and rank <= 5 for rank in ranks) / total,
        "mrr": sum(1 / rank for rank in ranks if rank) / total,
    }


def best_similarities(retriever: Retriever, questions: list[str]) -> list[float]:
    embed = retriever.embedder.embed_query
    return [float((retriever.store.vectors @ embed(question)).max()) for question in questions]


if __name__ == "__main__":
    retriever = build_retriever()
    print(f"{'':16}{'keyword weight':>15}  hit@1  hit@3  hit@5    mrr")
    for group in ("full questions", "short queries"):
        for weight in sorted({0.0, 0.25, 0.5, 0.75, 1.0, config.KEYWORD_WEIGHT}):
            result = measure(retriever, group, weight)
            note = "  <- vectors only" if weight == 0 else ""
            note = "  <- used by the app" if weight == config.KEYWORD_WEIGHT else note
            print(f"{group:16}{weight:>15}" + "".join(f"{v:7.2f}" for v in result.values()) + note)

    print("\nMissed the top 3 with the app's setting:")
    for group in ("full questions", "short queries"):
        for item in QUESTIONS[group]:
            rank = rank_of_answer(retriever, item, config.KEYWORD_WEIGHT)
            if rank is None or rank > 3:
                print(f"  {item['q']}  (rank {rank}, expected {item['pages']})")

    print(f"\nCut-off MIN_SIMILARITY = {config.MIN_SIMILARITY}")
    for group in ("full questions", "short queries", "off-topic"):
        questions = [q if isinstance(q, str) else q["q"] for q in QUESTIONS[group]]
        scores = best_similarities(retriever, questions)
        passed = sum(score >= config.MIN_SIMILARITY for score in scores)
        print(f"  {group:15} passed {passed:2}/{len(scores)}   "
              f"best scores from {min(scores):.2f} to {max(scores):.2f}")

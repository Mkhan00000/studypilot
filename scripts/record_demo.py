"""Prepare what the demo needs, so that it opens at once and works without an API key.

Run from the project root:  python scripts/record_demo.py

1. Search vectors of both sample lectures. No key needed.
2. Answers and explanations for the first sample, written by the real app with the AI model
   you connected. Items already in the file are kept: delete one to record it again.

Read every recorded text and compare it with its page before you commit it.
"""

import json
import sys
import time
from dataclasses import asdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from studypilot import config, demo  # noqa: E402
from studypilot.chunking import chunk_pages  # noqa: E402
from studypilot.embeddings import LocalEmbedder  # noqa: E402
from studypilot.errors import DailyLimitError, RateLimitedError  # noqa: E402
from studypilot.explain import explain  # noqa: E402
from studypilot.extraction import extract  # noqa: E402
from studypilot.llm import OpenAICompatibleLLM  # noqa: E402
from studypilot.qa import answer_question  # noqa: E402
from studypilot.retrieval import Retriever  # noqa: E402
from studypilot.topics import find_topics  # noqa: E402
from studypilot.vector_store import VectorStore  # noqa: E402

QUESTIONS = [
    "My model is great in training but bad on new data. Why?",
    "What happens if the learning rate is too large?",
    "When is accuracy misleading?",
    "How does a support vector machine work?",  # not in the lecture: shows an honest refusal
]
PAUSE = 25  # seconds between requests, because free plans limit the text sent per minute


def save_vectors(embedder: LocalEmbedder) -> Retriever:
    """Returns a retriever for the first sample, ready to record with."""
    keys, vectors, first = [], [], None
    for name in demo.SAMPLES:
        chunks = chunk_pages(extract(name, (config.SAMPLE_DIR / name).read_bytes()).pages, "")
        texts = [chunk.text_for_embedding() for chunk in chunks]
        found = embedder.embed_documents(texts)
        keys += [demo.text_key(text) for text in texts]
        vectors.append(found)
        first = first or Retriever(VectorStore(chunks, found), embedder)
    np.savez_compressed(demo.VECTORS_FILE, keys=np.array(keys), vectors=np.vstack(vectors))
    print(f"Saved {len(keys)} vectors")
    return first


def patiently(ask):
    """Wait and try again when the free limit per minute is reached."""
    for _attempt in range(4):
        try:
            result = ask()
            time.sleep(PAUSE)
            return result
        except DailyLimitError:
            raise
        except RateLimitedError:
            time.sleep(60)
    return ask()


def record(retriever: Retriever) -> None:
    path = demo.ANSWERS_FILE
    saved = json.loads(path.read_text("utf-8")) if path.exists() else {"answers": [], "explanations": {}}
    settings = config.get_llm_settings()
    if not settings.is_ready:
        print("No API key, so no answers were recorded.")
        return
    llm = OpenAICompatibleLLM(settings)
    saved["recorded_with"] = settings.model

    def keep() -> None:
        path.write_text(json.dumps(saved, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    done = {answer["question"] for answer in saved["answers"]}
    for question in QUESTIONS:
        if question not in done:
            answer = patiently(lambda q=question: answer_question(llm, retriever, q))
            saved["answers"].append(asdict(answer))
            saved["answers"].sort(key=lambda a: QUESTIONS.index(a["question"]))
            keep()
            print("Recorded:", question, flush=True)

    name = next(iter(demo.SAMPLES))
    pages = extract(name, (config.SAMPLE_DIR / name).read_bytes()).pages
    for topic in find_topics(pages, None):
        if topic.name not in saved["explanations"]:
            result = patiently(lambda t=topic.name: explain(llm, t, retriever))
            saved["explanations"][topic.name] = asdict(result)
            keep()
            print("Recorded:", topic.name, flush=True)


if __name__ == "__main__":
    config.load_environment()
    record(save_vectors(LocalEmbedder()))

"""Explain any topic or pasted paragraph to someone with zero background knowledge."""

from __future__ import annotations

import re
from dataclasses import dataclass

from . import prompts
from .generation import required_text
from .llm import LLM, chat_json
from .qa import Citation, passages
from .retrieval import Retriever

MAX_INPUT_CHARS = 4000
CHECK_QUESTIONS = 3
RELATED_SIMILARITY = 0.6  # stricter than Q&A: only point to pages clearly on this subject
_STEP_NUMBER = re.compile(r"^\s*(?:step\s*\d+\s*[:.)-]?|\d+[.)])\s+", re.IGNORECASE)  # the page adds them


@dataclass(frozen=True)
class Explanation:
    title: str
    explanation: str
    analogy: str
    example_steps: list[str]
    check_questions: list[tuple[str, str]]  # (question, answer)
    related: list[Citation]  # pages of the student's material about the same idea


def explain(llm: LLM, topic_or_text: str, retriever: Retriever | None = None) -> Explanation:
    text = topic_or_text.strip()[:MAX_INPUT_CHARS]
    if not text:
        raise ValueError("nothing to explain")

    hits = retriever.search(text[:600], top_k=3) if retriever else []
    chunks = [hit.chunk for hit in hits if hit.score >= RELATED_SIMILARITY]

    def parse(data: dict) -> Explanation:
        checks = [
            (required_text(item, "question"), required_text(item, "answer"))
            for item in data["check_questions"]
        ]
        if len(checks) < CHECK_QUESTIONS:
            raise ValueError(f'"check_questions" needs exactly {CHECK_QUESTIONS} items')
        steps = data["example_steps"]
        steps = [steps] if isinstance(steps, str) else steps
        steps = [_STEP_NUMBER.sub("", required_text({"step": step}, "step")) for step in steps]
        if not steps:
            raise ValueError('"example_steps" is empty')
        return Explanation(
            title=required_text(data, "title"),
            explanation=required_text(data, "explanation"),
            analogy=required_text(data, "analogy"),
            example_steps=steps,
            check_questions=checks[:CHECK_QUESTIONS],
            related=passages(chunks),
        )

    return chat_json(
        llm, prompts.EXPLAIN_SYSTEM, prompts.explain_request(text, chunks), parse, max_tokens=3000
    )

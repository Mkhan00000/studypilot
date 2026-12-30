"""Sample lectures plus a hand-written exam and flashcards for them.

This lets someone try the exam, flashcards and dashboard straight away, even with no
API key. The demo questions were written by hand, not generated.
"""

from __future__ import annotations

import json

from . import config
from .exam import Question
from .library import DocumentInfo, Library
from .library import Progress as OnProgress
from .storage import Database

SAMPLES = {
    "Machine Learning Foundations.pdf": "8-page PDF: gradient descent, overfitting, evaluation",
    "Neural Networks Basics.pptx": "10-slide deck: neurons, backpropagation, dropout",
}


def add_sample(
    library: Library,
    database: Database,
    name: str,
    on_progress: OnProgress = lambda fraction, message: None,
) -> DocumentInfo:
    """Process a sample through the real pipeline, then add its ready-made flashcards."""
    data = (config.SAMPLE_DIR / name).read_bytes()
    document = library.add(name, data, on_progress=on_progress)
    cards = [
        {**card, "doc_id": document.id, "topic": document.topic_of(card["page"])}
        for card in _bank().get(document.name, {}).get("cards", [])
    ]
    database.add_cards(cards)
    return document


def demo_questions(documents: list[DocumentInfo]) -> list[Question]:
    """Ready-made exam questions for any sample files among these documents."""
    return [
        Question(doc_id=document.id, topic=document.topic_of(raw["page"]), **raw)
        for document in documents
        for raw in _bank().get(document.name, {}).get("questions", [])
    ]


def _bank() -> dict:
    return json.loads((config.SAMPLE_DIR / "demo_bank.json").read_text(encoding="utf-8"))

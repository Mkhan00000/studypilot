"""Sample lectures plus a hand-written exam, flashcards and revision sheet for them.

This lets someone try the exam, flashcards and dashboard straight away, even with no
API key. The demo questions were written by hand, not generated.
"""

from __future__ import annotations

import json
from functools import cache

from . import config
from .exam import Question
from .library import DocumentInfo, Library, document_id
from .library import Progress as OnProgress
from .revise import RevisionSheet
from .storage import Database

SAMPLES = {
    "Machine Learning Foundations.pdf": "8-page PDF: gradient descent, overfitting, evaluation",
    "Neural Networks Basics.pptx": "10-slide deck: neurons, backpropagation, dropout",
}


@cache
def sample_id(name: str) -> str:
    """Samples are recognised by content, because a student's own file may share the name."""
    return document_id((config.SAMPLE_DIR / name).read_bytes())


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
        for card in _ready_made(document)["cards"]
    ]
    database.add_cards(cards)
    return document


def demo_questions(documents: list[DocumentInfo]) -> list[Question]:
    """Ready-made exam questions for any sample files among these documents."""
    return [
        Question(doc_id=document.id, topic=document.topic_of(raw["page"]), **raw)
        for document in documents
        for raw in _ready_made(document)["questions"]
    ]


def ready_sheet(document: DocumentInfo) -> RevisionSheet | None:
    """The hand-written revision sheet of a sample."""
    saved = _ready_made(document).get("revision")
    return RevisionSheet.from_dict(saved) if saved else None


def _ready_made(document: DocumentInfo) -> dict:
    for name in SAMPLES:
        if document.id == sample_id(name):
            bank = (config.SAMPLE_DIR / "demo_bank.json").read_text(encoding="utf-8")
            return json.loads(bank)[name]
    return {"questions": [], "cards": []}

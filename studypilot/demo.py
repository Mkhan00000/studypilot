"""Sample lectures, and everything the demo needs to work with no upload and no API key.

- The exam questions, flashcards and revision pages were written by hand.
- The answers and explanations were recorded from the real app with a live AI model.
- The example progress is made up, but it is marked by the same code as a real exam.

`scripts/record_demo.py` makes the recorded parts.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import time
from dataclasses import replace
from functools import cache
from pathlib import Path

import numpy as np

from . import config
from .embeddings import Embedder
from .exam import Question
from .explain import Explanation
from .flashcards import DAY, after_review
from .library import DocumentInfo, Library, document_id
from .library import Progress as OnProgress
from .qa import Answer, Citation
from .revise import RevisionSheet
from .scoring import grade_exam, topic_rows
from .storage import Database

SAMPLES = {
    "Machine Learning Foundations.pdf": "8-page PDF: gradient descent, overfitting, evaluation",
    "Neural Networks Basics.pptx": "10-slide deck: neurons, backpropagation, dropout",
}
DEMO_SAMPLE = "Machine Learning Foundations.pdf"
ANSWERS_FILE = config.SAMPLE_DIR / "demo_answers.json"
VECTORS_FILE = config.SAMPLE_DIR / "demo_vectors.npz"

# Example exams: (days ago, answers to the ready-made questions). A number is the chosen
# option, counted from 0. The scores rise, and the last exam still leaves weak areas.
_EXAMPLE_EXAMS = [
    (8, [1, 1, 2, 0, 2, "The training error is low.", "It uses many decision trees."]),
    (4, [0, 1, 1, 0, 0, "The training error is low but the validation error is much higher.",
         "It combines many decision trees."]),
    (1, [0, 1, 2, 0, 0, "The training error is low but the validation error is much higher. The model "
         "learned the noise in the training data.", "It combines many decision trees."]),
]
# Example flashcard reviews: True means "I know it". Cards not listed are still new.
_EXAMPLE_REVIEWS = [[True] * 3, [True] * 3, [True] * 3, [True, True], [True], [False]]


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


# --- Recorded from the real app ------------------------------------------------------
def ready_answers(documents: list[DocumentInfo]) -> list[Answer]:
    """Recorded answers, when the lecture they belong to is among these documents."""
    if not _has_demo_sample(documents):
        return []
    answers = [Answer.from_dict(saved) for saved in _recorded()["answers"]]
    return [
        replace(answer, citations=_ours(answer.citations), closest=_ours(answer.closest))
        for answer in answers
    ]


def ready_explanations(documents: list[DocumentInfo]) -> dict[str, Explanation]:
    """Recorded explanations by topic name."""
    if not _has_demo_sample(documents):
        return {}
    return {
        topic: Explanation(**{
            **saved,
            "check_questions": [tuple(pair) for pair in saved["check_questions"]],
            "related": _ours([Citation(**citation) for citation in saved["related"]]),
        })
        for topic, saved in _recorded()["explanations"].items()
    }


def _has_demo_sample(documents: list[DocumentInfo]) -> bool:
    return any(document.id == sample_id(DEMO_SAMPLE) for document in documents)


def _ours(citations: list[Citation]) -> list[Citation]:
    return [replace(citation, doc_id=sample_id(DEMO_SAMPLE)) for citation in citations]


@cache
def _recorded() -> dict:
    return json.loads(ANSWERS_FILE.read_text(encoding="utf-8"))


# --- Saved search vectors --------------------------------------------------------------
def text_key(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def saved_vectors(texts: list[str]) -> np.ndarray | None:
    """Vectors of the sample lectures, so opening one needs no model download.

    None when any text is not from a sample. The real model is used then.
    """
    known = _vectors()
    keys = [text_key(text) for text in texts]
    return np.vstack([known[key] for key in keys]) if keys and all(k in known for k in keys) else None


@cache
def _vectors() -> dict[str, np.ndarray]:
    if not VECTORS_FILE.exists():
        return {}
    with np.load(VECTORS_FILE, allow_pickle=False) as saved:
        return dict(zip(saved["keys"].tolist(), saved["vectors"], strict=True))


# --- The demo --------------------------------------------------------------------------
def open_demo(folder: Path, embedder: Embedder, now: float | None = None) -> None:
    """Fill this folder with the demo lecture and example progress, unless that is done.

    The marker file is written last. Without it, or after the sample changed, start again.
    """
    marker = folder / "ready"
    if marker.exists() and marker.read_text(encoding="utf-8") == sample_id(DEMO_SAMPLE):
        return
    shutil.rmtree(folder, ignore_errors=True)
    library, database = Library(folder / "docs", embedder), Database(folder / "studypilot.db")
    add_example_progress(database, add_sample(library, database, DEMO_SAMPLE), now)
    marker.write_text(sample_id(DEMO_SAMPLE), encoding="utf-8")


def restart_demo(folder: Path) -> None:
    (folder / "ready").unlink(missing_ok=True)


def add_example_progress(
    database: Database, document: DocumentInfo, now: float | None = None
) -> None:
    now = time.time() if now is None else now
    questions = demo_questions([document])
    for days, answers in _EXAMPLE_EXAMS:
        results = grade_exam(questions, answers)
        exam_id = database.save_exam([document.id], "medium", [q.to_dict() for q in questions])
        database.submit_exam(exam_id, answers, [result.to_dict() for result in results],
                             topic_rows(questions, results), at=now - days * DAY)

    for card, reviews in zip(database.cards([document.id]), _EXAMPLE_REVIEWS, strict=False):
        box = card["box"]
        for knew in reviews:
            box, due_at = after_review(box, knew, now - DAY)
            database.update_card(card["id"], box, due_at, knew)

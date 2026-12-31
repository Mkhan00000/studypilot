"""Make flashcards, decide which one comes next, and export them for Anki.

Spaced repetition uses five "Leitner" boxes. A card you know moves up a box and waits
longer. A card you do not know drops back to box 1 and returns after about a minute.
"""

from __future__ import annotations

import csv
import io
import random
import re
from collections.abc import Callable

from . import prompts
from .chunking import Chunk
from .generation import TopicOf, checked_text, generate_in_batches, required_text
from .llm import LLM

MINUTE = 60
DAY = 24 * 60 * MINUTE
BOX_WAIT = {1: 1 * MINUTE, 2: 1 * DAY, 3: 3 * DAY, 4: 7 * DAY, 5: 16 * DAY}
LAST_BOX = 5
MASTERED_BOX = 4
MAX_CARDS_PER_REQUEST = 20


def generate_flashcards(
    llm: LLM,
    chunks: list[Chunk],
    topic_of: TopicOf,
    count: int,
    existing_fronts: list[str] | None = None,
    rng: random.Random | None = None,
    on_progress: Callable[[int], None] = lambda done: None,
) -> list[dict]:
    if not 1 <= count <= MAX_CARDS_PER_REQUEST:
        raise ValueError(f"count must be from 1 to {MAX_CARDS_PER_REQUEST}")

    def parse(raw: dict, chunk: Chunk) -> dict:
        return {
            "doc_id": chunk.doc_id,
            "page": chunk.page,
            "topic": topic_of(chunk.doc_id, chunk.page),
            "front": required_text(raw, "front", chunk.text),
            "back": checked_text(raw, "back", chunk.text),
        }

    return generate_in_batches(
        llm,
        chunks,
        count,
        system=prompts.FLASHCARD_SYSTEM,
        list_key="cards",
        build_request=prompts.flashcard_request,
        parse_item=parse,
        label_of=lambda card: card["front"],
        existing_labels=existing_fronts,
        rng=rng,
        on_progress=on_progress,
    )


# --- Spaced repetition ----------------------------------------------------------
def after_review(box: int, knew: bool, now: float) -> tuple[int, float]:
    """The card's new box and the time it should come back."""
    new_box = min(box + 1, LAST_BOX) if knew else 1
    return new_box, now + BOX_WAIT[new_box]


def after_early_review(card: dict, knew: bool, now: float) -> tuple[int, float]:
    """For extra practice before a card is due.

    Knowing a card early proves little, so its schedule stays the same. Missing it still
    sends it back to box 1.
    """
    return (card["box"], card["due_at"]) if knew else after_review(card["box"], False, now)


def due_cards(cards: list[dict], now: float) -> list[dict]:
    """Cards ready to study: missed ones first, then the longest waiting."""
    ready = [card for card in cards if card["due_at"] <= now]
    return sorted(ready, key=lambda card: (card["last_knew"] != 0, card["due_at"], card["id"]))


def next_card(cards: list[dict], now: float) -> dict | None:
    """The card to show now, or None when the student is finished for today."""
    ready = due_cards(cards, now)
    if ready:
        return ready[0]
    # Nothing is due, but a missed card is waiting: bring it back early.
    missed = [card for card in cards if card["last_knew"] == 0]
    return min(missed, key=lambda card: card["due_at"], default=None)


def card_level(card: dict) -> str:
    """'new', 'learning' or 'mastered'."""
    if card["reviews"] == 0:
        return "new"
    return "mastered" if card["box"] >= MASTERED_BOX else "learning"


# --- Anki export -----------------------------------------------------------------
def to_anki_csv(cards: list[dict], source_of: Callable[[dict], tuple[str, str]]) -> str:
    """CSV that Anki imports directly (File > Import).

    The lines starting with # tell Anki how to read the file. `source_of` returns the
    document name and page label for a card.
    """
    output = io.StringIO()
    output.write("#separator:Comma\n#html:false\n#columns:Front,Back,Tags\n#tags column:3\n")
    writer = csv.writer(output, quoting=csv.QUOTE_ALL, lineterminator="\n")
    for card in cards:
        document, page_label = source_of(card)
        tags = f"StudyPilot::{_tag(document)}::{_tag(card['topic'])}"
        writer.writerow([card["front"], f"{card['back']}\n({document}, {page_label})", tags])
    return output.getvalue()


def _tag(text: str) -> str:
    """Anki tags cannot contain spaces."""
    return re.sub(r"[^\w-]+", "_", text).strip("_") or "General"

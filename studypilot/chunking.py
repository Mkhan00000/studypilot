"""Split pages into small overlapping chunks.

Two rules shape this file:
1. A chunk never crosses a page boundary, so it always has exactly one page number
   to cite.
2. Chunks are built from whole sentences where possible, and neighbouring chunks
   share a little text, so an idea on a boundary is not cut in half.
"""

from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass

from . import config
from .extraction import Page

LONGEST_WORD = 25  # anything longer is text without spaces, not a word
CHARS_PER_WORD = 4  # how much of such text counts as one word

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"“(])|\n+")


@dataclass(frozen=True)
class Chunk:
    id: str
    doc_id: str
    page: int
    heading: str  # first line of the page, used as a hint of what it is about
    text: str

    def text_for_embedding(self) -> str:
        """Add the page heading so later chunks of a page keep their context."""
        if self.heading and not self.text.startswith(self.heading):
            return f"{self.heading}\n{self.text}"
        return self.text

    def to_dict(self) -> dict:
        return asdict(self)


def chunk_pages(
    pages: list[Page],
    doc_id: str,
    max_words: int = config.CHUNK_WORDS,
    overlap_words: int = config.CHUNK_OVERLAP_WORDS,
) -> list[Chunk]:
    if max_words <= 0:
        raise ValueError("max_words must be positive")
    if not 0 <= overlap_words < max_words:
        raise ValueError("overlap_words must be at least 0 and smaller than max_words")

    chunks: list[Chunk] = []
    for page in pages:
        heading = page_heading(page.text)
        for position, text in enumerate(split_text(page.text, max_words, overlap_words)):
            chunks.append(
                Chunk(
                    id=f"{doc_id}-p{page.number}-c{position}",
                    doc_id=doc_id,
                    page=page.number,
                    heading=heading,
                    text=text,
                )
            )
    return chunks


def split_text(text: str, max_words: int, overlap_words: int) -> list[str]:
    """Greedily pack sentences into chunks of at most `max_words` words."""
    pieces: list[str] = []
    for sentence in _SENTENCE_END.split(text):
        if sentence and sentence.strip():
            pieces.extend(_split_long_sentence(sentence.strip(), max_words - overlap_words))

    chunks: list[str] = []
    current: list[str] = []
    current_words = 0
    for piece in pieces:
        piece_words = _size(piece)
        if current and current_words + piece_words > max_words:
            chunks.append("\n".join(current))
            current = _tail(current, min(overlap_words, max_words - piece_words))
            current_words = sum(_size(part) for part in current)
        current.append(piece)
        current_words += piece_words
    if current:
        chunks.append("\n".join(current))
    return chunks


def page_heading(text: str, max_words: int = 12) -> str:
    """The first line of a page, when it is short enough to be a title."""
    first_line = text.split("\n", 1)[0].strip()
    return first_line if 0 < len(first_line.split()) <= max_words else ""


def _size(text: str) -> int:
    """Length in words. Chinese, or a PDF that lost its spaces, would otherwise count as one."""
    return sum(
        1 if len(word) <= LONGEST_WORD else math.ceil(len(word) / CHARS_PER_WORD)
        for word in text.split()
    )


def _split_long_sentence(sentence: str, max_words: int) -> list[str]:
    if _size(sentence) <= max_words:
        return [sentence]
    room = max_words * CHARS_PER_WORD
    pieces: list[str] = []
    current: list[str] = []
    used = 0
    for word in sentence.split():
        parts = [word]
        if _size(word) > max_words:
            parts = [word[i : i + room] for i in range(0, len(word), room)]
        for part in parts:
            if current and used + _size(part) > max_words:
                pieces.append(" ".join(current))
                current, used = [], 0
            current.append(part)
            used += _size(part)
    return [*pieces, " ".join(current)]


def _tail(pieces: list[str], max_words: int) -> list[str]:
    """The end of the previous chunk, repeated at the start of the next one.

    Uses whole sentences when they fit; otherwise the last words of the final one.
    """
    if max_words <= 0:
        return []
    tail: list[str] = []
    used = 0
    for piece in reversed(pieces):
        words = _size(piece)
        if used + words > max_words:
            break
        tail.insert(0, piece)
        used += words
    if tail:
        return tail
    if _size(pieces[-1].split()[-1]) > max_words:
        return [pieces[-1][-max_words * CHARS_PER_WORD :].strip()]
    words = pieces[-1].split()
    while _size(" ".join(words)) > max_words:
        words.pop(0)
    return [" ".join(words)]

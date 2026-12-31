"""Revise in 10 minutes: a whole lecture on one page.

A free AI plan cannot read a long lecture in one go, so this works in two steps. First the
model picks the most important facts from each part. Then it reads only those facts and
writes the big picture and three questions. Pages and topics are added by code, as always.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass

from . import prompts
from .chunking import Chunk
from .errors import BadLLMOutputError, LLMError
from .generation import parse_items, required_text
from .llm import LLM, chat_json
from .retrieval import spread_sample

MAX_POINTS = 18  # what fits on one page
MAX_FACT_WORDS = 30
MAX_ANSWER_WORDS = 30  # also for the questions
QUESTIONS = 3
PART_WORDS = 1100
MAX_PARTS = 4  # a longer lecture is sampled evenly, and the page says so


@dataclass(frozen=True)
class Point:
    term: str
    fact: str
    page: int


@dataclass(frozen=True)
class QuickQuestion:
    question: str
    answer: str
    page: int


@dataclass(frozen=True)
class RevisionSheet:
    big_picture: str
    points: list[Point]
    questions: list[QuickQuestion]
    pages_read: list[int]  # so the student knows if something was left out

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, saved: dict) -> RevisionSheet:
        return cls(
            saved["big_picture"],
            [Point(**point) for point in saved["points"]],
            [QuickQuestion(**question) for question in saved["questions"]],
            saved["pages_read"],
        )

    def sections(self, topic_of: Callable[[int], str]) -> list[tuple[str, list[Point]]]:
        """Points grouped by topic, in the order of the lecture."""
        grouped: dict[str, list[Point]] = {}
        for point in sorted(self.points, key=lambda point: point.page):
            grouped.setdefault(topic_of(point.page), []).append(point)
        return list(grouped.items())


def make_sheet(
    llm: LLM, chunks: list[Chunk], on_progress: Callable[[float], None] = lambda done: None
) -> RevisionSheet:
    parts = split_into_parts(chunks)
    share = math.ceil(MAX_POINTS / max(len(parts), 1))
    points: list[Point] = []
    pages_read: set[int] = set()
    problem: LLMError = BadLLMOutputError("There is no text to summarise.")
    for number, part in enumerate(parts, start=1):
        try:
            points += _points_from(llm, part, share, points)
            pages_read.update(chunk.page for chunk in part)
        except BadLLMOutputError as error:
            problem = error  # one bad part should not lose the others
        except LLMError as error:
            if not points:
                raise
            problem = error  # for example the free limit: keep what we have
            break
        on_progress(number / (len(parts) + 1))
    if not points:
        raise problem
    points = points[:MAX_POINTS]
    big_picture, questions = _finish(llm, points)
    return RevisionSheet(big_picture, points, questions, sorted(pages_read))


def split_into_parts(chunks: list[Chunk]) -> list[list[Chunk]]:
    """Neighbouring chunks in groups small enough for one request each."""
    parts: list[list[Chunk]] = []
    used = PART_WORDS
    for chunk in spread_sample(chunks, PART_WORDS * MAX_PARTS):
        words = len(chunk.text.split())
        if used + words > PART_WORDS and len(parts) < MAX_PARTS:
            parts.append([])
            used = 0
        parts[-1].append(chunk)
        used += words
    return parts


def _points_from(llm: LLM, part: list[Chunk], count: int, so_far: list[Point]) -> list[Point]:
    def parse_point(raw: dict, chunk: Chunk) -> Point:
        term, fact = (required_text(raw, key, chunk.text) for key in ("term", "fact"))
        if len(fact.split()) > MAX_FACT_WORDS:
            raise ValueError(f'each "fact" needs at most {MAX_FACT_WORDS} words')
        # "Recall: Recall is the share found" would say the term twice.
        fact = re.sub(rf"^{re.escape(term)}\s*[:=-]\s*", "", fact, flags=re.IGNORECASE)
        return Point(term.rstrip(":. "), fact, chunk.page)

    seen = {_label(point) for point in so_far}
    found = chat_json(
        llm,
        prompts.REVISE_SYSTEM,
        prompts.revise_request(part, count),
        lambda data: parse_items(data, "points", part, parse_point, _label, seen),
    )
    return [point for _chunk, point in found[:count]]


def _label(point: Point) -> str:
    return point.fact


def _finish(llm: LLM, points: list[Point]) -> tuple[str, list[QuickQuestion]]:
    """The big picture and the questions. If this step fails, the facts are still useful."""
    facts = "\n".join(f"{point.term}: {point.fact}" for point in points)

    def parse(data: dict) -> tuple[str, list[QuickQuestion]]:
        questions = []
        for raw in data["questions"]:
            number = int(raw["fact"])
            if not 1 <= number <= len(points):
                raise ValueError(f'"fact" must be from 1 to {len(points)}')
            question, answer = (required_text(raw, key, facts) for key in ("question", "answer"))
            if max(len(question.split()), len(answer.split())) > MAX_ANSWER_WORDS:
                raise ValueError(f"questions and answers need at most {MAX_ANSWER_WORDS} words")
            questions.append(QuickQuestion(question, answer, points[number - 1].page))
        if len(questions) < QUESTIONS:
            raise ValueError(f"write exactly {QUESTIONS} questions")
        return required_text(data, "big_picture", facts), questions[:QUESTIONS]

    lines = [f"{point.term}: {point.fact}" for point in points]
    try:
        return chat_json(llm, prompts.REVISE_FINISH_SYSTEM, prompts.revise_finish_request(lines), parse)
    except LLMError:
        return "", []

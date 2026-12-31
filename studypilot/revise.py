"""Revise in 10 minutes: a whole lecture on one page.

A free AI plan cannot read a long lecture in one go, so this works in two steps. First the
model picks the most important facts from each part. Then it reads only those facts and
writes the big picture and three questions. Pages and topics are added by code, as always.

Models like to write everything about one page and forget others. So code checks that every
topic has a fact, asks again about forgotten ones, and names any that are still missing.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass

from . import prompts
from .chunking import Chunk
from .errors import BadLLMOutputError, LLMError
from .generation import checked_text, normalise_label, parse_items, required_text, word_share
from .llm import LLM, chat_json
from .retrieval import spread_sample

MAX_POINTS = 18  # what fits on one page
MAX_FACT_WORDS = 30
MAX_ANSWER_WORDS = 30  # also for the questions
QUESTIONS = 3
PART_WORDS = 1100
MAX_PARTS = 4  # a longer lecture is sampled evenly
MIN_TOPIC_WORDS = 30  # a title slide needs no fact
# Asked for a fact from a slide that has none, the live model wrote one from its own memory. Those
# shared 10% and 20% of their words with the slide, and right ones 30% to 100%.
MIN_SUPPORT = 0.25

TopicOf = Callable[[int], str]  # page -> topic name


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
    missing: list[str]  # topics without a fact, so the student knows what to read elsewhere

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, saved: dict) -> RevisionSheet:
        return cls(
            saved["big_picture"],
            [Point(**point) for point in saved["points"]],
            [QuickQuestion(**question) for question in saved["questions"]],
            saved["missing"],
        )

    def sections(self, topic_of: TopicOf) -> list[tuple[str, list[Point]]]:
        """Points grouped by topic, in the order of the lecture."""
        grouped: dict[str, list[Point]] = {}
        for point in sorted(self.points, key=lambda point: point.page):
            grouped.setdefault(topic_of(point.page), []).append(point)
        return list(grouped.items())


def make_sheet(
    llm: LLM,
    chunks: list[Chunk],
    topic_of: TopicOf,
    on_progress: Callable[[float], None] = lambda done: None,
) -> RevisionSheet:
    parts = split_into_parts(chunks)
    share = math.ceil(MAX_POINTS / max(len(parts), 1))
    points: list[Point] = []
    problem: LLMError = BadLLMOutputError("There is no text to summarise.")
    for number, part in enumerate(parts, start=1):
        try:
            points += _points_from(llm, part, share, points, topic_of)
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
    points = fair_share(points, MAX_POINTS, topic_of)
    big_picture, questions = _finish(llm, points)
    return RevisionSheet(big_picture, points, questions, forgotten_topics(chunks, points, topic_of))


def forgotten_topics(chunks: list[Chunk], points: list[Point], topic_of: TopicOf) -> list[str]:
    """Topics with real text but no fact, in the order of the lecture."""
    words: dict[str, int] = {}
    for chunk in chunks:
        topic = topic_of(chunk.page)
        words[topic] = words.get(topic, 0) + len(chunk.text.split())
    covered = {topic_of(point.page) for point in points}
    return [topic for topic, count in words.items() if count >= MIN_TOPIC_WORDS and topic not in covered]


def fair_share(points: list[Point], count: int, topic_of: TopicOf) -> list[Point]:
    """At most `count` points: one from every topic first, then a second one, and so on."""
    turns: dict[str, int] = {}
    ranked = []
    for point in points:
        topic = topic_of(point.page)
        turns[topic] = turns.get(topic, 0) + 1
        ranked.append((turns[topic], point))
    ranked.sort(key=lambda entry: entry[0])
    return sorted((point for _turn, point in ranked[:count]), key=lambda point: point.page)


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


def _points_from(
    llm: LLM, part: list[Chunk], count: int, so_far: list[Point], topic_of: TopicOf
) -> list[Point]:
    points = _ask(llm, part, count, so_far)
    forgotten = forgotten_topics(part, so_far + points, topic_of)
    if forgotten:
        again = [chunk for chunk in part if topic_of(chunk.page) in forgotten]
        try:
            points += _ask(llm, again, min(2 * len(forgotten), count), so_far + points)
        except LLMError:
            pass  # these topics are then listed as missing
    return fair_share(points, count, topic_of)


def _ask(llm: LLM, part: list[Chunk], count: int, so_far: list[Point]) -> list[Point]:
    def parse_point(raw: dict, chunk: Chunk) -> Point:
        term, fact = (checked_text(raw, key, chunk.text) for key in ("term", "fact"))
        if len(fact.split()) > MAX_FACT_WORDS:
            raise ValueError(f'each "fact" needs at most {MAX_FACT_WORDS} words')
        if word_share(f"{term} {fact}", chunk) < MIN_SUPPORT:
            raise ValueError(f'the source does not say this about "{term}"')
        # "Recall: Recall is the share found" would say the term twice.
        fact = re.sub(rf"^{re.escape(term)}\s*[:=-]\s*", "", fact, flags=re.IGNORECASE)
        return Point(term.rstrip(":. "), fact, chunk.page)

    seen = {normalise_label(point.term) for point in so_far}
    found = chat_json(
        llm,
        prompts.REVISE_SYSTEM,
        prompts.revise_request(part, count),
        lambda data: parse_items(data, "points", part, parse_point, lambda p: p.term, seen),
    )
    return [point for _chunk, point in found]


def _finish(llm: LLM, points: list[Point]) -> tuple[str, list[QuickQuestion]]:
    """The big picture and the questions. If this step fails, the facts are still useful."""
    facts = "\n".join(f"{point.term}: {point.fact}" for point in points)

    def parse(data: dict) -> tuple[str, list[QuickQuestion]]:
        questions = []
        for raw in data["questions"]:
            number = int(raw["fact"])
            if not 1 <= number <= len(points):
                raise ValueError(f'"fact" must be from 1 to {len(points)}')
            question, answer = (checked_text(raw, key, facts) for key in ("question", "answer"))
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

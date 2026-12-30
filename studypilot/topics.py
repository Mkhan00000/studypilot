"""Work out which topics a document covers and which pages belong to each.

A question's topic is looked up from its page number, never invented by the model.
That keeps names consistent, so results from different exams can be added together.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from . import prompts
from .chunking import page_heading
from .errors import LLMError
from .extraction import Page
from .llm import LLM, chat_json

MAX_TOPICS = 12
GENERAL = "General"

# Pages such as these do not teach a topic of their own.
_ADMIN_HEADINGS = {
    "agenda", "outline", "contents", "table of contents", "overview", "summary", "recap",
    "references", "bibliography", "further reading", "questions", "any questions", "q&a",
    "thank you", "thanks", "learning objectives", "learning outcomes", "appendix",
}


@dataclass(frozen=True)
class Topic:
    name: str
    pages: list[int]


def topics_from_headings(pages: list[Page]) -> list[Topic]:
    """Group pages by title. Free and instant, and ideal for most lecture slides."""
    grouped: dict[str, list[int]] = {}
    names: dict[str, str] = {}
    current: str | None = None
    for page in pages:
        heading = _tidy(page_heading(page.text))
        key = heading.lower()
        if heading and key not in _ADMIN_HEADINGS:
            current = key
            names.setdefault(key, heading)
        if current is not None:  # untitled pages belong to the topic before them
            grouped.setdefault(current, []).append(page.number)
    if not grouped:
        return [Topic(GENERAL, [page.number for page in pages])]
    return [Topic(names[key], numbers) for key, numbers in grouped.items()]


def find_topics(pages: list[Page], llm: LLM | None = None) -> list[Topic]:
    """Use page titles when they are good enough; otherwise ask the model to group pages."""
    from_headings = topics_from_headings(pages)
    if llm is None or titles_are_good(pages):
        return from_headings
    try:
        return ask_for_topics(pages, llm)
    except LLMError:
        return from_headings  # nicer topics are a bonus; the upload must still succeed


def titles_are_good(pages: list[Page]) -> bool:
    """True when page titles alone make sensible topics."""
    titled = sum(bool(page_heading(page.text)) for page in pages)
    few = len(topics_from_headings(pages)) <= MAX_TOPICS
    return len(pages) < 3 or (titled >= 0.7 * len(pages) and few)


def ask_for_topics(pages: list[Page], llm: LLM) -> list[Topic]:
    return chat_json(
        llm,
        prompts.TOPICS_SYSTEM,
        prompts.topics_request(pages, MAX_TOPICS),
        lambda data: _parse_topics(data, pages),
        max_tokens=2000,
        temperature=0.1,
    )


def topic_for_page(topics: list[Topic], page: int) -> str:
    """The topic containing this page, or the closest one before it."""
    best, best_page = GENERAL, -1
    for topic in topics:
        for number in topic.pages:
            if number == page:
                return topic.name
            if best_page < number < page:
                best, best_page = topic.name, number
    if best_page == -1 and topics:
        return topics[0].name
    return best


def _parse_topics(data: dict, pages: list[Page]) -> list[Topic]:
    valid = {page.number for page in pages}
    assigned: dict[int, str] = {}
    for item in data["topics"]:
        name = _tidy(str(item["name"]))
        for number in item["pages"]:
            if name and int(number) in valid:
                assigned.setdefault(int(number), name)
    if not assigned:
        raise ValueError("no topic has a valid page number")

    grouped: dict[str, list[int]] = {}
    current = assigned[min(assigned)]
    for page in pages:  # pages the model skipped join the topic before them
        current = assigned.get(page.number, current)
        grouped.setdefault(current, []).append(page.number)
    if len(grouped) > MAX_TOPICS + 3:
        raise ValueError(f"use at most {MAX_TOPICS} topics")
    return [Topic(name, numbers) for name, numbers in grouped.items()]


def _tidy(heading: str) -> str:
    """'Gradient Descent (cont.)' and '3.2 Gradient Descent' -> 'Gradient Descent'."""
    heading = re.sub(r"^\s*(?:\d+(?:\.\d+)*[.):]?|[•*-])\s+", "", heading)
    heading = re.sub(
        r"\s*[-–(\[]*\s*(?:cont(?:inued|'d|\.)?|part\s+\d+|\d+\s*/\s*\d+)\s*[)\]]*\s*$",
        "", heading, flags=re.IGNORECASE,
    )
    return heading.strip(" :-–").strip()[:80]

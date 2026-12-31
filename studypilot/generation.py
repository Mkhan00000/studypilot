"""Shared machinery for making exam questions and flashcards from a document.

Free LLM plans allow only a few thousand tokens per minute, so work is done in small
batches. Each batch sees a different slice of the document, which also spreads the
questions across the whole lecture.
"""

from __future__ import annotations

import random
import re
from collections.abc import Callable
from typing import TypeVar

from . import prompts
from .arithmetic import wrong_sum
from .chunking import Chunk
from .errors import BadLLMOutputError, LLMError
from .keyword_search import tokenize
from .llm import LLM, chat_json
from .retrieval import spread_sample

T = TypeVar("T")

BATCH_SIZE = 5
SPARE_SOURCES = 2  # extra chunks per batch, in case one is only a title slide
CONTEXT_WORDS = 1100  # about 1,600 tokens of lecture text per batch, at most
MOST_WORDS, CLEARLY_MORE = 0.6, 0.3  # see check_source

TopicOf = Callable[[str, int], str]  # (doc_id, page) -> topic name


def generate_in_batches(
    llm: LLM,
    chunks: list[Chunk],
    count: int,
    *,
    system: str,
    list_key: str,
    build_request: Callable[[list[Chunk], int, list[str]], str],
    parse_item: Callable[[dict, Chunk], T],
    label_of: Callable[[T], str],
    existing_labels: list[str] | None = None,
    rng: random.Random | None = None,
    on_progress: Callable[[int], None] = lambda done: None,
) -> list[T]:
    """Collect `count` valid items. Broken or repeated items are dropped and replaced.

    May return fewer than `count` if the model cannot produce more, but never an empty
    list: that raises an error with a clear message.
    """
    rng = rng or random.Random()
    labels = list(existing_labels or [])
    seen = {normalise_label(label) for label in labels}
    items: list[T] = []
    reserve: list[T] = []  # good items that reuse a source, kept only to fill gaps
    used_chunks: set[str] = set()
    offset = rng.randrange(max(len(chunks), 1))
    last_error: LLMError | None = None

    def keep(item: T) -> None:
        items.append(item)
        labels.append(label_of(item))
        on_progress(len(items))

    for _round in range(-(-count // BATCH_SIZE) + 2):  # two spare rounds for replacements
        fresh = [chunk for chunk in chunks if chunk.id not in used_chunks]
        # A short document runs out of new places to ask about, and then repeats are fine.
        missing = count - len(items) - (0 if fresh else len(reserve))
        if missing <= 0:
            break
        ask = min(missing, BATCH_SIZE)
        sample = spread_sample(
            fresh or chunks, CONTEXT_WORDS, offset, max_chunks=ask + SPARE_SOURCES
        )
        rng.shuffle(sample)  # models favour the first sources, so vary which come first
        offset += 1

        def parse(data: dict, sample=sample) -> list[tuple[Chunk, T]]:
            return parse_items(data, list_key, sample, parse_item, label_of, seen)

        try:
            batch = chat_json(llm, system, build_request(sample, ask, labels), parse)
        except BadLLMOutputError as error:
            last_error = error
            continue
        except LLMError as error:
            if items or reserve:  # for example a rate limit: keep what we already have
                break
            raise error
        for chunk, item in batch:
            seen.add(normalise_label(label_of(item)))
            if chunk.id in used_chunks or len(items) >= count:
                reserve.append(item)
            else:
                used_chunks.add(chunk.id)
                keep(item)

    for item in reserve[: count - len(items)]:
        keep(item)
    if not items:
        raise last_error or BadLLMOutputError("The AI model produced nothing usable. Try again.")
    return items


def parse_items(data, list_key, sample, parse_item, label_of, seen) -> list[tuple]:
    """Keep the good items. Complain to the model only if every one of them is bad."""
    good, problems, new_labels = [], [], set()
    for raw in data[list_key]:
        try:
            chunk = check_source(raw, source_chunk(raw.get("source"), sample), sample)
            item = parse_item(raw, chunk)
        except (ValueError, KeyError, TypeError, AttributeError) as problem:
            problems.append(str(problem))
            continue
        label = normalise_label(label_of(item))
        if label in seen or label in new_labels:
            problems.append("a repeated item")
            continue
        new_labels.add(label)
        good.append((chunk, item))
    if not good:
        raise ValueError("; ".join(problems[:3]) or f'"{list_key}" is empty')
    return good


def source_chunk(source, sample: list[Chunk]) -> Chunk:
    """Turn "S2" into the chunk it stands for. This is where page numbers come from."""
    match = re.search(r"\d+", str(source))
    if not match or not 1 <= int(match.group()) <= len(sample):
        raise ValueError(f'"source" must be S1 to S{len(sample)}, not {source!r}')
    return sample[int(match.group()) - 1]


def check_source(raw: dict, named: Chunk, sample: list[Chunk]) -> Chunk:
    """Correct a wrong source number, which would send the student to the wrong page.

    The words of the item decide, but only when they are clear: another source must
    contain most of them, and many more than the source the model named.
    """
    text = " ".join(str(value) for key, value in raw.items() if key != "source")
    best = max(sample, key=lambda chunk: word_share(text, chunk))
    needed = max(MOST_WORDS, word_share(text, named) + CLEARLY_MORE)
    return best if word_share(text, best) >= needed else named


def word_share(text: str, chunk: Chunk) -> float:
    """How much of the text's important words appear in the chunk, from 0 to 1."""
    words = set(tokenize(text))
    return len(words & set(tokenize(chunk.text_for_embedding()))) / len(words) if words else 0.0


def required_text(raw: dict, key: str, material: str = "") -> str:
    """A non-empty string, with leaked source names such as [S1] tidied away.

    The student never sees source numbers, so "as S1 says" would only confuse them.
    `material` is the text the model was given. When it has its own "S1", only the square
    brackets of a real source label are removed.
    """
    value = raw[key]
    if not isinstance(value, str | int | float):
        raise ValueError(f'"{key}" must be text')
    text = re.sub(r"\s*[\[【]\s*S\d+(?:\s*,\s*S\d+)*\s*[\]】]", "", str(value))
    if not prompts.uses_label_names(material):
        text = re.sub(r"\s*\(\s*S\d+(?:\s*,\s*S\d+)*\s*\)", "", text)
        text = re.sub(r"(^|[.!?]\s+)(?:[Tt]he\s+)?(?:[Ss]ource\s+)?S\d{1,2}\b", r"\1The lecture", text)
        text = re.sub(r"\b(?:the\s+)?(?:source\s+)?S\d{1,2}\b", "the lecture", text)
    text = prompts.restore_label_names(text).strip()
    if not text.strip(".… "):  # small models sometimes copy the "..." from the example
        raise ValueError(f'"{key}" is empty')
    return text


def checked_text(raw: dict, key: str, material: str = "") -> str:
    """Text that teaches something, so every sum in it must be right."""
    text = required_text(raw, key, material)
    if mistake := wrong_sum(text):
        raise ValueError(f'"{key}" has a wrong sum: {mistake}')
    return text


def normalise_label(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()

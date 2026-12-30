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

from .chunking import Chunk
from .errors import BadLLMOutputError, LLMError
from .llm import LLM, chat_json
from .retrieval import spread_sample

T = TypeVar("T")

BATCH_SIZE = 5
CONTEXT_WORDS = 900  # about 1,300 tokens of lecture text per batch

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
    offset = rng.randrange(max(len(chunks), 1))
    last_error: LLMError | None = None

    for _round in range(-(-count // BATCH_SIZE) + 2):  # two spare rounds for replacements
        missing = count - len(items)
        if missing <= 0:
            break
        sample = spread_sample(chunks, CONTEXT_WORDS, offset)
        rng.shuffle(sample)  # models favour the first sources, so vary which come first
        offset += 1
        ask = min(missing, BATCH_SIZE)

        def parse(data: dict, sample=sample) -> list[T]:
            return _parse_items(data, list_key, sample, parse_item, label_of, seen)

        try:
            batch = chat_json(llm, system, build_request(sample, ask, labels), parse)
        except BadLLMOutputError as error:
            last_error = error
            continue
        except LLMError as error:
            if items:  # for example a rate limit: keep what we already have
                break
            raise error
        for item in batch[:missing]:
            items.append(item)
            labels.append(label_of(item))
            seen.add(normalise_label(label_of(item)))
        on_progress(len(items))

    if not items:
        raise last_error or BadLLMOutputError("The AI model produced nothing usable. Try again.")
    return items


def _parse_items(data, list_key, sample, parse_item, label_of, seen) -> list:
    """Keep the good items. Complain to the model only if every one of them is bad."""
    good, problems, new_labels = [], [], set()
    for raw in data[list_key]:
        try:
            item = parse_item(raw, source_chunk(raw.get("source"), sample))
        except (ValueError, KeyError, TypeError, AttributeError) as problem:
            problems.append(str(problem))
            continue
        label = normalise_label(label_of(item))
        if label in seen or label in new_labels:
            problems.append("a repeated item")
            continue
        new_labels.add(label)
        good.append(item)
    if not good:
        raise ValueError("; ".join(problems[:3]) or f'"{list_key}" is empty')
    return good


def source_chunk(source, sample: list[Chunk]) -> Chunk:
    """Turn "S2" into the chunk it stands for. This is where page numbers come from."""
    match = re.search(r"\d+", str(source))
    if not match or not 1 <= int(match.group()) <= len(sample):
        raise ValueError(f'"source" must be S1 to S{len(sample)}, not {source!r}')
    return sample[int(match.group()) - 1]


def required_text(raw: dict, key: str) -> str:
    """A non-empty string with any leaked source marks such as [S1] removed."""
    value = raw[key]
    if not isinstance(value, str | int | float):
        raise ValueError(f'"{key}" must be text')
    text = re.sub(r"\s*[\[(【]\s*S\d+(?:\s*,\s*S\d+)*\s*[\])】]", "", str(value)).strip()
    if not text:
        raise ValueError(f'"{key}" is empty')
    return text


def normalise_label(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()

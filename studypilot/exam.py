"""Write a mock exam from the uploaded material."""

from __future__ import annotations

import random
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass, field

from . import prompts
from .arithmetic import contradicts_working
from .chunking import Chunk
from .generation import TopicOf, checked_text, generate_in_batches, required_text
from .llm import LLM

DIFFICULTIES = ("easy", "medium", "hard")
MAX_MCQ = 15
MAX_SHORT = 6
MAX_KEY_POINTS = 6


@dataclass(frozen=True)
class Question:
    kind: str  # "mcq" or "short"
    doc_id: str
    page: int
    topic: str
    question: str
    explanation: str
    options: list[str] = field(default_factory=list)  # multiple choice only
    correct: int | None = None  # position of the right option
    model_answer: str = ""  # short answer only
    key_points: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def generate_exam(
    llm: LLM,
    chunks: list[Chunk],
    topic_of: TopicOf,
    *,
    mcq_count: int,
    short_count: int,
    difficulty: str,
    rng: random.Random | None = None,
    on_progress: Callable[[int], None] = lambda done: None,
) -> list[Question]:
    if difficulty not in DIFFICULTIES:
        raise ValueError(f"difficulty must be one of {DIFFICULTIES}")
    if not 0 <= mcq_count <= MAX_MCQ or not 0 <= short_count <= MAX_SHORT:
        raise ValueError("question count out of range")
    if mcq_count + short_count == 0:
        raise ValueError("ask for at least one question")
    rng = rng or random.Random()

    questions: list[Question] = []
    for kind, count in (("mcq", mcq_count), ("short", short_count)):
        if not count:
            continue
        already = len(questions)
        parse = _parse_mcq if kind == "mcq" else _parse_short
        questions += generate_in_batches(
            llm,
            chunks,
            count,
            system=prompts.EXAM_SYSTEM,
            list_key="questions",
            build_request=lambda sample, n, avoid, kind=kind: prompts.exam_request(
                sample, kind, n, difficulty, avoid
            ),
            parse_item=lambda raw, chunk, parse=parse: parse(raw, chunk, topic_of, rng),
            label_of=lambda question: question.question,
            existing_labels=[question.question for question in questions],
            rng=rng,
            on_progress=lambda done, already=already: on_progress(already + done),
        )
    return questions


def _parse_mcq(raw: dict, chunk: Chunk, topic_of: TopicOf, rng: random.Random) -> Question:
    options = [required_text({"option": option}, "option", chunk.text) for option in raw["options"]]
    answer = required_text(raw, "answer", chunk.text)
    correct = _find_answer(answer, options)
    options = _strip_letters(options)
    if len(options) != 4 or len({option.lower() for option in options}) != 4:
        raise ValueError("each question needs exactly 4 different options")
    if any(_REFERS_TO_OPTIONS.match(option) for option in options):
        raise ValueError('options such as "Both A and B" are not allowed, because options are shuffled')
    explanation = checked_text(raw, "explanation", chunk.text)
    working = checked_text(raw, "working", chunk.text) if raw.get("working") else ""
    if contradicts_working(options[correct], f"{working}\n{explanation}"):
        raise ValueError('"answer" is not the number that "working" arrives at')
    explanation = _name_options(explanation, options)

    # Models put the right answer in the same place too often, so shuffle here.
    right_option = options[correct]
    rng.shuffle(options)
    return Question(
        kind="mcq",
        doc_id=chunk.doc_id,
        page=chunk.page,
        topic=topic_of(chunk.doc_id, chunk.page),
        question=required_text(raw, "question", chunk.text),
        explanation=explanation,
        options=options,
        correct=options.index(right_option),
    )


def _parse_short(raw: dict, chunk: Chunk, topic_of: TopicOf, rng: random.Random) -> Question:
    points = [checked_text({"point": point}, "point", chunk.text) for point in raw["key_points"]]
    if not points:
        raise ValueError('"key_points" is empty')
    if len(points) > MAX_KEY_POINTS:  # cutting the list would drop something the question asks for
        raise ValueError('"key_points" needs only 2 or 3 entries')
    return Question(
        kind="short",
        doc_id=chunk.doc_id,
        page=chunk.page,
        topic=topic_of(chunk.doc_id, chunk.page),
        question=required_text(raw, "question", chunk.text),
        explanation=checked_text(raw, "explanation", chunk.text),
        model_answer=checked_text(raw, "model_answer", chunk.text),
        key_points=points,
    )


_LETTER = re.compile(r"^\s*\(?([A-Da-d])[).:]\s*")
# "Both A and B", "A and C are correct", "All of the above"
_REFERS_TO_OPTIONS = re.compile(
    r"^(?:(?i:both|neither|either|only|options?)\s+)*\(?[A-D]\)?(?:\s*,\s*\(?[A-D]\)?)*,?\s*(?:and|or|nor|&)\s*"
    r"\(?[A-D]\)?(?:\s+(?:is|are)\s+(?:both\s+)?(?:correct|true|right))?\.?$"
    r"|^(?i:all|none|both|neither|any)\s+(?i:of\s+)?(?i:the|these)\s*(?i:above|options|answers)?\.?$"
)


def _name_options(explanation: str, options: list[str]) -> str:
    """Replace "option B" with the option's words, because shuffling moves the letters."""
    return re.sub(
        r"\b(?i:option|answer|choice)\s+\(?([A-D])\)?(?!\w)",
        lambda match: f"“{options['ABCD'.index(match[1])].rstrip('.')}”",
        explanation,
    )


def _strip_letters(options: list[str]) -> list[str]:
    """Remove "A) ", "B) "... but only when every option has one, in order."""
    letters = [_LETTER.match(option) for option in options]
    if all(letters) and [m.group(1).upper() for m in letters] == list("ABCD")[: len(options)]:
        return [_LETTER.sub("", option).strip() for option in options]
    return options


def _find_answer(answer: str, options: list[str]) -> int:
    """Match the stated answer to an option by its text, or else by its letter."""

    def tidy(text: str) -> str:
        return re.sub(r"\s+", " ", _LETTER.sub("", text)).strip().rstrip(".").lower()

    matches = [i for i, option in enumerate(options) if tidy(option) == tidy(answer)]
    if len(matches) == 1:
        return matches[0]
    letter = re.fullmatch(r"\(?([A-Da-d])[).:]?", answer.strip())
    if letter:
        position = "abcd".index(letter.group(1).lower())
        if position < len(options):
            return position
    raise ValueError('"answer" must be an exact copy of one option')

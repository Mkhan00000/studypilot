"""Mark a finished exam.

Multiple choice is marked by plain code. For short answers the model only decides
whether each key point is present, and code turns that into points. If the model is
unavailable, a keyword check is used instead and the mark is labelled as an estimate.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

from . import prompts
from .errors import LLMError
from .exam import Question
from .keyword_search import tokenize
from .llm import LLM, chat_json

MCQ_POINTS = 1.0
SHORT_POINTS = 2.0
KEYWORDS_NEEDED = 0.6  # share of a key point's words that must appear in the answer
MAX_ANSWER_CHARS = 2000


@dataclass(frozen=True)
class Result:
    earned: float
    possible: float
    feedback: str = ""
    covered: list[bool] | None = None  # short answers: one entry per key point
    estimated: bool = False  # True when marked by keywords, not by the model

    @property
    def is_full_marks(self) -> bool:
        return self.earned >= self.possible

    def to_dict(self) -> dict:
        return asdict(self)


def grade_exam(questions: list[Question], answers: list, llm: LLM | None = None) -> list[Result]:
    """`answers` holds an option position (multiple choice), text, or None per question."""
    if len(questions) != len(answers):
        raise ValueError("There must be exactly one answer per question")
    results: list[Result | None] = [None] * len(questions)
    to_mark: list[int] = []
    for index, (question, answer) in enumerate(zip(questions, answers)):
        if question.kind == "mcq":
            results[index] = grade_mcq(question, answer)
        elif not (answer or "").strip():
            results[index] = Result(0, SHORT_POINTS, "No answer given.",
                                    [False] * len(question.key_points))
        else:
            to_mark.append(index)

    if to_mark:
        pairs = [(questions[i], answers[i].strip()[:MAX_ANSWER_CHARS]) for i in to_mark]
        for index, result in zip(to_mark, grade_short_answers(pairs, llm)):
            results[index] = result
    return results


def grade_mcq(question: Question, answer: int | None) -> Result:
    is_right = answer is not None and answer == question.correct
    return Result(MCQ_POINTS if is_right else 0.0, MCQ_POINTS)


def grade_short_answers(
    pairs: list[tuple[Question, str]], llm: LLM | None = None
) -> list[Result]:
    if llm is not None:
        try:
            return _grade_with_model(pairs, llm)
        except LLMError:
            pass  # the student still deserves a mark: use the keyword check below
    return [_grade_with_keywords(question, answer) for question, answer in pairs]


def points_for(covered: list[bool]) -> float:
    """Points in proportion to key points covered, rounded to the nearest half."""
    if not covered:
        return 0.0
    return round(SHORT_POINTS * sum(covered) / len(covered) * 2) / 2


def percent(results: list[Result]) -> int:
    possible = sum(result.possible for result in results)
    return round(100 * sum(result.earned for result in results) / possible) if possible else 0


def topic_rows(questions: list[Question], results: list[Result]) -> list[dict]:
    """One row per question, saved so weak topics can be found across many exams."""
    return [
        {
            "doc_id": question.doc_id,
            "topic": question.topic,
            "page": question.page,
            "earned": result.earned,
            "possible": result.possible,
        }
        for question, result in zip(questions, results)
    ]


def _grade_with_model(pairs: list[tuple[Question, str]], llm: LLM) -> list[Result]:
    items = [
        (number, question.question, question.key_points, answer)
        for number, (question, answer) in enumerate(pairs, start=1)
    ]

    def parse(data: dict) -> list[Result]:
        by_id = {int(item["id"]): item for item in data["results"]}
        marked = []
        for number, (question, _answer) in enumerate(pairs, start=1):
            if number not in by_id:
                raise ValueError(f"the result for id {number} is missing")
            covered = by_id[number]["covered"]
            if len(covered) != len(question.key_points) or not all(
                isinstance(value, bool) for value in covered
            ):
                raise ValueError(
                    f'"covered" for id {number} needs {len(question.key_points)} true/false values'
                )
            feedback = str(by_id[number].get("feedback", "")).strip()
            marked.append(Result(points_for(covered), SHORT_POINTS, feedback, covered))
        return marked

    return chat_json(
        llm, prompts.GRADING_SYSTEM, prompts.grading_request(items), parse, temperature=0.0
    )


def _grade_with_keywords(question: Question, answer: str) -> Result:
    covered = [mentions(answer, point) for point in question.key_points]
    return Result(
        points_for(covered),
        SHORT_POINTS,
        "Marked by matching key words, so treat this score as a rough guide. "
        "Compare your answer with the model answer.",
        covered,
        estimated=True,
    )


def mentions(answer: str, key_point: str) -> bool:
    """Does the answer contain enough of the key point's important words?"""
    needed = set(tokenize(key_point))
    if not needed:
        return False
    words = set(tokenize(answer))
    found = sum(any(_same_word(need, word) for word in words) for need in needed)
    return found / len(needed) >= KEYWORDS_NEEDED


def _same_word(one: str, other: str) -> bool:
    """'reduces' matches 'reducing': the same first letters, for longer words only."""
    if one == other:
        return True
    shared = min(len(one), len(other))
    return shared >= 5 and one[: shared - 2] == other[: shared - 2] and one[:4] == other[:4]

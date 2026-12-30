import random

import pytest

from helpers import FakeLLM
from studypilot.chunking import Chunk
from studypilot.errors import BadLLMOutputError, RateLimitedError
from studypilot.exam import Question, generate_exam
from studypilot.scoring import (
    Result,
    grade_exam,
    grade_mcq,
    mentions,
    percent,
    points_for,
    topic_rows,
)

CHUNKS = [Chunk(f"d-{n}", "d", n, "", f"Fact number {n} about topic {n}. " * 5) for n in range(1, 9)]


def topic_of(doc_id, page):
    return f"Topic {page}"


def raw_mcq(n, **changes):
    return {"source": "S1", "question": f"Question {n}?", "options": ["w", "x", "y", "z"],
            "answer": "y", "explanation": "Because."} | changes


def raw_short(n, **changes):
    return {"source": "S1", "question": f"Explain {n}?", "model_answer": "It is.",
            "key_points": ["one idea", "two idea"], "explanation": "Because."} | changes


def build(llm, mcq=1, short=0, **options):
    return generate_exam(llm, CHUNKS, topic_of, mcq_count=mcq, short_count=short,
                         difficulty="medium", rng=random.Random(1), **options)


# --- Generating -------------------------------------------------------------------
def test_page_comes_from_the_source_the_model_was_shown():
    def reply(system, messages):
        import json
        import re

        first = re.search(r"\[S3\]\nFact number (\d+)", messages[0]["content"]).group(1)
        reply.expected_page = int(first)
        return json.dumps({"questions": [raw_mcq(1, source="S3")]})

    question = build(FakeLLM(reply))[0]
    assert question.page == reply.expected_page
    assert question.topic == f"Topic {reply.expected_page}"


def test_right_answer_survives_shuffling():
    questions = build(FakeLLM({"questions": [raw_mcq(n) for n in range(5)]}), mcq=5)
    assert all(q.options[q.correct] == "y" for q in questions)
    assert len({q.correct for q in questions}) > 1  # not always in the same place


@pytest.mark.parametrize(
    "changes, right",
    [
        ({"answer": "C"}, "y"),
        ({"answer": "Y."}, "y"),
        ({"options": ["A) w", "B) x", "C) y", "D) z"], "answer": "C) y"}, "y"),
        ({"options": ["A. w", "B. x", "C. y", "D. z"], "answer": "y"}, "y"),
        ({"options": [1, 2, 3, 4], "answer": 3}, "3"),
    ],
)
def test_answer_formats_models_really_use(changes, right):
    question = build(FakeLLM({"questions": [raw_mcq(1, **changes)]}))[0]
    assert question.options[question.correct] == right
    assert not any(option.startswith(("A)", "B.")) for option in question.options)


@pytest.mark.parametrize(
    "changes",
    [{"answer": "not an option"}, {"options": ["w", "x", "y"]}, {"options": ["y", "y", "x", "w"]},
     {"source": "S99"}, {"source": None}, {"question": ""}, {"explanation": None}],
)
def test_broken_questions_are_dropped_and_replaced(changes):
    llm = FakeLLM({"questions": [raw_mcq(1, **changes), raw_mcq(2)]}, {"questions": [raw_mcq(3)]})
    questions = build(llm, mcq=2)
    assert [q.question for q in questions] == ["Question 2?", "Question 3?"]


def test_repeated_questions_are_dropped():
    llm = FakeLLM({"questions": [raw_mcq(1), raw_mcq(1), raw_mcq(2)]}, {"questions": [raw_mcq(3)]})
    assert len({q.question for q in build(llm, mcq=3)}) == 3


def test_extra_questions_are_cut_to_the_requested_number():
    assert len(build(FakeLLM({"questions": [raw_mcq(n) for n in range(9)]}), mcq=3)) == 3


def test_mixed_exam_and_progress():
    seen = []
    llm = FakeLLM({"questions": [raw_mcq(1), raw_mcq(2)]}, {"questions": [raw_short(1)]})
    questions = build(llm, mcq=2, short=1, on_progress=seen.append)
    assert [q.kind for q in questions] == ["mcq", "mcq", "short"]
    assert seen == [2, 3]


def test_leaked_source_marks_are_removed():
    llm = FakeLLM({"questions": [raw_mcq(1, question="What is x [S1]?", explanation="As in (S2).")]})
    question = build(llm)[0]
    assert (question.question, question.explanation) == ("What is x?", "As in.")


def test_partial_exam_is_kept_when_the_limit_is_reached():
    llm = FakeLLM({"questions": [raw_mcq(n) for n in range(5)]}, RateLimitedError("wait"))
    assert len(build(llm, mcq=10)) == 5


def test_nothing_usable_is_a_clear_error():
    with pytest.raises(BadLLMOutputError):
        build(FakeLLM(*["nonsense"] * 6))
    with pytest.raises(RateLimitedError):
        build(FakeLLM(RateLimitedError("wait")))


# --- Marking ------------------------------------------------------------------------
MCQ = Question("mcq", "d", 1, "T1", "Q?", "E", ["a", "b", "c", "d"], 2)
SHORT = Question("short", "d", 2, "T2", "Why?", "E", model_answer="M",
                 key_points=["training error is low", "validation error is much higher"])


@pytest.mark.parametrize("answer, earned", [(2, 1), (0, 0), (None, 0)])
def test_multiple_choice(answer, earned):
    assert grade_mcq(MCQ, answer) == Result(earned, 1)


@pytest.mark.parametrize(
    "covered, points",
    [([True, True], 2), ([True, False], 1), ([False, False], 0), ([True, False, False], 0.5),
     ([True, True, False], 1.5), ([], 0)],
)
def test_short_answer_points(covered, points):
    assert points_for(covered) == points


def test_model_decides_key_points_and_code_adds_them_up():
    llm = FakeLLM({"results": [{"id": 1, "covered": [True, False], "feedback": "Nice start."}]})
    result = grade_exam([MCQ, SHORT], [2, "low training error"], llm)
    assert [r.earned for r in result] == [1, 1]
    assert result[1].feedback == "Nice start." and not result[1].estimated
    assert percent(result) == 67


def test_blank_short_answer_scores_zero_without_using_the_model():
    llm = FakeLLM()
    assert grade_exam([SHORT, SHORT], ["", None], llm)[0].earned == 0
    assert llm.calls == []


@pytest.mark.parametrize(
    "bad",
    [{"results": []}, {"results": [{"id": 1, "covered": [True]}]},
     {"results": [{"id": 1, "covered": ["yes", "no"]}]}, "not json"],
)
def test_bad_marking_falls_back_to_keywords(bad):
    answer = "The training error is low but the validation error is a lot higher"
    result = grade_exam([SHORT], [answer], FakeLLM(bad, bad))[0]
    assert result.estimated and result.earned == 2


def test_marking_without_any_model():
    results = grade_exam([MCQ, SHORT], [2, "I like turtles"], None)
    assert [r.earned for r in results] == [1, 0]


def test_keyword_match():
    assert mentions("it reduced the errors a lot", "reduces errors")
    assert not mentions("the model is large", "learning rate too small")
    assert not mentions("anything", "the of and")


def test_percent_of_nothing_is_zero():
    assert percent([]) == 0


def test_answer_count_must_match():
    with pytest.raises(ValueError):
        grade_exam([MCQ], [])


def test_topic_rows_keep_page_and_topic():
    rows = topic_rows([MCQ, SHORT], [Result(1, 1), Result(0.5, 2)])
    assert rows[1] == {"doc_id": "d", "topic": "T2", "page": 2, "earned": 0.5, "possible": 2}


def test_question_survives_saving():
    assert Question(**MCQ.to_dict()) == MCQ

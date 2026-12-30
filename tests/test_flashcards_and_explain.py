import csv
import io
import random

import pytest

from helpers import FakeLLM
from studypilot.errors import BadLLMOutputError
from studypilot.explain import explain
from studypilot.flashcards import (
    BOX_WAIT,
    DAY,
    after_early_review,
    after_review,
    card_level,
    due_cards,
    generate_flashcards,
    next_card,
    to_anki_csv,
)


def card(card_id, due_at=0, last_knew=None, box=1, reviews=0):
    return {"id": card_id, "due_at": due_at, "last_knew": last_knew, "box": box, "reviews": reviews,
            "front": f"F{card_id}", "back": "B", "topic": "Decision Trees", "page": 3, "doc_id": "d"}


# --- Spaced repetition ------------------------------------------------------------
def test_known_cards_wait_longer_each_time():
    box, waits = 1, []
    for _ in range(5):
        box, due = after_review(box, True, now=0)
        waits.append(due)
    assert waits == sorted(waits) and waits[0] == DAY
    assert box == 5  # stays in the last box


def test_missed_card_returns_to_the_first_box_and_comes_back_soon():
    assert after_review(5, False, now=100) == (1, 100 + BOX_WAIT[1])


def test_missed_cards_come_back_before_waiting_cards():
    cards = [card(1, due_at=10), card(2, due_at=50, last_knew=0)]
    assert [c["id"] for c in due_cards(cards, now=100)] == [2, 1]


def test_a_missed_card_is_not_shown_twice_in_a_row_if_others_are_due():
    now = 1000
    cards = [card(1, due_at=now + 60, last_knew=0), card(2, due_at=now)]
    assert next_card(cards, now)["id"] == 2


def test_missed_card_returns_early_when_it_is_the_only_one_left():
    cards = [card(1, due_at=1060, last_knew=0), card(2, due_at=9000, last_knew=1)]
    assert next_card(cards, 1000)["id"] == 1


def test_finished_for_today():
    assert next_card([card(1, due_at=5000, last_knew=1)], 1000) is None
    assert next_card([], 1000) is None


def test_whole_session_ends_and_missed_cards_repeat(database):
    """Play a session: miss card F1 twice, know everything else."""
    database.add_cards([{"doc_id": "d", "front": f"F{n}", "back": "B", "page": 1, "topic": "T"}
                        for n in range(1, 5)])
    now = database.cards(["d"])[0]["due_at"] + 1
    shown, misses = [], 2
    while (current := next_card(database.cards(["d"]), now)) and len(shown) < 50:
        shown.append(current["front"])
        knew = not (current["front"] == "F1" and misses > 0)
        misses -= not knew
        database.update_card(current["id"], *after_review(current["box"], knew, now), knew)
        now += 5
    assert shown.count("F1") == 3 and len(shown) == 6
    assert shown[0] == "F1" and shown[1] != "F1"


def test_levels():
    assert card_level(card(1)) == "new"
    assert card_level(card(1, box=2, reviews=1)) == "learning"
    assert card_level(card(1, box=4, reviews=3)) == "mastered"


# --- Generating ----------------------------------------------------------------------
def test_generated_cards_have_page_and_topic(retriever, document):
    llm = FakeLLM({"cards": [{"source": "S1", "front": "What is Gini?", "back": "Impurity [S1]"},
                             {"source": "S1", "front": "Old card", "back": "x"}]},
                  {"cards": [{"source": "S2", "front": "New one", "back": "y"}]})
    cards = generate_flashcards(llm, retriever.store.chunks, lambda d, p: document.topic_of(p), 2,
                                existing_fronts=["old card!"], rng=random.Random(3))
    assert [c["front"] for c in cards] == ["What is Gini?", "New one"]
    assert cards[0]["back"] == "Impurity"
    assert all(c["topic"] == document.topic_of(c["page"]) for c in cards)


# --- Anki --------------------------------------------------------------------------------
def test_anki_csv_can_be_read_back():
    tricky = card(1) | {"front": '#1: what is "x, y"?', "back": "line one\nline two, ünïcode"}
    text = to_anki_csv([tricky], lambda c: ("My Lecture 1", "p. 3"))
    header, body = text.split("#tags column:3\n")
    assert header.startswith("#separator:Comma\n")
    rows = list(csv.reader(io.StringIO(body)))
    assert rows == [[tricky["front"], tricky["back"] + "\n(My Lecture 1, p. 3)",
                     "StudyPilot::My_Lecture_1::Decision_Trees"]]
    assert not body.startswith("#")  # Anki would skip it as a comment


# --- Explain ---------------------------------------------------------------------------------
GOOD = {"title": "Gini", "explanation": "It is simple.", "analogy": "Like fruit.",
        "example_steps": ["one", "two"],
        "check_questions": [{"question": f"q{n}", "answer": f"a{n}"} for n in range(3)]}


def test_explanation_has_every_part_and_related_pages(retriever):
    result = explain(FakeLLM(GOOD), "A decision tree asks yes or no questions. Gini impurity measures how mixed a group is.",
                     retriever)
    assert len(result.check_questions) == 3
    assert result.related[0].page == 3


def test_step_numbers_are_not_shown_twice():
    steps = {"example_steps": ["Step 1: Start at 4.", "2. Take a step.", "3 - 2 = 1", "2.5 is left"]}
    result = explain(FakeLLM(GOOD | steps), "x")
    assert result.example_steps == ["Start at 4.", "Take a step.", "3 - 2 = 1", "2.5 is left"]


def test_explanation_works_without_any_document():
    llm = FakeLLM(GOOD)
    assert explain(llm, "Photosynthesis").related == []
    assert "<sources>" not in llm.calls[0]["messages"][0]["content"]


def test_unrelated_topic_does_not_point_to_random_pages(retriever):
    assert explain(FakeLLM(GOOD), "medieval castles", retriever).related == []


def test_too_few_check_questions_are_requested_again():
    llm = FakeLLM(GOOD | {"check_questions": GOOD["check_questions"][:2]}, GOOD)
    assert len(explain(llm, "x").check_questions) == 3
    with pytest.raises(BadLLMOutputError):
        explain(FakeLLM({"title": "only"}, {"title": "only"}), "x")


def test_blank_input_is_rejected():
    with pytest.raises(ValueError):
        explain(FakeLLM(), "   ")


def test_early_practice_does_not_speed_up_the_schedule():
    waiting = card(1, due_at=9000, box=3)
    assert after_early_review(waiting, True, now=100) == (3, 9000)
    assert after_early_review(waiting, False, now=100) == (1, 100 + BOX_WAIT[1])

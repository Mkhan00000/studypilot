import sqlite3
from contextlib import closing

import pytest

from helpers import make_pdf
from studypilot import config, demo
from studypilot.exam import Question
from studypilot.extraction import extract
from studypilot.progress import build_overview
from studypilot.scoring import Result, grade_exam, topic_rows
from studypilot.storage import Database


def take_exam(database, document, page, earned, possible=1.0):
    question = Question("mcq", document.id, page, document.topic_of(page), "Q?", "E", list("abcd"), 0)
    results = [Result(earned, possible)]
    exam_id = database.save_exam([document.id], "easy", [question.to_dict()])
    database.submit_exam(exam_id, [0], [r.to_dict() for r in results], topic_rows([question], results))
    return exam_id


def topic(overview, name):
    return next(t for t in overview.topics if t.topic == name)


def test_empty_dashboard(database, document):
    overview = build_overview(database, [document])
    assert overview.topics_covered == 0 and len(overview.topics) == 3
    assert overview.weak_areas == [] and overview.exam_scores == []
    assert len(overview.untested) == 3


def test_no_documents_at_all(database):
    assert build_overview(database, []).topics == []


def test_wrong_answers_create_a_weak_area_with_exact_pages(database, document):
    take_exam(database, document, page=3, earned=0)
    take_exam(database, document, page=1, earned=1)
    overview = build_overview(database, [document])
    assert [t.topic for t in overview.weak_areas] == ["Decision Trees"]
    weak = overview.weak_areas[0]
    assert weak.pages_to_revise == [3]
    assert weak.reason == "0 of 1 exam point"
    assert [score["percent"] for score in overview.exam_scores] == [0, 100]


def test_improvement_removes_a_weak_area(database, document):
    take_exam(database, document, page=3, earned=0)
    for _ in range(3):
        take_exam(database, document, page=3, earned=1)
    assert build_overview(database, [document]).weak_areas == []


def test_weakest_topic_comes_first(database, document):
    take_exam(database, document, page=1, earned=1, possible=2)
    take_exam(database, document, page=2, earned=0, possible=2)
    assert [t.topic for t in build_overview(database, [document]).weak_areas] == [
        "Overfitting", "Gradient Descent"]


def test_missed_flashcards_count_as_weakness(database, document):
    database.add_cards([{"doc_id": document.id, "front": f"F{n}", "back": "B", "page": 2,
                         "topic": "Overfitting"} for n in range(2)])
    first, second = database.cards([document.id])
    database.update_card(first["id"], 1, 0, knew=False)
    database.update_card(second["id"], 2, 0, knew=True)
    overview = build_overview(database, [document])
    assert topic(overview, "Overfitting").mastery == pytest.approx(0.5)
    assert overview.weak_areas[0].reason == "1 of 2 flashcards known"
    assert overview.cards == {"new": 0, "learning": 2, "mastered": 0}


def test_questions_and_explanations_mark_topics_as_covered(database, document):
    database.log_question("q", True, [(document.id, "Overfitting"), (document.id, "Overfitting")])
    database.log_question("unrelated", False, [])
    database.log_explanation("Trees", document.id, "Decision Trees")
    overview = build_overview(database, [document])
    assert (overview.questions_asked, overview.questions_answered) == (2, 1)
    assert overview.topics_covered == 2
    assert topic(overview, "Overfitting").questions_asked == 1


# --- Storage rules -----------------------------------------------------------------
def test_exam_cannot_be_submitted_twice(database, document):
    exam_id = take_exam(database, document, page=1, earned=1)
    assert not database.submit_exam(exam_id, [1], [Result(0, 1).to_dict()], [])
    assert database.get_exam(exam_id)["earned"] == 1


def test_unfinished_exam_can_be_resumed_or_discarded(database):
    exam_id = database.save_exam(["b", "a"], "hard", [{"q": 1}])
    assert database.open_exam(["a", "b"])["id"] == exam_id
    assert database.open_exam(["a"]) is None
    database.discard_exam(exam_id)
    assert database.open_exam(["a", "b"]) is None


def test_duplicate_cards_are_skipped(database):
    new = {"doc_id": "d", "front": "F", "back": "B", "page": 1, "topic": "T"}
    assert database.add_cards([new]) == 1
    assert database.add_cards([new, new | {"front": "G"}]) == 1


def test_forgetting_a_document_keeps_other_data(database, document):
    take_exam(database, document, page=1, earned=0)
    database.add_cards([{"doc_id": d, "front": "F", "back": "B", "page": 1, "topic": "T"}
                        for d in (document.id, "other")])
    database.forget_document(document.id)
    assert database.cards([document.id]) == [] and len(database.cards(["other"])) == 1
    assert build_overview(database, [document]).weak_areas == []
    assert len(database.finished_exams()) == 1


# --- Demo content ---------------------------------------------------------------------
@pytest.mark.parametrize("name", list(demo.SAMPLES))
def test_demo_bank_is_valid(library, database, name):
    document = demo.add_sample(library, database, name)
    questions = demo.demo_questions([document])
    cards = database.cards([document.id])
    assert questions and cards
    pages = {page.number: page.text for page in
             extract(name, (config.SAMPLE_DIR / name).read_bytes()).pages}
    assert all(item in pages for item in [q.page for q in questions] + [c["page"] for c in cards])
    for question in questions:
        if question.kind == "mcq":
            assert len(set(question.options)) == 4 and 0 <= question.correct < 4
        else:
            assert question.key_points and question.model_answer


def test_model_answers_score_full_marks_even_without_ai(library, database):
    documents = [demo.add_sample(library, database, name) for name in demo.SAMPLES]
    questions = demo.demo_questions(documents)
    answers = [q.correct if q.kind == "mcq" else q.model_answer for q in questions]
    assert all(result.is_full_marks for result in grade_exam(questions, answers))


def test_loading_a_sample_twice_adds_nothing(library, database):
    first = demo.add_sample(library, database, "Neural Networks Basics.pptx")
    count = len(database.cards([first.id]))
    demo.add_sample(library, database, "Neural Networks Basics.pptx")
    assert len(database.cards([first.id])) == count and len(library.list()) == 1


def exam_about(database, doc_id):
    question = Question(kind="mcq", question="Q?", topic="T", doc_id=doc_id, page=1, explanation="E",
                        options=["a", "b", "c", "d"], correct=0).to_dict()
    exam_id = database.save_exam([doc_id], "easy", [question])
    database.submit_exam(exam_id, [0], [{"earned": 1, "possible": 1}], [])


def test_choosing_one_file_hides_questions_and_exams_about_others(library, database, document):
    other = library.add("other.pdf", make_pdf(["Databases\nTables hold rows."]))
    database.log_question("cited", True, [(document.id, "Overfitting")], [document.id, other.id])
    database.log_question("nothing found", False, [], [other.id])
    exam_about(database, document.id)
    exam_about(database, other.id)
    exam_about(database, "deleted-file")
    one = build_overview(database, [document], everything=False)
    assert (one.questions_asked, len(one.exam_scores)) == (1, 1)
    both = build_overview(database, [document, other], everything=True)
    assert (both.questions_asked, len(both.exam_scores)) == (2, 3)


def test_a_database_from_version_1_still_opens(tmp_path):
    path = tmp_path / "old.db"
    with closing(sqlite3.connect(path)) as old, old:
        old.execute("CREATE TABLE questions (id INTEGER PRIMARY KEY, asked_at REAL NOT NULL, "
                    "question TEXT NOT NULL, found INTEGER NOT NULL)")
        old.execute("INSERT INTO questions VALUES (1, 0, 'old question', 1)")
    database = Database(path)
    database.log_question("new question", True, [], ["d"])
    assert [q["doc_ids"] for q in database.questions()] == [[], ["d"]]


def test_a_students_file_with_a_samples_name_is_not_the_sample(library):
    own = library.add("Machine Learning Foundations.pdf", make_pdf(["My notes\nSomething else."]))
    assert demo.demo_questions([own]) == []


def test_files_with_the_same_name_can_be_told_apart(library):
    names = [library.add("week 1.pdf", make_pdf([f"Version {n}\nSome text."])).name for n in range(3)]
    assert names == ["week 1.pdf", "week 1 (2).pdf", "week 1 (3).pdf"]

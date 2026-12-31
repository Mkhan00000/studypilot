"""The demo must work with no upload, no API key and no model download."""

import time

import numpy as np
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from helpers import FakeEmbedder
from studypilot import config, demo
from studypilot.arithmetic import wrong_sum
from studypilot.chunking import chunk_pages
from studypilot.extraction import extract
from studypilot.library import Library
from studypilot.progress import build_overview
from studypilot.storage import Database
from ui import state, tour


class NoModel:
    """Stands in for the search model, and fails if anything tries to load it."""

    def __init__(self):
        raise AssertionError("The demo must not need the search model")


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.setenv("STUDYPILOT_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(config, "load_environment", lambda: None)
    monkeypatch.setattr(state, "LocalEmbedder", NoModel)
    st.cache_resource.clear()
    yield tmp_path / "default"
    st.cache_resource.clear()


def start(page: str = "material") -> AppTest:
    app = AppTest.from_file(str(config.PROJECT_ROOT / "app.py"), default_timeout=30)
    app.query_params["demo"] = "1"
    app.run()
    if page != "material":
        app.switch_page(f"views/{page}.py").run()
    return check(app)


def check(app: AppTest) -> AppTest:
    assert not app.exception and not app.error, [e.value for e in [*app.exception, *app.error]]
    assert "No API key" not in words(app)
    return app


def click(app: AppTest, label: str) -> AppTest:
    next(b for b in app.button if b.label == label).click().run()
    return check(app)


def words(app: AppTest) -> str:
    return " ".join(str(e.value) for e in [*app.markdown, *app.info, *app.warning, *app.caption])


def labels(app: AppTest) -> list[str]:
    return [button.label for button in app.button]


# --- The whole tour ---------------------------------------------------------------------
def test_one_click_opens_the_demo_and_one_click_leaves_it(folder):
    app = AppTest.from_file(str(config.PROJECT_ROOT / "app.py"), default_timeout=30).run()
    click(app, "Try the demo")
    assert app.title[0].value == "Try StudyPilot with a sample lecture"
    assert not app.get("file_uploader")
    click(app, "Leave the demo")
    assert app.title[0].value == "Learn your lectures, not just read them"
    assert "demo" not in app.query_params


def test_the_next_button_visits_every_page(folder):
    app, seen = start(), []
    for _step in tour.STEPS:
        click(app, next(label for label in labels(app) if label.startswith("Next: ")))
        seen.append(app.title[0].value)
    assert seen == [title for _file, title, _hint in tour.STEPS]
    assert "Use your own lecture" in labels(app)


def test_every_suggested_question_is_answered(folder):
    app = start("ask")
    answers = demo.ready_answers(Library(folder / "demo" / "docs", FakeEmbedder()).list())
    assert len(answers) == 4
    for answer in answers:
        click(app, answer.question)
    shown = words(app)
    assert ":yellow-badge[p. 5]" in shown and "I could not find this in your material" in shown
    assert shown.count("Recorded earlier from the live app") == 4


def test_the_sample_exam_and_the_marked_exam(folder):
    app = start("exam")
    click(app, "See a marked exam")
    assert "Correct answer" in words(app) and "Revise these next" in words(app)
    click(app, "Take another exam")
    click(app, "Start the sample exam")
    app.main.radio[0].set_value(0).run()
    click(app, "Submit exam")
    click(app, "Submit anyway")
    assert "Correct answer" in words(app)


def test_flashcards_revision_and_dashboard_have_content(folder):
    app = start("flashcards")
    click(app, "Show answer")
    click(app, "I know it")
    assert "The big picture" in words(start("revise"))
    dashboard = start("dashboard")
    assert "Read again" in words(dashboard)


def test_every_topic_has_an_explanation(folder):
    app = start("explain")
    topics = app.selectbox(key="explain_choice").options
    assert len(topics) == 8
    for topic in topics:
        app.selectbox(key="explain_choice").set_value(topic).run()
        click(app, "Explain it")
        assert "Think of it like this" in words(app) and len(app.expander) == 3


# --- Kept apart from the visitor's own work ------------------------------------------------
def test_the_demo_never_touches_your_own_files(folder):
    mine = Library(folder / "docs", FakeEmbedder())
    own = Database(folder / "studypilot.db")
    start("dashboard")
    assert mine.list() == [] and own.finished_exams() == [] and own.questions() == []
    assert len(Database(folder / "demo" / "studypilot.db").finished_exams()) == 3


def test_a_refresh_keeps_the_demo_and_a_new_start_resets_it(folder):
    click(start("ask"), "When is accuracy misleading?")
    database = Database(folder / "demo" / "studypilot.db")
    start("ask")
    assert len(database.questions()) == 1
    app = AppTest.from_file(str(config.PROJECT_ROOT / "app.py"), default_timeout=30).run()
    click(app, "Try the demo")
    assert Database(folder / "demo" / "studypilot.db").questions() == []


def test_an_interrupted_start_is_repaired(folder):
    start()
    (folder / "demo" / "ready").unlink()
    app = start("dashboard")
    assert "Read again" in words(app)
    assert len(Database(folder / "demo" / "studypilot.db").finished_exams()) == 3


def test_visitors_of_a_public_site_get_their_own_demo(folder, tmp_path, monkeypatch):
    monkeypatch.setenv("STUDYPILOT_MULTIUSER", "1")
    click(start("ask"), "When is accuracy misleading?")
    start("ask")
    demos = list((tmp_path / "spaces").glob("*/demo/studypilot.db"))
    assert sorted(len(Database(path).questions()) for path in demos) == [0, 1]


# --- The content ----------------------------------------------------------------------------
@pytest.fixture
def prepared(tmp_path):
    demo.open_demo(tmp_path, FakeEmbedder())
    return Library(tmp_path / "docs", FakeEmbedder()).list(), Database(tmp_path / "studypilot.db")


def test_example_progress_rises_and_leaves_something_to_revise(prepared):
    documents, database = prepared
    overview = build_overview(database, documents)
    scores = [score["percent"] for score in overview.exam_scores]
    assert scores == sorted(scores) and scores[0] < 50 < scores[-1] < 90
    assert all(score["at"] < time.time() for score in overview.exam_scores)
    assert 1 <= len(overview.weak_areas) <= 5
    assert all(overview.cards.values())  # new, learning and mastered


def test_recorded_texts_point_to_real_pages(prepared):
    documents, _database = prepared
    pages = {page.number: page.text for page in extract(
        demo.DEMO_SAMPLE, (config.SAMPLE_DIR / demo.DEMO_SAMPLE).read_bytes()).pages}
    answers, explanations = demo.ready_answers(documents), demo.ready_explanations(documents)
    citations = [c for a in answers for c in a.citations + a.closest]
    citations += [c for e in explanations.values() for c in e.related]
    assert citations and set(explanations) == {topic.name for topic in documents[0].topics}
    for citation in citations:
        assert citation.doc_id == documents[0].id
        words = citation.snippet.split()[:12]  # chunks and pages break their lines differently
        assert " ".join(words) in " ".join(pages[citation.page].split())


def test_recorded_sums_are_right():
    texts = [str(value) for saved in demo._recorded()["explanations"].values()
             for value in [saved["explanation"], *saved["example_steps"],
                           *(answer for _question, answer in saved["check_questions"])]]
    assert [wrong_sum(text) for text in texts if wrong_sum(text)] == []


def sample_texts() -> list[str]:
    return [chunk.text_for_embedding() for name in demo.SAMPLES for chunk in chunk_pages(
        extract(name, (config.SAMPLE_DIR / name).read_bytes()).pages, "")]


def test_saved_vectors_cover_both_samples():
    """If this fails, the samples or the chunking changed: run scripts/record_demo.py."""
    texts = sample_texts()
    assert demo.saved_vectors(texts).shape == (len(texts), 384)
    assert demo.saved_vectors([*texts, "something new"]) is None


@pytest.mark.model
def test_saved_vectors_equal_the_real_model():
    from studypilot.embeddings import LocalEmbedder

    texts = sample_texts()
    same = np.sum(demo.saved_vectors(texts) * LocalEmbedder().embed_documents(texts), axis=1)
    assert same.min() > 0.999

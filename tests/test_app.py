"""Open every page the way a browser would, and check that nothing crashes.

Streamlit's AppTest runs the real app without a browser. The embedding model and the
language model are replaced with fakes, so these tests are fast and need no key.
"""

from types import SimpleNamespace

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from helpers import FakeEmbedder, FakeLLM, make_pdf
from studypilot import config, demo
from studypilot.errors import InvalidKeyError, RateLimitedError
from studypilot.library import Library
from studypilot.storage import Database
from ui import state

PAGES = ["material", "ask", "exam", "flashcards", "revise", "explain", "dashboard"]
SAMPLE = "Machine Learning Foundations.pdf"


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.setenv("STUDYPILOT_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(config, "load_environment", lambda: None)  # ignore a real .env file
    monkeypatch.setattr(state, "LocalEmbedder", FakeEmbedder)
    monkeypatch.setattr(demo, "saved_vectors", lambda texts: None)  # they fit the real model only
    st.cache_resource.clear()
    yield tmp_path / "default"
    st.cache_resource.clear()


@pytest.fixture
def sample(workspace):
    """The sample lecture, opened, with its ready-made cards."""
    library = Library(workspace / "docs", FakeEmbedder())
    return demo.add_sample(library, Database(workspace / "studypilot.db"), SAMPLE)


def use_llm(monkeypatch, *replies) -> FakeLLM:
    llm = FakeLLM(*replies)
    monkeypatch.setattr(state, "llm", lambda: llm)
    return llm


def open_page(name: str) -> AppTest:
    app = AppTest.from_file(str(config.PROJECT_ROOT / "app.py"), default_timeout=30).run()
    if name != "material":
        app.switch_page(f"views/{name}.py").run()
    assert not app.exception and not app.error, [e.value for e in [*app.exception, *app.error]]
    return app


def button(app: AppTest, label: str):
    return next(b for b in app.button if b.label == label)


def words(app: AppTest) -> str:
    return " ".join(str(e.value) for e in [*app.markdown, *app.info, *app.warning, *app.caption])


@pytest.mark.parametrize("name", PAGES)
def test_empty_app(workspace, name):
    app = open_page(name)
    assert app.title[0].value


@pytest.mark.parametrize("name", PAGES)
def test_every_page_works_without_a_key(sample, name):
    app = open_page(name)
    if name in ("ask", "exam", "flashcards", "explain"):
        assert "No API key found" in " ".join(info.value for info in app.info)


def test_search_works_without_a_key(sample):
    app = open_page("ask")
    app.chat_input[0].set_value("what is gradient descent").run()
    assert not app.error and "These parts match best" in words(app)


def test_answer_shows_page_badges(sample, monkeypatch):
    use_llm(monkeypatch, "It takes small steps downhill [S1].")
    app = open_page("ask")
    app.chat_input[0].set_value("what is gradient descent").run()
    assert "small steps downhill" in words(app) and ":yellow-badge[p. " in words(app)


def test_sample_exam_hides_answers_until_submitted(sample):
    app = open_page("exam")
    button(app, "Use the ready-made sample exam").click().run()
    explanation = demo.demo_questions([sample])[0].explanation[:40]
    assert explanation not in words(app) and "Correct answer" not in words(app)

    for choice in app.main.radio:
        choice.set_value(0)
    for box in app.text_area:
        box.set_value("The training error is low but the validation error is much higher")
    app.run()
    button(app, "Submit exam").click().run()
    assert not app.error and explanation in words(app) and "Correct answer" in words(app)
    assert [b.proto.label for b in app.get("download_button")] == ["Download as PDF"]

    dashboard = open_page("dashboard")
    assert any(b.label == "Explain it simply" for b in dashboard.button)  # a weak area


def test_ai_exam_from_start_to_finish(sample, monkeypatch):
    question = {"source": "S1", "question": "Q?", "options": ["w", "x", "y", "z"],
                "answer": "y", "explanation": "Because y."}
    short = {"source": "S1", "question": "Why?", "model_answer": "It is.",
             "key_points": ["one idea"], "explanation": "So."}
    marks = {"results": [{"id": 1, "feedback": "Well done.", "points": [
        {"point": "one idea", "evidence": "one idea", "covered": True}]}]}
    use_llm(monkeypatch, {"questions": [question]}, {"questions": [short]}, marks)
    app = open_page("exam")
    app.slider(key="exam_mcq").set_value(1)
    app.slider(key="exam_short").set_value(1).run()
    button(app, "Create exam").click().run()
    app.text_area[0].set_value("one idea")
    app.main.radio[0].set_value(0).run()
    button(app, "Submit exam").click().run()
    assert not app.error and "Well done" not in words(app) and "Because y" in words(app)


def test_make_and_study_flashcards(sample, monkeypatch):
    cards = [{"source": f"S{n}", "front": f"New front {n}", "back": "Back"} for n in range(1, 6)]
    use_llm(monkeypatch, {"cards": cards})
    app = open_page("flashcards")
    app.slider[0].set_value(5).run()
    button(app, "Make flashcards").click().run()
    assert not app.error and "New front 5" in words(app)
    button(app, "Show answer").click().run()
    button(app, "I know it").click().run()
    assert not app.error


def test_explanation_page(sample, monkeypatch):
    use_llm(monkeypatch, {
        "title": "Learning rate", "explanation": "It is a step size.", "analogy": "Like walking.",
        "example_steps": ["one", "two"],
        "check_questions": [{"question": f"Q{n}", "answer": "A"} for n in range(3)]})
    app = open_page("explain")
    app.text_area[0].set_value("learning rate in gradient descent").run()
    button(app, "Explain it").click().run()
    assert not app.error and "Like walking" in words(app) and len(app.expander) == 3


def test_ai_failure_is_a_message_not_a_crash(sample, monkeypatch):
    use_llm(monkeypatch, "nonsense", "nonsense")
    app = open_page("explain")
    app.text_area[0].set_value("learning rate").run()
    button(app, "Explain it").click().run()
    assert not app.exception and "expected format" in app.error[0].value


def test_past_exam_survives_deleting_its_file(sample, workspace):
    app = open_page("exam")
    button(app, "Use the ready-made sample exam").click().run()
    for box in app.text_area:
        box.set_value("no idea")
    for choice in app.main.radio:
        choice.set_value(0)
    app.run()
    button(app, "Submit exam").click().run()

    library = Library(workspace / "docs", FakeEmbedder())
    library.delete(sample.id)
    Database(workspace / "studypilot.db").forget_document(sample.id)
    library.add("other.pdf", make_pdf(["Databases\nA primary key identifies each row."]))
    app = open_page("exam")
    button(app, "See answers").click().run()
    assert not app.error and "Correct answer" in words(app)


def test_public_site_gives_each_visitor_a_private_space(workspace, monkeypatch):
    monkeypatch.setenv("STUDYPILOT_MULTIUSER", "1")
    first, second = open_page("material"), open_page("material")
    spaces = [app.session_state["space"] for app in (first, second)]
    assert spaces[0] != spaces[1] and all(len(space) >= 16 for space in spaces)
    assert "do not upload private files" in words(first)
    assert "public demo" not in words(open_private_page(monkeypatch))


def open_private_page(monkeypatch) -> AppTest:
    monkeypatch.delenv("STUDYPILOT_MULTIUSER")
    return open_page("material")


def test_public_site_does_not_mention_the_env_file(workspace, monkeypatch):
    monkeypatch.setenv("STUDYPILOT_MULTIUSER", "1")
    notice = open_page("explain").info[0].value
    assert "No API key found" in notice and "env" not in notice


@pytest.mark.parametrize("key_works", [True, False])
def test_pasting_a_key_in_the_sidebar(sample, monkeypatch, key_works):
    class Service:
        def __init__(self, settings):
            assert settings.api_key == "test-key"

        def chat(self, *args, **options):
            if not key_works:
                raise InvalidKeyError("Groq rejected the API key.")
            return "ready"

    monkeypatch.setattr(state, "OpenAICompatibleLLM", Service)
    app = open_page("material")
    app.sidebar.text_input[0].set_value("test-key").run()
    button(app, "Connect").click().run()
    if key_works:
        assert not app.error and "llm_key" in app.session_state
        button(app, "Disconnect").click().run()
    else:
        assert "rejected" in app.error[0].value
    assert "llm_key" not in app.session_state


def test_exam_answers_survive_a_refresh(sample):
    app = open_page("exam")
    button(app, "Use the ready-made sample exam").click().run()
    app.main.radio[0].set_value(2)
    app.text_area[0].set_value("my draft").run()
    refreshed = open_page("exam")  # a refresh is a brand-new session
    assert refreshed.main.radio[0].value == 2 and refreshed.text_area[0].value == "my draft"


def test_unfinished_exam_can_be_found_after_adding_a_file(sample, workspace):
    app = open_page("exam")
    button(app, "Use the ready-made sample exam").click().run()
    app.main.radio[0].set_value(2).run()
    Library(workspace / "docs", FakeEmbedder()).add("other.pdf", make_pdf(["Databases\nTables hold rows."]))
    app = open_page("exam")
    assert "1 of 7 answered" in words(app)
    button(app, "Continue").click().run()
    assert app.main.radio[0].value == 2
    button(app, "Finish later").click().run()
    assert any(b.label == "Continue" for b in app.button)


def test_discarding_an_exam_asks_first(sample, workspace):
    app = open_page("exam")
    button(app, "Use the ready-made sample exam").click().run()
    button(app, "Discard exam").click().run()
    database = Database(workspace / "studypilot.db")
    assert len(database.unfinished_exams()) == 1
    button(app, "Discard it").click().run()
    assert database.unfinished_exams() == [] and not app.exception


def test_chat_survives_a_refresh_until_it_is_cleared(sample, monkeypatch):
    use_llm(monkeypatch, "It takes small steps downhill [S1].")
    app = open_page("ask")
    app.chat_input[0].set_value("what is gradient descent").run()
    app = open_page("ask")
    assert "small steps downhill" in words(app) and ":yellow-badge[p. " in words(app)
    button(app, "Start a new conversation").click().run()
    assert "small steps downhill" not in words(app)


def test_a_failed_question_can_be_tried_again(sample, monkeypatch):
    use_llm(monkeypatch, RateLimitedError("Wait a minute."), RateLimitedError("Wait a minute."),
            "It takes small steps [S1].")
    app = open_page("ask")
    app.chat_input[0].set_value("what is gradient descent").run()
    assert "Wait a minute" in app.error[0].value
    button(app, "Try again").click().run()  # fails once more
    assert "Wait a minute" in app.error[0].value
    button(app, "Try again").click().run()
    assert not app.error and "small steps" in words(app)
    assert not any(b.label == "Try again" for b in app.button)


def test_a_wrong_new_key_does_not_remove_the_working_one(sample, monkeypatch):
    class Service:
        def __init__(self, settings):
            self.key = settings.api_key

        def chat(self, *args, **options):
            if self.key != "good-key":
                raise InvalidKeyError("Groq rejected the API key.")
            return "ready"

    monkeypatch.setattr(state, "OpenAICompatibleLLM", Service)
    app = open_page("material")
    for key in ("good-key", "wrong-key"):
        app.sidebar.text_input[0].set_value(key).run()
        button(app, "Connect").click().run()
    assert "rejected" in app.error[0].value and app.session_state["llm_key"] == "good-key"
    assert "are sent to Groq" in words(app)


def test_explain_uses_the_last_thing_the_student_chose(sample):
    app = open_page("explain")
    app.text_area[0].set_value("something old").run()
    topic = app.main.selectbox[0].options[0]
    app.main.selectbox[0].set_value(topic).run()
    assert app.text_area[0].value == "" and app.main.selectbox[0].value == topic
    app.text_area[0].set_value("something new").run()
    assert app.main.selectbox[0].value is None and not app.exception


@pytest.mark.parametrize("zone, hour", [("Asia/Karachi", 5), ("Asia/Tokyo", 9), ("UTC", 0)])
def test_times_follow_the_visitors_clock(monkeypatch, zone, hour):
    monkeypatch.setattr(state.st, "context", SimpleNamespace(timezone=zone))
    assert state.local_time(0).hour == hour


@pytest.mark.parametrize("zone", [None, "", "Not/AZone", "../secret"])
def test_an_unknown_time_zone_falls_back_to_the_server_clock(monkeypatch, zone):
    monkeypatch.setattr(state.st, "context", SimpleNamespace(timezone=zone))
    assert state.local_time(86_400).year == 1970


UNTITLED = ["this first page explains how plants make sugar from light and water in their leaves today, slowly.",
            "it continues with how cells divide and copy their long strands of genetic code each time, exactly.",
            "finally it covers how animals pass on traits to their young over many generations of life, always."]


def test_rough_topics_can_be_improved_after_connecting_an_ai(workspace, monkeypatch):
    document = Library(workspace / "docs", FakeEmbedder()).add("notes.pdf", make_pdf(UNTITLED))
    assert document.rough_topics
    database = Database(workspace / "studypilot.db")
    database.add_cards([{"doc_id": document.id, "front": "F", "back": "B", "page": 2,
                         "topic": document.topic_of(2)}])
    assert button(open_page("material"), "Improve the topics").disabled
    use_llm(monkeypatch, {"topics": [{"name": "Photosynthesis", "pages": [1]},
                                     {"name": "Cell Division", "pages": [2]},
                                     {"name": "Heredity", "pages": [3]}]})
    app = open_page("material")
    button(app, "Improve the topics").click().run()
    assert not app.error and "Cell Division" in words(app)
    assert not any(b.label == "Improve the topics" for b in app.button)
    assert database.cards([document.id])[0]["topic"] == "Cell Division"


def test_the_last_flashcard_answer_can_be_undone(sample, workspace):
    database = Database(workspace / "studypilot.db")
    before = database.cards([sample.id])
    app = open_page("flashcards")
    button(app, "Show answer").click().run()
    button(app, "I know it").click().run()
    assert database.cards([sample.id]) != before
    button(app, "Undo last answer").click().run()
    assert database.cards([sample.id]) == before and not app.exception
    assert not any(b.label == "Undo last answer" for b in app.button)


def test_deleting_a_file_leaves_nothing_behind(sample, workspace, monkeypatch):
    use_llm(monkeypatch, "It takes small steps downhill [S1].")
    app = open_page("ask")
    app.chat_input[0].set_value("what is gradient descent").run()
    app.switch_page("views/material.py").run()
    first_load = state._retriever(str(workspace / "docs"), (sample.id,))
    button(app, "Delete").click().run()
    next(b for b in app.button if b.label == "Delete" and b.proto.type == "primary").click().run()
    assert not app.exception and not (workspace / "docs" / sample.id).exists()
    database = Database(workspace / "studypilot.db")
    assert database.rows("SELECT * FROM chat") == database.rows("SELECT * FROM cards") == []
    demo.add_sample(Library(workspace / "docs", FakeEmbedder()), database, SAMPLE)
    assert state._retriever(str(workspace / "docs"), (sample.id,)) is not first_load


def test_only_the_owners_key_is_rationed_on_a_public_site(workspace, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "owner-key")
    kinds = []
    real = state.llm
    monkeypatch.setattr(state, "llm", lambda: kinds.append(type(real()).__name__) or real())
    open_page("ask")
    monkeypatch.setenv("STUDYPILOT_MULTIUSER", "1")
    demo_visitor = AppTest.from_file(str(config.PROJECT_ROOT / "app.py"), default_timeout=30).run()
    demo_visitor.switch_page("views/explain.py").run()
    own_key = AppTest.from_file(str(config.PROJECT_ROOT / "app.py"), default_timeout=30)
    own_key.session_state["llm_provider"], own_key.session_state["llm_key"] = "groq", "own-key"
    own_key.run().switch_page("views/explain.py").run()
    assert set(kinds) == {"OpenAICompatibleLLM", "SharedLLM"}
    assert kinds[-1] == "OpenAICompatibleLLM"


def test_the_sample_has_a_ready_made_revision_page(sample):
    app = open_page("revise")
    assert "The big picture" in words(app) and "Learning rate" in words(app)
    assert len(app.expander) == 3 and len(app.get("download_button")) == 1


def test_making_a_revision_page(workspace, monkeypatch):
    Library(workspace / "docs", FakeEmbedder()).add(
        "own.pdf", make_pdf(["Databases\nA primary key identifies each row.", "Joins\nA join links tables."]))
    assert button(open_page("revise"), "Make my revision page").disabled  # no AI model yet
    use_llm(monkeypatch,
            {"points": [{"source": "S1", "term": "Primary key", "fact": "Identifies each row."},
                        {"source": "S2", "term": "Join", "fact": "Links tables."}]},
            {"big_picture": "Tables are linked by keys.", "questions": [
                {"fact": 1, "question": f"Q{n}?", "answer": "A"} for n in range(3)]})
    app = open_page("revise")
    button(app, "Make my revision page").click().run()
    assert not app.error and "Tables are linked by keys" in words(app) and "Links tables" in words(app)
    assert "Links tables" in words(open_page("revise"))  # saved, so it is made only once


def test_flashcard_keyboard_shortcuts(sample):
    def shortcuts(app):
        return {b.label: b.proto.shortcut for b in app.button if b.proto.shortcut}

    app = open_page("flashcards")
    assert shortcuts(app) == {"Show answer": "space"}
    button(app, "Show answer").click().run()
    assert shortcuts(app) == {"I don't know it": "left", "I know it": "right", "Show question": "space"}
    button(app, "Show question").click().run()
    assert shortcuts(app) == {"Show answer": "space"}  # flipped back, nothing recorded
    button(app, "Show answer").click().run()
    button(app, "I know it").click().run()
    assert shortcuts(app) == {"Show answer": "space", "Undo last answer": "u"}

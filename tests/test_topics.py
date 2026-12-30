from helpers import FakeLLM
from studypilot import config
from studypilot.errors import RateLimitedError
from studypilot.extraction import Page, extract
from studypilot.topics import Topic, find_topics, topic_for_page, topics_from_headings


def test_headings_become_topics_and_continuations_merge():
    pages = [
        Page(1, "Gradient Descent\ntext"),
        Page(2, "Gradient Descent (cont.)\ntext"),
        Page(3, "Summary\ntext"),
        Page(4, "2.1 Overfitting\ntext"),
    ]
    assert topics_from_headings(pages) == [
        Topic("Gradient Descent", [1, 2, 3]), Topic("Overfitting", [4])]


def test_untitled_document_gets_one_general_topic():
    pages = [Page(n, "word " * 40) for n in (1, 2)]
    assert topics_from_headings(pages) == [Topic("General", [1, 2])]


def test_topic_lookup_handles_gaps():
    topics = [Topic("A", [2, 3]), Topic("B", [6])]
    assert [topic_for_page(topics, n) for n in (1, 2, 5, 6, 9)] == ["A", "A", "A", "B", "B"]
    assert topic_for_page([], 1) == "General"


def test_good_headings_do_not_use_the_model():
    path = config.SAMPLE_DIR / "Machine Learning Foundations.pdf"
    llm = FakeLLM()
    topics = find_topics(extract(path.name, path.read_bytes()).pages, llm)
    assert len(topics) == 8 and llm.calls == []


def test_model_groups_pages_when_headings_are_poor():
    pages = [Page(n, "word " * 40) for n in range(1, 6)]
    llm = FakeLLM({"topics": [{"name": "Intro", "pages": [1, 99]}, {"name": "Trees", "pages": [3, 4]}]})
    # Page 99 does not exist; pages 2 and 5 were forgotten by the model.
    assert find_topics(pages, llm) == [Topic("Intro", [1, 2]), Topic("Trees", [3, 4, 5])]


def test_upload_survives_a_failing_model():
    pages = [Page(n, "word " * 40) for n in range(1, 6)]
    assert find_topics(pages, FakeLLM(RateLimitedError("later")))[0].name == "General"

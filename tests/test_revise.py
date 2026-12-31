import pytest

from helpers import FakeLLM
from studypilot import config, demo
from studypilot.chunking import Chunk, chunk_pages
from studypilot.errors import BadLLMOutputError, RateLimitedError
from studypilot.extraction import extract
from studypilot.revise import (
    MAX_ANSWER_WORDS,
    MAX_FACT_WORDS,
    MAX_PARTS,
    MAX_POINTS,
    PART_WORDS,
    Point,
    QuickQuestion,
    RevisionSheet,
    fair_share,
    forgotten_topics,
    make_sheet,
    split_into_parts,
)
from studypilot.sheet_pdf import sheet_to_pdf
from studypilot.topics import MAX_TOPICS


def lecture(pages: int, words: int = 100) -> list[Chunk]:
    """Every page contains the words of `facts`, because a fact its page does not support is refused."""
    start = "Fact about source".split()
    return [Chunk(f"d-{n}", "d", n, "", " ".join((start + [f"word{n}"] * words)[:words]))
            for n in range(1, pages + 1)]


def facts(*sources, prefix="Fact"):
    return {"points": [{"source": f"S{s}", "term": f"{prefix} {s}", "fact": f"{prefix} about source {s}."}
                       for s in sources]}


def one_topic(page):
    return "Everything"


def topic_per_page(page):
    return f"Topic {page}"


def finish(*numbers):
    return {"big_picture": "It all fits.", "questions": [
        {"fact": n, "question": "Question?", "answer": "Answer."} for n in numbers]}


FINISH = finish(1, 2, 3)


def test_pages_come_from_the_source_and_not_from_the_model():
    sheet = make_sheet(FakeLLM(facts(2, 4, 5), FINISH), lecture(5), one_topic)
    assert [point.page for point in sheet.points] == [2, 4, 5]
    assert [question.page for question in sheet.questions] == [2, 4, 5]
    assert sheet.missing == [] and sheet.big_picture == "It all fits."


def test_forgotten_topics_are_asked_for_again():
    llm = FakeLLM(facts(1, 3), facts(1, 2, prefix="Second try"), FINISH)
    sheet = make_sheet(llm, lecture(4), topic_per_page)
    assert [point.page for point in sheet.points] == [1, 2, 3, 4] and sheet.missing == []
    second_request = llm.calls[1]["messages"][0]["content"]
    assert "word2" in second_request and "word4" in second_request and "word1 " not in second_request


def test_topics_that_are_still_missing_are_named():
    llm = FakeLLM(facts(1, 3), facts(1, prefix="Second try"), FINISH)
    assert make_sheet(llm, lecture(4), topic_per_page).missing == ["Topic 4"]
    llm = FakeLLM(facts(1, 3), RateLimitedError("wait"), finish(1, 2, 2))
    assert make_sheet(llm, lecture(4), topic_per_page).missing == ["Topic 2", "Topic 4"]


def test_a_title_slide_needs_no_fact():
    title = Chunk("d-0", "d", 9, "", "Neural networks")
    assert make_sheet(FakeLLM(facts(1, 2), finish(1, 2, 2)), [*lecture(2), title], topic_per_page).missing == []


def test_every_topic_gets_space_before_any_topic_gets_more():
    points = [Point(f"T{n}", "F", page) for n, page in enumerate([1] * 10 + [2] * 3 + [3])]
    kept = [point.page for point in fair_share(points, 6, topic_per_page)]
    assert kept == [1, 1, 1, 2, 2, 3]


def test_every_part_of_a_long_lecture_is_read():
    chunks = lecture(30)
    parts = split_into_parts(chunks)
    assert 1 < len(parts) <= MAX_PARTS
    assert [chunk.page for part in parts for chunk in part] == list(range(1, 31))
    assert all(sum(len(c.text.split()) for c in part) <= PART_WORDS for part in parts)


def test_a_very_long_lecture_is_sampled_evenly():
    llm = FakeLLM(*[facts(1, 2, prefix=f"Part {n}") for n in range(MAX_PARTS)], FINISH)
    sheet = make_sheet(llm, lecture(400), one_topic)
    assert len(llm.calls) == MAX_PARTS + 1
    assert sheet.points[0].page == 1 and sheet.points[-1].page > 300


def test_it_never_grows_beyond_one_page_of_points():
    many = {"points": [{"source": "S1", "term": f"T{n}", "fact": "A fact."} for n in range(60)]}
    assert len(make_sheet(FakeLLM(many, FINISH), lecture(3), one_topic).points) == MAX_POINTS


def test_long_and_repeated_facts_are_dropped():
    reply = facts(1)
    reply["points"] += [{"source": "S2", "term": "Long", "fact": "word " * (MAX_FACT_WORDS + 1)},
                        {"source": "S3", "term": "fact 1", "fact": "The fact about the source again."},
                        {"source": "S9", "term": "Invented", "fact": "No such source."}]
    assert len(make_sheet(FakeLLM(reply, finish(1, 1, 1)), lecture(3), one_topic).points) == 1


def test_one_bad_part_does_not_lose_the_rest():
    sheet = make_sheet(FakeLLM("nonsense", "nonsense", facts(1, prefix="Good"), finish(1, 1, 1)), lecture(20), one_topic)
    assert len(sheet.points) == 1 and sheet.points[0].page > 1


def test_reaching_the_free_limit_keeps_what_was_made():
    sheet = make_sheet(FakeLLM(facts(1, 2, 3), RateLimitedError("wait"), RateLimitedError("wait")), lecture(20), one_topic)
    assert len(sheet.points) == 3 and sheet.big_picture == "" and sheet.questions == []


def test_total_failure_is_a_clear_error():
    with pytest.raises(BadLLMOutputError):
        make_sheet(FakeLLM("nonsense", "nonsense"), lecture(2), one_topic)
    with pytest.raises(BadLLMOutputError, match="no text"):
        make_sheet(FakeLLM(), [], one_topic)


def test_saved_and_loaded_unchanged(database):
    sheet = RevisionSheet("Big", [Point("T", "F", 1)], [QuickQuestion("Q", "A", 1)], ["Topic 2"])
    database.save_revision_sheet("d", sheet.to_dict())
    assert RevisionSheet.from_dict(database.revision_sheet("d")) == sheet
    database.forget_document("d")
    assert database.revision_sheet("d") is None


@pytest.mark.parametrize("name", list(demo.SAMPLES))
def test_ready_made_sheets_are_valid_and_print_on_one_page(library, database, name):
    document = demo.add_sample(library, database, name)
    sheet = demo.ready_sheet(document)
    assert len(sheet.points) <= MAX_POINTS and len(sheet.questions) == 3
    assert all(len(point.fact.split()) <= MAX_FACT_WORDS for point in sheet.points)
    assert {item.page for item in [*sheet.points, *sheet.questions]} <= set(range(1, document.total_pages + 1))
    chunks = library.store([document.id]).chunks
    opening_and_closing = {"Neural Networks: The Basics", "Summary"}  # slides that teach nothing new
    assert set(forgotten_topics(chunks, sheet.points, document.topic_of)) <= opening_and_closing
    pdf = extract("a.pdf", sheet_to_pdf(document.short_name, sheet, document.topic_of, document.page_label))
    assert pdf.total_pages == 1 and sheet.points[-1].term in pdf.pages[0].text


def test_the_fullest_sheet_still_prints_on_one_page():
    points = [Point("A term of four", "bigger " * MAX_FACT_WORDS, n) for n in range(MAX_POINTS)]
    questions = [QuickQuestion("answer " * MAX_ANSWER_WORDS, "answer " * MAX_ANSWER_WORDS, 1)] * 3
    sheet = RevisionSheet("picture " * 45, points, questions, ["Missing topic"] * 3)
    pdf = sheet_to_pdf("Name", sheet, lambda page: f"Topic {page % MAX_TOPICS}", lambda page: f"p. {page}")
    assert extract("a.pdf", pdf).total_pages == 1


def test_a_copied_placeholder_is_not_a_fact():
    copied = {"points": [{"source": "S1", "term": "...", "fact": "..."}]}
    sheet = make_sheet(FakeLLM(copied, facts(1, 2), finish(1, 2, 2)), lecture(2), one_topic)
    assert [point.term for point in sheet.points] == ["Fact 1", "Fact 2"]


def test_a_fact_its_page_does_not_contain_is_refused():
    """Seen live: asked for a fact from the summary slide, the model wrote one from memory."""
    name = "Neural Networks Basics.pptx"
    pages = extract(name, (config.SAMPLE_DIR / name).read_bytes()).pages
    dropout, summary = [chunk for chunk in chunk_pages(pages, "d") if chunk.page in (9, 10)]
    good = {"source": "S1", "term": "Dropout rate", "fact": "Typical rate during training is 0.2 to 0.5."}
    invented = {"source": "S2", "term": "Training vs inference dropout",
                "fact": "Dropout is active only during training; all neurons are used at prediction time."}
    again = {"points": [invented | {"source": "S1"}]}  # now the summary slide is the only source
    llm = FakeLLM({"points": [good, invented]}, again, again, finish(1, 1, 1))
    sheet = make_sheet(llm, [dropout, summary], topic_per_page)
    assert [point.term for point in sheet.points] == ["Dropout rate"] and sheet.missing == ["Topic 10"]


def test_a_wrong_source_number_is_corrected():
    pages = [Chunk("d-1", "d", 5, "Regularisation", "L1 regularisation adds the sum of the absolute "
                   "weights and can push some weights to exactly zero, so it selects features."),
             Chunk("d-2", "d", 6, "Logistic regression", "The sigmoid turns a weighted sum into a probability.")]
    wrong = {"points": [
        {"source": "S2", "term": "L1 regularisation", "fact": "Adds the absolute weights and pushes some to zero."},
        {"source": "S1", "term": "Shrinking", "fact": "A penalty keeps the weights small and near zero."}]}  # unclear: kept
    sheet = make_sheet(FakeLLM(wrong, finish(1, 2, 2)), pages, one_topic)
    assert [(point.term, point.page) for point in sheet.points] == [("L1 regularisation", 5), ("Shrinking", 5)]

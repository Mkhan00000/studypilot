import pytest

from helpers import FakeLLM
from studypilot import demo
from studypilot.chunking import Chunk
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
    make_sheet,
    split_into_parts,
)
from studypilot.sheet_pdf import sheet_to_pdf
from studypilot.topics import MAX_TOPICS


def lecture(pages: int, words: int = 100) -> list[Chunk]:
    return [Chunk(f"d-{n}", "d", n, "", " ".join([f"word{n}"] * words)) for n in range(1, pages + 1)]


def facts(*sources, prefix="Fact"):
    return {"points": [{"source": f"S{s}", "term": f"Term {s}", "fact": f"{prefix} about source {s}."}
                       for s in sources]}


def finish(*numbers):
    return {"big_picture": "It all fits.", "questions": [
        {"fact": n, "question": "Question?", "answer": "Answer."} for n in numbers]}


FINISH = finish(1, 2, 3)


def test_pages_come_from_the_source_and_not_from_the_model():
    sheet = make_sheet(FakeLLM(facts(2, 4, 5), FINISH), lecture(5))
    assert [point.page for point in sheet.points] == [2, 4, 5]
    assert [question.page for question in sheet.questions] == [2, 4, 5]
    assert sheet.pages_read == [1, 2, 3, 4, 5] and sheet.big_picture == "It all fits."


def test_every_part_of_a_long_lecture_is_read():
    chunks = lecture(30)
    parts = split_into_parts(chunks)
    assert 1 < len(parts) <= MAX_PARTS
    assert [chunk.page for part in parts for chunk in part] == list(range(1, 31))
    assert all(sum(len(c.text.split()) for c in part) <= PART_WORDS for part in parts)


def test_a_very_long_lecture_is_sampled_evenly_and_says_so():
    llm = FakeLLM(*[facts(1, 2, prefix=f"Part {n}") for n in range(MAX_PARTS)], FINISH)
    sheet = make_sheet(llm, lecture(400))
    assert len(llm.calls) == MAX_PARTS + 1
    assert len(sheet.pages_read) < 60 and max(sheet.pages_read) > 350


def test_it_never_grows_beyond_one_page_of_points():
    many = {"points": [{"source": "S1", "term": "T", "fact": f"Fact number {n}."} for n in range(60)]}
    assert len(make_sheet(FakeLLM(many, FINISH), lecture(3)).points) == MAX_POINTS


def test_long_and_repeated_facts_are_dropped():
    reply = facts(1)
    reply["points"] += [{"source": "S2", "term": "Long", "fact": "word " * (MAX_FACT_WORDS + 1)},
                        {"source": "S3", "term": "Again", "fact": "Fact about source 1."},
                        {"source": "S9", "term": "Invented", "fact": "No such source."}]
    assert len(make_sheet(FakeLLM(reply, finish(1, 1, 1)), lecture(3)).points) == 1


def test_one_bad_part_does_not_lose_the_rest():
    sheet = make_sheet(FakeLLM("nonsense", "nonsense", facts(1, prefix="Good"), finish(1, 1, 1)), lecture(20))
    assert len(sheet.points) == 1 and 1 not in sheet.pages_read


def test_reaching_the_free_limit_keeps_what_was_made():
    sheet = make_sheet(FakeLLM(facts(1, 2, 3), RateLimitedError("wait"), RateLimitedError("wait")), lecture(20))
    assert len(sheet.points) == 3 and sheet.big_picture == "" and sheet.questions == []


def test_total_failure_is_a_clear_error():
    with pytest.raises(BadLLMOutputError):
        make_sheet(FakeLLM("nonsense", "nonsense"), lecture(2))
    with pytest.raises(BadLLMOutputError, match="no text"):
        make_sheet(FakeLLM(), [])


def test_saved_and_loaded_unchanged(database):
    sheet = RevisionSheet("Big", [Point("T", "F", 1)], [QuickQuestion("Q", "A", 1)], [1, 2])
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
    assert {item.page for item in [*sheet.points, *sheet.questions]} <= set(sheet.pages_read)
    pdf = extract("a.pdf", sheet_to_pdf(document.short_name, sheet, document.topic_of, document.page_label))
    assert pdf.total_pages == 1 and sheet.points[-1].term in pdf.pages[0].text


def test_the_fullest_sheet_still_prints_on_one_page():
    points = [Point("A term of four", "bigger " * MAX_FACT_WORDS, n) for n in range(MAX_POINTS)]
    questions = [QuickQuestion("answer " * MAX_ANSWER_WORDS, "answer " * MAX_ANSWER_WORDS, 1)] * 3
    sheet = RevisionSheet("picture " * 45, points, questions, [1])
    pdf = sheet_to_pdf("Name", sheet, lambda page: f"Topic {page % MAX_TOPICS}", lambda page: f"p. {page}")
    assert extract("a.pdf", pdf).total_pages == 1

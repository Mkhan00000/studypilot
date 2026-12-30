import numpy as np
import pytest

from helpers import FakeEmbedder, make_pdf
from studypilot.chunking import Chunk
from studypilot.errors import CorruptFileError
from studypilot.keyword_search import KeywordIndex, tokenize
from studypilot.library import Library
from studypilot.retrieval import Retriever, reciprocal_rank_fusion, spread_sample
from studypilot.vector_store import VectorStore


def chunk(number: int, text: str = "some words here", doc: str = "d") -> Chunk:
    return Chunk(id=f"{doc}-{number}", doc_id=doc, page=number, heading="", text=text)


# --- Vector store ----------------------------------------------------------------
def test_store_returns_the_closest_vector_first():
    store = VectorStore([chunk(1), chunk(2), chunk(3)], np.array([[1, 0], [0.6, 0.8], [0, 1]], np.float32))
    hits = store.search(np.array([0, 1], np.float32), top_k=2)
    assert [hit.chunk.page for hit in hits] == [3, 2]
    assert hits[0].score == pytest.approx(1.0)


def test_store_survives_save_and_load(tmp_path):
    store = VectorStore([chunk(1, "naïve ² text")], np.array([[0.6, 0.8]], np.float32))
    store.save(tmp_path / "doc")
    loaded = VectorStore.load(tmp_path / "doc")
    assert loaded.chunks == store.chunks
    assert np.array_equal(loaded.vectors, store.vectors)


def test_merged_store_keeps_each_document_id():
    one = VectorStore([chunk(1, doc="a")], np.array([[1, 0]], np.float32))
    two = VectorStore([chunk(1, doc="b")], np.array([[0, 1]], np.float32))
    hits = VectorStore.merge([one, two]).search(np.array([0, 1], np.float32), 1)
    assert hits[0].chunk.doc_id == "b"


def test_empty_store_is_safe():
    assert Retriever(VectorStore.merge([]), FakeEmbedder()).search("anything") == []


def test_store_rejects_mismatched_sizes():
    with pytest.raises(ValueError):
        VectorStore([chunk(1)], np.zeros((2, 3), np.float32))


# --- Keyword search ----------------------------------------------------------------
def test_keyword_index_prefers_rare_words():
    index = KeywordIndex(["model model data", "model gini data", "model data data"])
    scores = index.scores("gini model")
    assert scores.index(max(scores)) == 1
    assert index.scores("zebra") == [0, 0, 0]


def test_tokenize_handles_plurals_spelling_and_filler():
    assert tokenize("What are the gradients?") == ["gradient"]
    assert tokenize("Regularization") == tokenize("regularisation")
    assert tokenize("bias loss analysis") == ["bias", "loss", "analysis"]


# --- Hybrid search -------------------------------------------------------------------
@pytest.mark.parametrize(
    "question, page",
    [("What does the learning rate control?", 1), ("why is overfitting bad", 2), ("gini", 3)],
)
def test_search_finds_the_right_page(retriever, question, page):
    assert retriever.search(question, min_similarity=0.1)[0].chunk.page == page


def test_unrelated_question_returns_nothing(retriever):
    assert retriever.search("capital city of France") == []


@pytest.mark.parametrize("question", ["", "   "])
def test_blank_question_returns_nothing(retriever, question):
    assert retriever.search(question) == []


def test_fusion_rewards_agreement_between_rankings():
    meaning, words = np.array([0.8, 0.9, 0.1]), np.array([0.0, 5.0, 9.0])
    assert int(np.argmax(reciprocal_rank_fusion([(meaning, 1.0), (words, 1.0)]))) == 1


# --- Sampling for exams and flashcards --------------------------------------------------
def test_sample_covers_the_whole_document():
    chunks = [chunk(n, "word " * 100) for n in range(1, 21)]
    pages = [c.page for c in spread_sample(chunks, max_words=500)]
    assert len(pages) == 5
    assert min(pages) <= 2 and max(pages) >= 16


def test_sample_respects_the_budget_and_changes_with_offset():
    chunks = [chunk(n, "word " * (20 * n)) for n in range(1, 21)]
    first, second = spread_sample(chunks, 600), spread_sample(chunks, 600, offset=1)
    assert sum(len(c.text.split()) for c in first) <= 600
    assert first != second


def test_sample_handles_edge_cases():
    assert spread_sample([], 500) == []
    assert len(spread_sample([chunk(1, "word " * 900)], 500)) == 1  # better than nothing


# --- Library -----------------------------------------------------------------------------
def test_library_adds_lists_and_deletes(library):
    messages = []
    info = library.add("a.pdf", make_pdf(["Alpha\nabout alpha", "Beta\nabout beta"]),
                       on_progress=lambda fraction, message: messages.append(fraction))
    assert messages == sorted(messages) and messages[-1] == 1.0
    assert [d.id for d in library.list()] == [info.id]
    assert (info.total_pages, info.unit, info.short_name) == (2, "page", "a")
    library.delete(info.id)
    assert library.list() == []


def test_same_file_twice_is_stored_once(library):
    data = make_pdf(["Alpha\nabout alpha"])
    assert library.add("a.pdf", data) == library.add("renamed.pdf", data)
    assert len(library.list()) == 1


def test_failed_upload_leaves_nothing_behind(library):
    with pytest.raises(CorruptFileError):
        library.add("bad.pdf", b"nonsense")
    assert library.list() == []


def test_interrupted_upload_is_ignored(library, document):
    (library.folder / document.id / "info.json").write_text('{"id": "x"', encoding="utf-8")
    assert library.list() == []


def test_delete_cannot_escape_the_library_folder(tmp_path):
    outside = tmp_path / "important"
    outside.mkdir()
    Library(tmp_path / "docs", FakeEmbedder()).delete("../important")
    assert outside.exists()


# --- The real model ---------------------------------------------------------------------------
@pytest.mark.model
def test_real_model_meets_the_quality_bar():
    """Guards against a change that quietly makes retrieval worse."""
    from scripts import evaluate_retrieval as evaluation
    from studypilot import config

    retriever = evaluation.build_retriever()
    for group, needed in (("full questions", 0.95), ("short queries", 0.9)):
        assert evaluation.measure(retriever, group, config.KEYWORD_WEIGHT)["hit@3"] >= needed
    for item in evaluation.QUESTIONS["full questions"]:
        assert retriever.search(item["q"]), f"wrongly refused: {item['q']}"
    assert retriever.search("How do I bake sourdough bread?") == []

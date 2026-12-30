from itertools import pairwise

import pytest

from studypilot.chunking import chunk_pages, page_heading, split_text
from studypilot.extraction import Page


def sentences(count: int, words_each: int = 10) -> str:
    return " ".join(
        "S" + " ".join(f"w{n}x{i}" for i in range(words_each - 1)) + f" end{n}." for n in range(count)
    )


def test_chunks_never_cross_pages():
    pages = [Page(1, "Alpha " + sentences(30)), Page(4, "Omega " + sentences(30))]
    chunks = chunk_pages(pages, "doc", max_words=50, overlap_words=10)
    assert {chunk.page for chunk in chunks} == {1, 4}
    assert all("Omega" not in chunk.text for chunk in chunks if chunk.page == 1)


def test_chunks_respect_the_word_limit():
    for text in (sentences(40), sentences(12, words_each=35), "word " * 500):
        assert all(len(chunk.split()) <= 60 for chunk in split_text(text, 60, 15))


def test_neighbouring_chunks_overlap():
    chunks = split_text(sentences(20), max_words=50, overlap_words=12)
    assert len(chunks) > 2
    for before, after in pairwise(chunks):
        assert before.split("\n")[-1] == after.split("\n")[0]


def test_overlap_still_happens_when_sentences_are_long():
    chunks = split_text(sentences(6, words_each=30), max_words=50, overlap_words=10)
    for before, after in pairwise(chunks):
        assert before.split()[-10:] == after.split()[:10]


def test_no_words_are_lost():
    text = sentences(37, words_each=13)
    chunks = split_text(text, max_words=45, overlap_words=11)
    assert set(text.split()) == set(" ".join(chunks).split())


def test_short_page_becomes_one_chunk():
    chunks = chunk_pages([Page(7, "Dropout\nSwitches off random neurons")], "doc")
    assert len(chunks) == 1
    assert (chunks[0].page, chunks[0].heading) == (7, "Dropout")


def test_no_overlap_option():
    chunks = split_text(sentences(10), max_words=20, overlap_words=0)
    words = " ".join(chunks).split()
    assert len(words) == len(set(words))


def test_empty_input():
    assert chunk_pages([], "doc") == []
    assert split_text("", 50, 10) == []


def test_chunk_ids_are_unique():
    chunks = chunk_pages([Page(1, sentences(40)), Page(2, sentences(40))], "doc", 40, 8)
    assert len({chunk.id for chunk in chunks}) == len(chunks)


def test_later_chunks_carry_the_heading_for_embedding():
    chunks = chunk_pages([Page(1, "Gradient Descent\n" + sentences(30))], "doc", 50, 10)
    assert chunks[0].text_for_embedding().count("Gradient Descent") == 1
    assert chunks[1].text_for_embedding().startswith("Gradient Descent\n")


def test_long_first_line_is_not_a_heading():
    assert page_heading("word " * 30) == ""


@pytest.mark.parametrize("size, overlap", [(0, 0), (10, 10), (10, -1)])
def test_invalid_settings_are_rejected(size, overlap):
    with pytest.raises(ValueError):
        chunk_pages([Page(1, "text")], "doc", size, overlap)


@pytest.mark.parametrize("text", ["梯度下降是一种优化算法。" * 800, "gradientdescentlowerstheloss" * 300])
def test_text_without_spaces_is_still_split(text):
    """Counting words alone made one giant chunk that the embedding model cuts off."""
    chunks = split_text(text, 160, 35)
    assert len(chunks) > 5 and max(len(chunk) for chunk in chunks) <= 160 * 4 + 50
    assert chunks[0][-100:] in chunks[1]  # neighbours still overlap

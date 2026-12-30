import io
import zipfile
from concurrent.futures import ThreadPoolExecutor

import pytest

from helpers import add_smartart, make_pdf, make_pptx
from studypilot import config
from studypilot.errors import (
    CorruptFileError,
    EmptyFileError,
    FileTooLargeError,
    LibraryFullError,
    NoTextError,
    ProtectedFileError,
    UnsupportedFileError,
)
from studypilot.extraction import clean_text, extract, join_wrapped_lines, remove_repeated_lines


def test_pdf_keeps_page_numbers():
    document = extract("notes.pdf", make_pdf(["Alpha topic here", "Beta topic here", "Gamma topic here"]))
    assert [page.number for page in document.pages] == [1, 2, 3]
    assert "Beta" in document.pages[1].text
    assert document.unit == "page"


def test_blank_page_does_not_shift_later_page_numbers():
    document = extract("notes.pdf", make_pdf(["First page text", "", "Third page text"]))
    assert [page.number for page in document.pages] == [1, 3]
    assert document.total_pages == 3
    assert document.pages_without_text == 1


def test_pptx_reads_title_first_then_body_then_notes():
    document = extract("deck.pptx", make_pptx([("Neurons", ["Weights", "Bias"], "Explain slowly")]))
    text = document.pages[0].text
    assert document.unit == "slide"
    assert text.index("Neurons") < text.index("Weights") < text.index("Bias") < text.index("Explain slowly")


def test_sample_deck_includes_table_contents():
    path = config.SAMPLE_DIR / "Neural Networks Basics.pptx"
    document = extract(path.name, path.read_bytes())
    assert document.total_pages == 10
    assert "Momentum plus RMSProp" in document.pages[6].text


def test_sample_pdf_has_one_topic_per_page_and_no_footer():
    path = config.SAMPLE_DIR / "Machine Learning Foundations.pdf"
    document = extract(path.name, path.read_bytes())
    assert document.total_pages == 8
    assert document.pages[3].text.startswith("Gradient Descent")
    assert all("Lecture Notes" not in page.text for page in document.pages)
    assert not document.pages[2].text.rstrip().endswith("Page 3")


def test_summary_numbers():
    document = extract("notes.pdf", make_pdf(["one two three four five"]))
    assert document.word_count == 5
    assert document.reading_minutes == 1  # never shows "0 minutes"


@pytest.mark.parametrize(
    "name, data, error",
    [
        ("notes.pdf", b"", EmptyFileError),
        ("notes.pdf", b"this is not a pdf", CorruptFileError),
        ("deck.pptx", b"this is not a pptx", CorruptFileError),
        ("deck.pptx", b"\xd0\xcf\x11\xe0" + b"\x00" * 600, ProtectedFileError),
        ("essay.docx", b"anything", UnsupportedFileError),
        ("old.ppt", b"anything", UnsupportedFileError),
        ("no_extension", b"anything", UnsupportedFileError),
    ],
)
def test_bad_files_raise_clear_errors(name, data, error):
    with pytest.raises(error) as caught:
        extract(name, data)
    assert len(str(caught.value)) > 20  # a real sentence, not a code


def test_truncated_real_files_are_reported_as_corrupt():
    pptx = make_pptx([("Title", ["Body"], "")])
    with pytest.raises(CorruptFileError):
        extract("deck.pptx", pptx[: len(pptx) // 2])


def test_zip_that_is_not_a_presentation_is_corrupt():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("hello.txt", "hi")
    with pytest.raises(CorruptFileError):
        extract("deck.pptx", buffer.getvalue())


def test_password_protected_pdf():
    with pytest.raises(ProtectedFileError):
        extract("secret.pdf", make_pdf(["hidden"], password="abc"))


def test_file_with_no_text():
    with pytest.raises(NoTextError):
        extract("scan.pdf", make_pdf(["", ""]))


def test_presentation_with_no_slides():
    with pytest.raises(EmptyFileError):
        extract("deck.pptx", make_pptx([]))


def test_file_too_large(monkeypatch):
    monkeypatch.setattr(config, "MAX_FILE_MB", 0)
    with pytest.raises(FileTooLargeError):
        extract("notes.pdf", b"x")


def test_clean_text_repairs_common_damage():
    assert clean_text("gradi-\nent descent") == "gradient descent"
    assert clean_text("ef\ufb01cient") == "efficient"
    assert clean_text("a   b\t c") == "a b c"
    assert clean_text("one\n\n\n\n\ntwo") == "one\n\ntwo"
    assert clean_text("x² + y²") == "x² + y²"  # maths must survive cleaning


def test_repeated_headers_removed_but_real_content_kept():
    pages = [f"COMP3010 Lecture\nTopic {n} content\n{n}" for n in range(1, 6)]
    assert remove_repeated_lines(pages) == [f"Topic {n} content" for n in range(1, 6)]


def test_short_documents_keep_repeated_lines():
    pages = ["Same\nA", "Same\nB"]  # too few pages to be sure it is a header
    assert remove_repeated_lines(pages) == pages


def test_page_number_under_a_header_is_removed():
    pages = [f"COMP3010 Lecture\nPage {n}\nTopic {n} content" for n in range(1, 6)]
    assert remove_repeated_lines(pages)[2] == "Topic 3 content"


def test_wrapped_pdf_lines_are_joined_but_bullets_and_titles_are_not():
    text = "Gradient Descent\nThe agent takes actions in an environment and it then receives\nrewards.\n• First bullet\n• Second bullet"
    assert join_wrapped_lines(text).split("\n") == [
        "Gradient Descent",
        "The agent takes actions in an environment and it then receives rewards.",
        "• First bullet",
        "• Second bullet",
    ]


def test_many_pdfs_can_be_read_at_the_same_time():
    """Without a lock this does not fail politely: PDFium ends the whole program."""
    files = {n: make_pdf([f"Lecture {n} part {i}\nSome words here" for i in range(40)]) for n in range(6)}
    with ThreadPoolExecutor(max_workers=6) as pool:
        documents = list(pool.map(lambda n: extract(f"{n}.pdf", files[n % 6]), range(18)))
    for n, document in enumerate(documents):
        assert document.pages[39].text.startswith(f"Lecture {n % 6} part 39")


@pytest.fixture
def small_limits(monkeypatch):
    monkeypatch.setattr(config, "PRIVATE_LIMITS", config.Limits(pages=3, words=20, files=2))


def test_too_many_pages_or_slides(small_limits):
    with pytest.raises(FileTooLargeError, match="4 pages"):
        extract("long.pdf", make_pdf(["a", "b", "c", "d"]))
    with pytest.raises(FileTooLargeError, match="4 slides"):
        extract("long.pptx", make_pptx([(letter, [], "") for letter in "abcd"]))


def test_too_many_words(small_limits):
    with pytest.raises(FileTooLargeError, match="21 words"):
        extract("dense.pdf", make_pdf(["\n".join(["one two three"] * 7)]))


def test_small_file_that_unpacks_to_a_huge_one(monkeypatch):
    monkeypatch.setattr(config, "MAX_XML_MB", 1)
    buffer = io.BytesIO(make_pptx([("Title", ["Body"], "")]))
    with zipfile.ZipFile(buffer, "a", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("ppt/slides/bomb.xml", b"0" * 2_000_000)
    with pytest.raises(FileTooLargeError, match="unpacked"):
        extract("deck.pptx", buffer.getvalue())


def test_library_has_room_for_a_limited_number_of_files(small_limits, library):
    library.add("one.pdf", make_pdf(["First"]))
    second = make_pdf(["Second"])
    two = library.add("two.pdf", second)
    with pytest.raises(LibraryFullError):
        library.add("three.pdf", make_pdf(["Third"]))
    assert library.add("two.pdf", second).id == two.id  # already there: fine


def test_a_public_site_has_lower_limits(monkeypatch):
    private = config.limits()
    monkeypatch.setenv("STUDYPILOT_MULTIUSER", "1")
    assert config.limits().files < private.files and config.limits().pages < private.pages


def test_a_real_number_at_the_end_of_a_page_is_kept():
    pdf = extract("a.pdf", make_pdf(["Powers of two\nTwo to the power ten is\n1024", "Logs\nThe log is ten"]))
    assert pdf.pages[0].text.endswith("1024")
    deck = extract("a.pptx", make_pptx([("Quiz", ["6 times 7 is", "42"], ""), ("Next", ["text"], "")]))
    assert deck.pages[0].text.endswith("42")


def test_page_numbers_that_do_not_start_at_one_are_removed():
    pages = [f"Topic {n} content\n{n + 200}" for n in range(1, 6)]  # a chapter from a book
    assert remove_repeated_lines(pages) == [f"Topic {n} content" for n in range(1, 6)]


def test_slides_that_share_a_title_keep_it():
    slides = [("Gradient Descent", [f"different fact {word}"], "") for word in "abcde"]
    deck = extract("a.pptx", make_pptx(slides))
    assert all(page.text.startswith("Gradient Descent\n") for page in deck.pages)


def test_smartart_text_is_read():
    deck = add_smartart(make_pptx([("Training loop", ["Repeat:"], "")]), ["Forward pass", "Backward pass"])
    assert extract("deck.pptx", deck).pages[0].text == "Training loop\nRepeat:\nForward pass\nBackward pass"

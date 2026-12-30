import pytest

from studypilot.exam import Question
from studypilot.exam_pdf import exam_to_pdf
from studypilot.extraction import extract
from studypilot.scoring import Result

MCQ = Question("mcq", "d", 3, "Gradient Descent", "What does α control?", "It scales ∂L/∂w.",
               options=["The step size", "The loss", "The data", "Nothing"], correct=0)
SHORT = Question("short", "d", 5, "Overfitting", "Why does it happen?", "Too flexible.",
                 model_answer="It memorises noise.", key_points=["memorises noise", "too flexible"])


def label(doc_id, page):
    return f"slide {page}"


def text_of(pdf: bytes) -> str:
    return " ".join(" ".join(page.text.split()) for page in extract("exam.pdf", pdf).pages)


def test_pdf_holds_the_whole_result():
    pdf = exam_to_pdf([MCQ, SHORT], [1, "It learns the noise"],
                      [Result(0, 1), Result(1, 2, "Good start.", [True, False])], "Medium exam", label)
    text = text_of(pdf)
    for part in ("33%", "1 of 3 points", "Medium exam", "What does α control?", "✓ The step size",
                 "✗ The loss (your answer)", "It scales ∂L/∂w.", "slide 3", "It learns the noise",
                 "✓ memorises noise", "✗ too flexible", "Good start.", "Model answer: It memorises noise.",
                 "Revise these next Gradient Descent slide 3 Overfitting slide 5"):
        assert part in text, part


def test_full_marks_and_missing_answers():
    text = text_of(exam_to_pdf([MCQ, MCQ, SHORT], [0, None, None],
                               [Result(1, 1), Result(0, 1), Result(0, 2, "No answer given.")], "x", label))
    assert "✓ The step size (your answer)" in text and "You did not answer this question." in text
    assert "Your answer: No answer" in text
    assert "Revise these next" not in text_of(exam_to_pdf([MCQ], [0], [Result(1, 1)], "x", label))


@pytest.mark.parametrize("nasty", ["<b>bold", "</para><img src=\"file:///c:/x.png\"/>", "a & b < c > d",
                                   "<font size=\"99\">", "zero\x00byte", "w" * 1500, "line one\nline two"])
def test_untrusted_text_cannot_break_the_pdf(nasty):
    pdf = exam_to_pdf([SHORT], [nasty], [Result(0, 2, nasty, [False, False])], nasty, label)
    assert "".join(nasty.replace("\x00", " ").split()) in text_of(pdf).replace(" ", "")


def test_a_long_exam_uses_several_pages():
    pdf = exam_to_pdf([SHORT] * 20, ["word " * 300] * 20, [Result(2, 2, "", [True, True])] * 20, "x", label)
    assert extract("exam.pdf", pdf).total_pages > 5

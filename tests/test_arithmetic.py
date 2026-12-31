import re

import pytest

from studypilot import config
from studypilot.arithmetic import contradicts_working, wrong_sum
from studypilot.extraction import extract


@pytest.mark.parametrize(
    "text",
    [
        "The weighted sum is (0.4*2)+(0.6*3)+(-0.2)=0.8+1.8-0.2=2.0. The tempting one is 1.4.",  # live
        "3 x 4 = 13 weights",
        "MSE = (1 + 4) / 2 = 3.5",
        "2^3 = 9",
        "45/55 = 78%",
        "So **7 − 5 = 3**.",
        "w = 4 - 0.1 x 6 = 3.6",
        "40,000 / 2 = 2,000",
        "F1 = 2*0.75*0.4/(0.75+0.4) = 0.545 (approximately)",  # live, it is 0.522
    ],
)
def test_wrong_sums_are_found(text):
    assert wrong_sum(text)


def test_the_message_says_what_is_right():
    assert wrong_sum("0.8 + 1.8 - 0.2 = 2.0") == "0.8 + 1.8 - 0.2 is 2.4, not 2.0"


@pytest.mark.parametrize(
    "text",
    [
        "Update rule: new = old - lr * gradient = 5 - 0.2*(-3) = 5 + 0.6 = 5.6.",  # live
        "Recall = TP / (TP+FN) = 45 / (45+10) = 45/55 = 0.818... ≈ 0.82.",  # live
        "F1 is 2 x 0.8 x 0.5 / 1.3 = 0.62", "10 / 3 = 3.33", "2 / 3 = 0.66", "45 / 50 = 90%",
        "a layer has 3 × 4 = 12 weights and 4 biases, so 12 + 4 = 16 parameters",
        "(2 - 3)² = 1", "2**3 = 8", "$3 x 4 = $12", "**3 x 4 = 12**", "1,000 x 40 = 40,000",
        # Not a plain sum, so not judged:
        "w + 3 = 5", "sqrt(9 + 7) = 4", "the square root of 9 + 7 = 4", "|2 - 3| = 1", "x1 = 2 and x2 = 3",
        "3 + 4 = 7w", "3 + 4 = 2(w + 1)", "3 x 4 = 12 (weights)", "10 = 2 x w", "sigmoid(0) = 0.5", "k = 5 or k = 10", "y = wx + b", "", "1 / 0 = 5",
        "Training set ≈ 70% of 200 = 0.7 x 200 = 140",  # live
        "9^9^9^9 = 1", "(((((3 = 4",
    ],
)
def test_right_sums_and_other_text_pass(text):
    assert wrong_sum(text) is None


def test_the_answer_must_come_from_the_working():
    live = "Recall = 45 / (45+10) = 45/55 = 0.818... ≈ 0.82. The correct answer is 0.82, not 0.78."
    assert contradicts_working("0.78", live)
    assert not contradicts_working("0.82", live)
    assert not contradicts_working("82%", live)
    assert not contradicts_working("16 parameters", "3 x 4 = 12 and 12 + 4 = 16")
    assert not contradicts_working("Recall", live)  # not a number
    assert not contradicts_working("0.5", "Dropout often uses 0.2 to 0.5.")  # nothing was calculated


def test_long_text_is_quick():
    """Untrusted text must not be able to freeze the app."""
    assert wrong_sum("1 " * 5_000 + "(" * 5_000) is None
    assert wrong_sum("2^" * 2_000 + "2 = 3") is None


@pytest.mark.parametrize("name", ["Machine Learning Foundations.pdf", "Neural Networks Basics.pptx"])
def test_the_sample_lectures_have_no_wrong_sums(name):
    for page in extract(name, (config.SAMPLE_DIR / name).read_bytes()).pages:
        assert wrong_sum(re.sub(r"\s+", " ", page.text)) is None

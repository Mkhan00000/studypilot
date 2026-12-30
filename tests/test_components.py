"""Text from files and from the AI is untrusted. These checks keep it harmless on screen."""

import re

import pytest

from ui.components import md, rich_md

ATTACKS = [
    "![a](http://evil.example/x.png)",
    "![a[b]](http://evil.example/x.png)",
    "![a][r]\n\n[r]: http://evil.example/x.png",
    "![a](<http://evil.example/x(1).png>)",
    "[Click for the answer][r]\n\n[r]: http://evil.example/",
    r"!\[a\](http://evil.example/x.png)",
    "`abc\ndef` ![a][r] `\n\n[r]: http://evil.example/x.png",
    "```\ncode\n   ```\n![a][r]\n```\n\n[r]: http://evil.example/x.png",
    "<http://evil.example/`>![a][r]`",
    "<img src='http://evil.example/x.png'>",
    ":red[fake warning]",
]


def outside_code(text: str) -> str:
    return re.sub(r"^```.*?^ {0,3}```$|(?<![\\`])`[^`\n]+`", "", text, flags=re.MULTILINE | re.DOTALL)


@pytest.mark.parametrize("attack", ATTACKS)
def test_no_active_bracket_survives_in_ai_text(attack):
    """Without a live [ or < there is no image, no hidden link and no HTML."""
    assert not re.search(r"(?<!\\)(?:\\\\)*[\[<]", outside_code(rich_md(attack)))


def test_useful_formatting_is_kept():
    text = "**Bold** and a list:\n- one\n- two\n\nUse `x[0] < 5`.\n\n```python\nprint(x[0])\n```"
    assert rich_md(text) == text


def test_headings_become_bold_and_links_become_text():
    assert rich_md("## Summary") == "**Summary**"
    assert rich_md("See [the notes](http://a.example) now") == "See the notes now"


def test_plain_text_is_shown_exactly():
    assert md("3. Text") == r"3\. Text"
    assert md("a < b & *c*") == r"a \< b \& \*c\*"
    assert md("0.5") == r"0\.5"  # looks odd here, reads as 0.5 on the page

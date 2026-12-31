"""Pieces of interface shared by several pages.

Text from files and from the AI model is untrusted. It is escaped before it goes into
HTML (`esc`) or into Markdown (`md`), so a document cannot inject code or break the page.
"""

from __future__ import annotations

import html
import logging
import re
from collections.abc import Iterator
from contextlib import contextmanager

import streamlit as st

from studypilot.errors import MissingKeyError, StudyPilotError
from studypilot.library import DocumentInfo
from studypilot.llm import missing_key_message
from studypilot.qa import CITATION_MARK, Citation

from . import state

log = logging.getLogger("studypilot")


# --- Safe text --------------------------------------------------------------------
def esc(text: object) -> str:
    """For use inside our own HTML."""
    return html.escape(str(text))


def md(text: str) -> str:
    """Show text exactly as written inside Markdown: no accidental bold, maths or lists."""
    text = re.sub(r"([\\`*_{}\[\]()#+!|<>$~:&=-])", r"\\\1", text)
    return re.sub(r"^(\s*\d+)\.", r"\1\\.", text, flags=re.MULTILINE)  # "3. Text" is not a list


# Code the AI wrote: a fenced block, or `one line`. The closing rules match Markdown's own,
# so nothing after the code can pretend to be inside it.
_CODE = re.compile(
    r"^```[^\n`]*\n.*?^ {0,3}`{3,}[ \t]*$|(?<![\\`])`[^`\n]+`(?!`)", re.MULTILINE | re.DOTALL
)


def rich_md(text: str) -> str:
    """Keep the AI's own bold text, lists and code, but nothing that loads or hides a link.

    A document can trick the model into writing an image. The browser would fetch it by
    itself, and the address could carry the student's answer to a stranger. Images, links,
    HTML and coloured text all need a bracket, so every bracket outside code is escaped.
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    parts, position = [], 0
    for code in _CODE.finditer(text):
        parts += [_escape_prose(text[position : code.start()]), code.group()]
        position = code.end()
    return "".join(parts) + _escape_prose(text[position:])


def _escape_prose(text: str) -> str:
    text = re.sub(r"!?\[([^\[\]]*)\]\([^()\s]*\)", r"\1", text)  # an ordinary link -> its text
    text = re.sub(r"([\\`\[\]<$~])", r"\\\1", text)
    return re.sub(r"^#{1,6}\s*(.+)$", r"**\1**", text, flags=re.MULTILINE)


# --- Page furniture ------------------------------------------------------------------
def page_header(title: str, lead: str) -> None:
    st.title(title, anchor=False)
    st.html(f'<p class="sp-lead">{esc(lead)}</p>')


def scroll_to_top() -> None:
    """Streamlit keeps the old scroll position when a page changes completely."""
    st.html(
        "<script>document.querySelector('[data-testid=\"stMain\"]')?.scrollTo(0, 0)</script>",
        unsafe_allow_javascript=True,
    )


_TIMER = """
<div class="sp-timer"><b role="timer">10:00</b><span></span><button type="button">Start</button></div>
<script>
(() => {
  const box = [...document.querySelectorAll('.sp-timer')].pop();
  if (!box || box.dataset.ready) return;
  box.dataset.ready = 'yes';
  const [clock, step, button] = box.children;
  const total = 600, key = 'sp-timer-ends';  // in sessionStorage, so it survives a refresh
  const plan = [[240, 'Read the page'], [60, 'Answer the questions without looking'],
                [0, 'Look again at what you missed']];
  const draw = () => {
    const ends = Number(sessionStorage.getItem(key));
    const left = ends ? Math.max(0, Math.ceil((ends - Date.now()) / 1000)) : total;
    clock.textContent = `${Math.floor(left / 60)}:${String(left % 60).padStart(2, '0')}`;
    const now = (plan.find(([from]) => left > from) || [0, 'Time is up. Well done!'])[1];
    if (step.textContent !== now) step.textContent = now;
    button.textContent = ends ? 'Reset' : 'Start';
  };
  button.addEventListener('click', () => {
    if (sessionStorage.getItem(key)) sessionStorage.removeItem(key);
    else sessionStorage.setItem(key, Date.now() + total * 1000);
    draw();
  });
  const clockwork = setInterval(() => (box.isConnected ? draw() : clearInterval(clockwork)), 500);
  draw();
})();
</script>
"""


def timer() -> None:
    """A 10-minute countdown that runs in the browser, so it never interrupts reading."""
    st.html(_TIMER, unsafe_allow_javascript=True)


def stats(items: list[tuple[object, str]]) -> None:
    cells = "".join(
        f'<div class="sp-stat"><b>{esc(value)}</b><span>{esc(label)}</span></div>'
        for value, label in items
    )
    st.html(f'<div class="sp-stats">{cells}</div>')


def plural(count: float, word: str) -> str:
    return f"{count:,.10g} {word}{'' if count == 1 else 's'}"


@contextmanager
def friendly_errors() -> Iterator[None]:
    """Expected problems become a clear message. Surprises are logged, never shown raw."""
    try:
        yield
    except MissingKeyError as error:
        st.info(md(str(error)), icon=":material/key:")
    except StudyPilotError as error:
        st.error(md(str(error)), icon=":material/error:")
    except Exception:
        log.exception("Unexpected error")
        st.error(
            "Something went wrong on our side. Your saved work is safe. Try that again, and "
            "check the terminal window for details if it keeps happening.",
            icon=":material/error:",
        )


def need_documents() -> list[DocumentInfo]:
    """The selected documents. Stops the page with directions if there are none."""
    documents = state.active_documents()
    if not documents:
        with st.container(border=True):
            st.subheader("Add some lecture material first", anchor=False)
            st.write("Upload a PDF or PPTX, or open a sample lecture to look around.")
            st.page_link("views/material.py", label="Go to your material",
                         icon=":material/arrow_forward:")
        st.stop()
    return documents


def key_notice(without_ai: str, in_demo: str = "") -> None:
    """Shown when no AI model is connected. `without_ai` says what still works.

    The demo works without a key, so there it is only a small note.
    """
    if state.in_demo():
        if in_demo:
            st.caption(in_demo)
        return
    message = md(missing_key_message(state.llm_settings()))
    st.info(f"{message}\n\n{without_ai}", icon=":material/key:")


def recorded_note() -> None:
    st.caption("Recorded earlier from the live app, so it works without an AI key.")


# --- Citations --------------------------------------------------------------------------
def page_label(doc_id: str, page: int, show_name: bool = False) -> str:
    """'slide 4', or 'Neural Networks, slide 4' when several files are in use."""
    document = state.document(doc_id)
    if document is None:
        return f"p. {page}"  # the file was deleted after the exam was taken
    label = document.page_label(page)
    return f"{document.short_name}, {label}" if show_name else label


def cite(doc_id: str, page: int, show_name: bool = False) -> str:
    """A yellow page badge for use in Markdown."""
    label = re.sub(r"[\[\]]", "", page_label(doc_id, page, show_name))
    return f":yellow-badge[{md(label)}]"


def answer_markdown(text: str, citations: list[Citation], show_name: bool) -> str:
    """Replace each checked citation mark with its page badge."""

    def badge(match: re.Match) -> str:
        citation = citations[int(match.group(1)) - 1]
        return cite(citation.doc_id, citation.page, show_name)

    return CITATION_MARK.sub(badge, rich_md(text))


def source_list(citations: list[Citation], show_name: bool) -> None:
    """The exact words behind each citation, so the student can check them."""
    for citation in citations:
        st.markdown(cite(citation.doc_id, citation.page, show_name))
        st.markdown(md(citation.snippet).replace("\n", "  \n"))

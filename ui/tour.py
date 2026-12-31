"""The demo's guide: a bar on every page that says what to try and where to go next."""

from __future__ import annotations

import streamlit as st

from . import state
from .components import esc

# (file, title in the navigation, what to try there)
STEPS = [
    ("views/ask.py", "Ask questions", "Click a question. The yellow badge is the page the answer "
                                      "came from."),
    ("views/exam.py", "Mock exam", "Open the marked exam to see mistakes explained, or take it "
                                   "yourself."),
    ("views/flashcards.py", "Flashcards", "Press Space to turn the card. Press → if you knew it, "
                                          "or ← if not."),
    ("views/revise.py", "Revise in 10 minutes", "The whole lecture on one page. Weak areas are "
                                                "marked."),
    ("views/explain.py", "Explain it simply", "Pick a topic to see it explained from zero."),
    ("views/dashboard.py", "Dashboard", "What to revise next. The scores are examples, and your "
                                        "own answers are added to them."),
]
START = "views/material.py"


def bar(current_title: str) -> None:
    titles = [title for _file, title, _hint in STEPS]
    position = titles.index(current_title) if current_title in titles else -1
    with st.container(key="demo_bar", horizontal=True, vertical_alignment="center"):
        if position < 0:
            text = "<b>Demo</b> Six short stops, about 30 seconds."
        else:
            text = f"<b>Demo, {position + 1} of {len(STEPS)}</b> {esc(STEPS[position][2])}"
        st.html(f'<p class="sp-tour">{text}</p>', width="stretch")
        if position + 1 < len(STEPS):
            file, title, _hint = STEPS[position + 1]
            if st.button(f"Next: {title}", type="primary", key="demo_next"):
                st.switch_page(file)
        leave_button("Leave the demo" if position + 1 < len(STEPS) else "Use your own lecture",
                     "tertiary" if position + 1 < len(STEPS) else "primary")


def leave_button(label: str, kind: str = "tertiary", key: str = "demo_leave") -> None:
    if st.button(label, type=kind, key=key):
        state.leave_demo()
        st.switch_page(START)


def stops() -> None:
    """All six stops at once, on the demo's first page."""
    with st.container(key="demo_stops"):
        for start in (0, 3):  # two rows, so that the boxes line up
            for number, column in enumerate(st.columns(3), start=start):
                file, title, hint = STEPS[number]
                with column, st.container(border=True, height="stretch"):
                    st.page_link(file, label=f"**{number + 1}. {title}**")
                    st.caption(hint)

"""Explain a topic, or a confusing paragraph, from zero."""

import streamlit as st

from studypilot import demo
from studypilot.explain import MAX_INPUT_CHARS, Explanation, explain
from ui import state
from ui.components import (
    cite,
    esc,
    friendly_errors,
    key_notice,
    md,
    page_header,
    recorded_note,
    rich_md,
)

page_header("Explain it simply", "Pick a topic or paste a paragraph that lost you. The explanation "
                                 "starts from zero.")
documents = state.active_documents()
several = len(documents) > 1
model = state.llm()
# The topics of the sample lecture have recorded explanations. They need no key, and the demo
# always uses them.
recorded = demo.ready_explanations(documents) if model is None or state.in_demo() else {}
if model is None:
    key_notice(
        "Until then, the topics of the sample lecture have a ready explanation you can read."
        if recorded else "This feature needs an AI model, because it writes new explanations.",
        in_demo="Every topic works here. Your own text needs a free AI key.")


def show(result: Explanation) -> None:
    st.header(md(result.title), anchor=False)
    st.markdown(rich_md(result.explanation))
    with st.container(border=True):
        st.markdown("**Think of it like this**")
        st.markdown(rich_md(result.analogy))
    st.subheader("Worked example", anchor=False)
    steps = "".join(f"<li>{esc(step)}</li>" for step in result.example_steps)
    st.html(f'<ol class="sp-steps">{steps}</ol>')
    st.subheader("Check yourself", anchor=False)
    for number, (question, answer) in enumerate(result.check_questions, start=1):
        with st.expander(f"{number}. {md(question)}"):
            st.markdown(md(answer))
    if result.related:
        badges = " ".join(cite(c.doc_id, c.page, several) for c in result.related)
        st.markdown(f"Read more in your material: {badges}")
        st.caption("Written by AI, so it can contain mistakes. Check important facts on these pages.")
    else:
        st.caption("Your material does not seem to cover this, so the explanation uses the AI's "
                   "general knowledge. Check important facts.")
    if result in recorded.values():
        recorded_note()


topics = list(dict.fromkeys(topic.name for document in documents for topic in document.topics))
preset = st.session_state.pop("explain_topic", None)  # set by the dashboard
if preset in topics:
    st.session_state["explain_choice"], st.session_state["explain_text"] = preset, ""
elif st.session_state.get("explain_choice") not in topics:
    st.session_state["explain_choice"] = None
    if state.in_demo() and "explain_text" not in st.session_state:  # one click is enough
        st.session_state["explain_choice"] = "Gradient Descent"


# Only one of the two boxes is filled at a time, so it is always clear what gets explained.
def topic_chosen() -> None:
    if st.session_state["explain_choice"]:
        st.session_state["explain_text"] = ""


def text_typed() -> None:
    if st.session_state["explain_text"].strip():
        st.session_state["explain_choice"] = None


with st.container(border=True):
    chosen = None
    if topics:
        chosen = st.selectbox("A topic from your material", topics, key="explain_choice",
                              placeholder="Choose a topic", on_change=topic_chosen)
    pasted = st.text_area(
        "Or type a topic, or paste a confusing paragraph", key="explain_text",
        max_chars=MAX_INPUT_CHARS, height=130,
        placeholder="For example: why does the learning rate matter?", on_change=text_typed,
    )
    go = st.button("Explain it", type="primary", icon=":material/lightbulb:",
                   disabled=not (pasted.strip() or chosen) if model
                   else bool(pasted.strip()) or chosen not in recorded)

if go:
    text = pasted.strip() or chosen
    with friendly_errors(), st.spinner("Building an explanation from the ground up"):
        result = recorded.get(text) or explain(
            model, text, state.retriever(documents) if documents else None)
        st.session_state["explanation"] = result
        if result.related:
            first = result.related[0]
            state.database().log_explanation(
                result.title, first.doc_id, state.topic_of(first.doc_id, first.page))
        else:
            state.database().log_explanation(result.title, None, None)

if current := st.session_state.get("explanation"):
    show(current)

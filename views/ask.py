"""Chat with the uploaded material. Every answer shows where it came from."""

import streamlit as st

from studypilot import demo
from studypilot.generation import normalise_label
from studypilot.qa import Answer, answer_question, passages, plain_text
from ui import state
from ui.components import (
    answer_markdown,
    friendly_errors,
    key_notice,
    md,
    need_documents,
    page_header,
    recorded_note,
    source_list,
)

page_header(
    "Ask questions",
    "Answers come only from your material, with the page each fact was found on.",
)
documents = need_documents()
doc_ids = sorted(document.id for document in documents)
several = len(documents) > 1

database = state.database()
# Each choice of material has its own conversation, and it is still there after a refresh.
chat = [Answer.from_dict(saved) for saved in database.chat(doc_ids)]
model = state.llm()
# The sample lecture has recorded answers. They need no key, and the demo always uses them.
recorded = {normalise_label(a.question): a for a in demo.ready_answers(documents)
            if model is None or state.in_demo()}


def show(answer: Answer) -> None:
    with st.chat_message("user", avatar=":material/person:"):
        st.markdown(md(answer.question))
    with st.chat_message("assistant", avatar=":material/school:"):
        if answer.found:
            st.markdown(answer_markdown(answer.text, answer.citations, several))
            with st.expander("Read the original text"):
                source_list(answer.citations, several)
        elif answer.text:  # no AI model: matching pages only
            st.markdown(answer.text)
            source_list(answer.closest, several)
        else:
            st.markdown("**I could not find this in your material**, so I will not guess.")
            if answer.closest:
                with st.expander("The closest parts I found"):
                    source_list(answer.closest, several)
            else:
                st.markdown("Try the words your lecturer uses, or check that you have picked "
                            "the right file under “Studying”.")
        if answer == recorded.get(normalise_label(answer.question)):
            recorded_note()


def pages_only(question: str) -> Answer:
    """With no AI model, search still works, so show the best pages."""
    hits = state.retriever(documents).search(question, top_k=3)
    if not hits:
        return Answer(question, "", found=False)
    text = "No AI model is connected, so I cannot write an answer. These parts match best:"
    return Answer(question, text, found=False, closest=passages([hit.chunk for hit in hits]))


def ask(question: str) -> None:
    st.session_state["failed_question"] = question  # until it works
    with friendly_errors(), st.spinner("Searching your material"):
        if ready := recorded.get(normalise_label(question)):
            answer = ready
        elif model is None:
            answer = pages_only(question)
        else:
            history = [(a.question, plain_text(a.text)) for a in chat if a.found]
            answer = answer_question(model, state.retriever(documents), question, history)
        database.add_to_chat(doc_ids, answer.to_dict())
        pages = [(c.doc_id, state.topic_of(c.doc_id, c.page)) for c in answer.citations]
        database.log_question(question, answer.found, pages, doc_ids)
        del st.session_state["failed_question"]
        st.rerun()
    st.button("Try again", key="retry", icon=":material/refresh:")


if model is None:
    key_notice("Until then, you can still search and see the pages that match best.",
               in_demo="Click a question, or type your own. Without an AI key, your own questions "
                       "show the pages that match best.")

for past in chat:
    show(past)

asked = {normalise_label(answer.question) for answer in chat}
unasked = [answer.question for key, answer in recorded.items() if key not in asked]
if unasked:
    st.markdown("**Try one of these**")
    with st.container(horizontal=True):
        for suggestion in unasked:
            if st.button(suggestion, key=f"recorded_{suggestion}"):
                st.session_state["queued_question"] = suggestion
                st.rerun()
elif not chat:
    st.markdown("**Try one of these**")
    topics = [(document, topic) for document in documents for topic in document.topics]
    step = max(1, len(topics) // 4)
    with st.container(horizontal=True):
        for document, topic in topics[::step][:4]:
            if st.button(f"Explain the main idea of “{md(topic.name)}”",
                         key=f"try_{document.id}_{topic.name}"):
                st.session_state["queued_question"] = f"Explain the main idea of {topic.name}"
                st.rerun()
if chat and st.button("Start a new conversation", icon=":material/restart_alt:", type="tertiary"):
    database.clear_chat(doc_ids)
    st.rerun()

typed = st.chat_input("Ask about your lecture", max_chars=2000)
queued = st.session_state.pop("queued_question", None)
if failed := st.session_state.get("failed_question"):
    if st.session_state.get("retry"):
        queued = failed
    elif not (typed or queued):
        with st.chat_message("user", avatar=":material/person:"):
            st.markdown(md(failed))
        st.button("Try again", key="retry", icon=":material/refresh:")
if question := typed or queued:
    if question.strip():
        with st.chat_message("user", avatar=":material/person:"):
            st.markdown(md(question))
        ask(question.strip())

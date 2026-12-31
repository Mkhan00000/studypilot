"""Revise in 10 minutes: the whole lecture on one page, with a timer."""

import streamlit as st

from studypilot import demo
from studypilot.library import DocumentInfo
from studypilot.progress import build_overview
from studypilot.revise import RevisionSheet, make_sheet
from studypilot.sheet_pdf import sheet_to_pdf
from ui import state
from ui.components import (
    cite,
    friendly_errors,
    key_notice,
    md,
    need_documents,
    page_header,
    plural,
    timer,
)

page_header("Revise in 10 minutes", "The whole lecture on one page. Read it, answer three questions, "
                                    "then look again at what you missed.")
documents = need_documents()
document = documents[0]
if len(documents) > 1:
    document = st.selectbox("Lecture", documents, format_func=lambda d: d.short_name)
database = state.database()


def make(document: DocumentInfo, label: str, main: bool) -> None:
    model = state.llm()
    if st.button(label, type="primary" if main else "tertiary", disabled=model is None,
                 icon=":material/auto_awesome:"):
        with friendly_errors():
            bar = st.progress(0.0, text="Reading the lecture. Stay on this page, it can take a minute")
            chunks = state.retriever([document]).store.chunks
            sheet = make_sheet(model, chunks, lambda done: bar.progress(
                done, text="Picking the most important facts"))
            database.save_revision_sheet(document.id, sheet.to_dict())
            st.rerun()


def show(document: DocumentInfo, sheet: RevisionSheet) -> None:
    timer()
    weak = {topic.topic for topic in build_overview(database, [document]).weak_areas}
    with st.container(border=True):
        if sheet.big_picture:
            st.markdown(f"**The big picture.** {md(sheet.big_picture)}")
        sections = sheet.sections(document.topic_of)
        for column, part in zip(st.columns(2, gap="large"), balance(sections), strict=True):
            with column:
                for topic, points in part:
                    mark = " :orange-badge[Weak area]" if topic in weak else ""
                    st.subheader(f"{md(topic)}{mark}", anchor=False)
                    st.markdown("\n".join(
                        f"- **{md(point.term)}:** {md(point.fact)} {cite(document.id, point.page)}"
                        for point in points))
    if sheet.questions:
        st.subheader("Test yourself", anchor=False)
        for number, item in enumerate(sheet.questions, start=1):
            with st.expander(f"{number}. {md(item.question)}"):
                st.markdown(f"{md(item.answer)} {cite(document.id, item.page)}")
    left_out = document.total_pages - document.pages_without_text - len(sheet.pages_read)
    if left_out > 0:
        st.warning(f"This file is long, so {plural(left_out, document.unit)} could not be included. "
                   "Upload one lecture at a time to cover everything.", icon=":material/info:")


def balance(sections: list) -> tuple[list, list]:
    """Two columns of about the same length, keeping the lecture's order."""
    total = sum(len(points) + 1 for _topic, points in sections)
    left, used = [], 0
    for section in sections:
        if left and used + (len(section[1]) + 1) / 2 > total / 2:
            break
        left.append(section)
        used += len(section[1]) + 1
    return left, sections[len(left):]


saved = database.revision_sheet(document.id)
sheet = RevisionSheet.from_dict(saved) if saved else demo.ready_sheet(document)
if sheet is None:
    if state.llm() is None:
        key_notice("The sample lectures come with a ready-made page you can try.")
    st.markdown(f"**{md(document.short_name)}** has no revision page yet.")
    make(document, "Make my revision page", main=True)
else:
    show(document, sheet)
    with st.container(horizontal=True):
        st.download_button(
            "Download as PDF",
            sheet_to_pdf(document.short_name, sheet, document.topic_of, document.page_label),
            file_name="revise_in_10_minutes.pdf", mime="application/pdf",
            icon=":material/download:", on_click="ignore",
        )
        if state.llm() is not None:
            make(document, "Make it again", main=False)

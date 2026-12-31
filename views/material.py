"""Upload lecture files and see what is in them."""

import streamlit as st

from studypilot import config, demo
from studypilot.errors import StudyPilotError
from studypilot.library import DocumentInfo
from studypilot.spaces import KEEP_DAYS
from ui import state, tour
from ui.components import esc, friendly_errors, md, page_header, plural, stats


def process(files) -> tuple[list[DocumentInfo], list[str]]:
    """Add each file and show live progress. One bad file does not stop the others."""
    library, llm = state.library(), state.llm()
    added, problems = [], []
    for file in files:
        bar = st.progress(0.0, text=f"Opening {md(file.name)}")

        def show(fraction: float, message: str, bar=bar, name=file.name) -> None:
            bar.progress(fraction, text=f"{md(name)}: {message}")

        try:
            added.append(library.add(file.name, file.getvalue(), llm, show))
        except StudyPilotError as error:
            problems.append(str(error))
        bar.empty()
    return added, problems


def open_sample(name: str) -> None:
    bar = st.progress(0.0, text="Opening the sample")
    document = demo.add_sample(
        state.library(), state.database(), name,
        lambda fraction, message: bar.progress(fraction, text=message),
    )
    st.session_state["just_added"] = [document.id]
    st.session_state["pending_studying"] = document.id
    st.rerun()


def upload_box() -> None:
    # A new key after each upload empties the box, ready for the next file.
    round_number = st.session_state.setdefault("upload_round", 0)
    files = st.file_uploader(
        f"Lecture slides or notes (PDF or PPTX, up to {config.MAX_FILE_MB} MB and "
        f"{config.limits().pages:,} pages each)",
        type=["pdf", "pptx"],
        accept_multiple_files=True,
        key=f"upload_{round_number}",
    )
    # Problems wait in the session while the page refreshes, so they are not lost.
    problems = st.session_state.pop("upload_problems", [])
    if files:
        added, problems = process(files)
        if added:
            st.session_state["just_added"] = [document.id for document in added]
            if len(added) == 1:
                st.session_state["pending_studying"] = added[0].id
            st.session_state["upload_problems"] = problems
            st.session_state["upload_round"] += 1
            st.rerun()
    for problem in problems:
        st.error(md(problem), icon=":material/error:")


def samples(documents: list[DocumentInfo]) -> None:
    owned = {document.id for document in documents}
    missing = {name: about for name, about in demo.SAMPLES.items()
               if demo.sample_id(name) not in owned}
    if not missing:
        return
    st.markdown("**No file to hand? Open a sample lecture.**")
    for column, (name, about) in zip(st.columns(2), missing.items(), strict=False):
        with column, st.container(border=True):
            st.markdown(f"**{name.rsplit('.', 1)[0]}**")
            st.caption(about)
            if st.button("Open sample", key=f"sample_{name}"):
                open_sample(name)


def demo_invite() -> None:
    with st.container(border=True, horizontal=True, vertical_alignment="center"):
        st.markdown("**See it work first.** A sample lecture with example progress. Nothing to "
                    "upload, and no API key.", width="stretch")
        if st.button("Try the demo", type="primary", icon=":material/play_arrow:"):
            state.start_demo()
            st.rerun()


def demo_start(document: DocumentInfo) -> None:
    """The first page of the demo."""
    page_header("Try StudyPilot with a sample lecture",
                f"{document.short_name}, as if you had just uploaded it. Follow the six stops, or "
                "click around.")
    tour.stops()
    summary(document, "What StudyPilot found in it")
    document_row(document)


def summary(document: DocumentInfo, title: str = "") -> None:
    """What we found in a file that was just added."""
    with st.container(border=True):
        st.subheader(title or f"{md(document.short_name)} is ready", anchor=False)
        stats([
            (document.total_pages, f"{document.unit}s"),
            (f"{document.word_count:,}", "words"),
            (f"{document.reading_minutes} min", "estimated reading time"),
            (len(document.topics), "topics found"),
        ])
        if document.pages_without_text:
            st.caption(
                f"{plural(document.pages_without_text, document.unit)} had no readable text "
                "(pictures only), so StudyPilot cannot use them."
            )
        if state.in_demo():
            return  # the six stops already link to every page
        with st.container(horizontal=True):
            st.page_link("views/ask.py", label="Ask a question", icon=":material/chat:")
            st.page_link("views/exam.py", label="Take a mock exam", icon=":material/quiz:")
            st.page_link("views/flashcards.py", label="Study flashcards", icon=":material/style:")
            st.page_link("views/revise.py", label="Revise in 10 minutes", icon=":material/timer:")


@st.dialog("Delete this file?")
def confirm_delete(document: DocumentInfo) -> None:
    st.write(
        f"This removes **{md(document.name)}** from StudyPilot, with its flashcards and topic "
        "progress. Past exam scores stay. The original file on your computer is not touched."
    )
    if st.button("Delete", type="primary"):
        state.delete_document(document.id)
        st.rerun()


def document_row(document: DocumentInfo) -> None:
    with st.container(border=True):
        left, right = st.columns([5, 1], vertical_alignment="center")
        with left:
            st.markdown(f"**{md(document.name)}**")
            st.caption(
                f"{plural(document.total_pages, document.unit)}, "
                f"{plural(document.word_count, 'word')}, "
                f"about {document.reading_minutes} min to read"
            )
        with right:
            if not state.in_demo() and st.button("Delete", key=f"delete_{document.id}",
                                                 type="tertiary"):
                confirm_delete(document)
        with st.expander(f"Topics ({len(document.topics)})"):
            for topic in document.topics:
                pages = ", ".join(str(number) for number in topic.pages)
                word = document.unit if len(topic.pages) == 1 else f"{document.unit}s"
                st.markdown(f"{md(topic.name)} :gray[({word} {esc(pages)})]")
            if document.rough_topics:
                st.caption("Most pages of this file have no clear title, so these topics are a "
                           "rough guess. An AI model can name them better.")
                if st.button("Improve the topics", key=f"topics_{document.id}",
                             disabled=state.llm() is None):
                    improve_topics(document)


def improve_topics(old: DocumentInfo) -> None:
    with friendly_errors(), st.spinner("Reading the pages"):
        new = state.library().improve_topics(old.id, state.llm())
        renamed = {topic.name: new.topic_of(topic.pages[0]) for topic in old.topics}
        state.database().rename_topics(old.id, new.topic_of, renamed)
        st.rerun()


documents = state.library().list()
if state.in_demo():
    demo_start(documents[0])
    st.stop()

if documents:
    page_header("Your material", "Add lectures here. Everything else in StudyPilot works from them.")
else:
    page_header(
        "Learn your lectures, not just read them",
        "Add your slides or notes. StudyPilot answers questions with page numbers, writes mock "
        "exams and flashcards, and shows you what to revise next.",
    )

if config.is_multiuser():
    st.info(
        f"**This is a public demo, so please do not upload private files.** The address of this "
        f"page is the key to your files: bookmark it to come back, and do not share it. Files "
        f"are deleted after {KEEP_DAYS} days without a visit, and may go sooner if the site "
        "restarts. To write answers, the AI service is sent parts of your files.",
        icon=":material/lock:")

if not documents:
    demo_invite()
upload_box()
for doc_id in st.session_state.get("just_added", []):
    if added := state.document(doc_id):
        summary(added)

if documents:
    st.subheader("In your library", anchor=False)
    for item in documents:
        document_row(item)
samples(documents)
if documents:
    demo_invite()

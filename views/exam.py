"""Mock exam: set it up, take it, then see the marks. Answers stay hidden until the end."""

import streamlit as st

from studypilot import demo
from studypilot.exam import DIFFICULTIES, MAX_MCQ, MAX_SHORT, Question, generate_exam
from studypilot.exam_pdf import exam_to_pdf
from studypilot.scoring import Result, grade_exam, percent, topic_rows
from ui import state
from ui.components import (
    cite,
    friendly_errors,
    key_notice,
    md,
    need_documents,
    page_header,
    page_label,
    plural,
    scroll_to_top,
    stats,
)

DIFFICULTY_HELP = {
    "easy": "Definitions and key facts",
    "medium": "Explaining, comparing and applying ideas",
    "hard": "Calculations, new situations and combined ideas",
}
database = state.database()


# --- 1. Set up ---------------------------------------------------------------------------
def sample_exam(documents) -> None:
    """The demo starts with a ready exam, and one that is already marked."""
    questions = demo.demo_questions(documents)
    with st.container(border=True):
        st.markdown(f"**Sample exam: {len(questions)} questions from this lecture**")
        st.caption("Multiple choice and short answers. The marks, explanations and pages appear "
                   "after you submit.")
        with st.container(horizontal=True):
            if st.button("Start the sample exam", type="primary", icon=":material/edit_note:"):
                doc_ids = [document.id for document in documents]
                open_exam(database.save_exam(doc_ids, "medium", [q.to_dict() for q in questions]))
            if st.button("See a marked exam", icon=":material/fact_check:"):
                open_review(database.finished_exams()[-1]["id"])


def setup(documents) -> None:
    if state.in_demo():
        sample_exam(documents)
    if not state.in_demo() or state.llm():
        create_exam(documents)
    else:
        st.caption("With a free AI key, StudyPilot writes new questions from any lecture, at three "
                   "levels.")
    earlier_exams()


def create_exam(documents) -> None:
    doc_ids = [document.id for document in documents]
    model = state.llm()
    if model is None:
        ready_made = demo.demo_questions(documents)
        key_notice(
            "Until then, you can take the ready-made exam for the sample lecture."
            if ready_made else "The sample lectures come with a ready-made exam you can try."
        )
    with st.container(border=True):
        difficulty = st.segmented_control(
            "Difficulty", DIFFICULTIES, default="medium", format_func=str.capitalize,
            required=True, key="exam_difficulty",
        )
        st.caption(DIFFICULTY_HELP[difficulty])
        left, right = st.columns(2)
        mcq = left.slider("Multiple-choice questions", 0, MAX_MCQ, 5, key="exam_mcq")
        short = right.slider("Short-answer questions", 0, MAX_SHORT, 2, key="exam_short")
        with st.container(horizontal=True):
            create = st.button("Create exam", type="primary", icon=":material/edit_note:",
                               disabled=model is None or mcq + short == 0)
            use_demo = (not state.in_demo() and demo.demo_questions(documents)
                        and st.button("Use the ready-made sample exam"))

    if create:
        with friendly_errors():
            bar = st.progress(0.0, text="Writing your questions. Stay on this page, it can take a minute")
            questions = generate_exam(
                model, state.retriever(documents).store.chunks, state.topic_of,
                mcq_count=mcq, short_count=short, difficulty=difficulty,
                on_progress=lambda done: bar.progress(
                    done / (mcq + short), text=f"{done} of {mcq + short} questions written"),
            )
            if len(questions) < mcq + short:
                st.session_state["exam_note"] = (
                    f"Only {len(questions)} of {mcq + short} questions could be written this time. "
                    "The material may be short, or the AI's free limit was reached.")
            open_exam(database.save_exam(doc_ids, difficulty, [q.to_dict() for q in questions]))
    if use_demo:
        questions = demo.demo_questions(documents)
        open_exam(database.save_exam(doc_ids, "medium", [q.to_dict() for q in questions]))


def earlier_exams() -> None:
    unfinished = database.unfinished_exams()
    if unfinished:
        st.subheader("Unfinished exams", anchor=False)
        for exam in unfinished[:10]:
            answered = sum(answer not in (None, "") for answer in exam["answers"] or [])
            found = [state.document(doc_id) for doc_id in exam["doc_ids"]]
            names = ", ".join(md(document.short_name) for document in found if document)
            with st.container(horizontal=True, vertical_alignment="center"):
                st.markdown(f"**{answered} of {len(exam['questions'])} answered** &nbsp; "
                            f"{exam['difficulty'].capitalize()} :gray[on {names}]")
                if st.button("Continue", key=f"continue_{exam['id']}", type="tertiary"):
                    open_exam(exam["id"])

    past = list(reversed(database.finished_exams()))
    if past:
        st.subheader("Past exams", anchor=False)
        for exam in past[:10]:
            score = round(100 * exam["earned"] / exam["possible"]) if exam["possible"] else 0
            when = f"{state.local_time(exam['submitted_at']):%d %b, %H:%M}"
            with st.container(horizontal=True, vertical_alignment="center"):
                st.markdown(f"**{score}%** &nbsp; {exam['difficulty'].capitalize()}, "
                            f"{plural(len(exam['questions']), 'question')} :gray[on {when}]")
                if st.button("See answers", key=f"past_{exam['id']}", type="tertiary"):
                    open_review(exam["id"])


def open_exam(exam_id: int | None) -> None:
    """Show this exam. None means: back to the set-up page."""
    st.session_state["taking_exam"] = exam_id
    st.session_state["exam_scroll_top"] = True
    st.rerun()


# --- 2. Take it ----------------------------------------------------------------------------
def take(exam: dict) -> None:
    questions = [Question(**raw) for raw in exam["questions"]]
    if note := st.session_state.pop("exam_note", None):
        st.warning(note, icon=":material/info:")

    saved = exam["answers"] or [None] * len(questions)
    answers = []
    for number, question in enumerate(questions):
        with st.container(border=True):
            st.markdown(f"**{number + 1}. {md(question.question)}**")
            key = f"exam_{exam['id']}_{number}"
            if question.kind == "mcq":
                answers.append(st.radio(
                    "Your answer", range(len(question.options)), index=saved[number],
                    format_func=lambda i, q=question: md(q.options[i]), key=key,
                    label_visibility="collapsed",
                ))
            else:
                answers.append(st.text_area(
                    "Your answer", value=saved[number] or "", key=key, max_chars=2000,
                    placeholder="Answer in one to three sentences", label_visibility="collapsed",
                ))
    if answers != saved:
        database.save_answers(exam["id"], answers)

    blank = sum(answer is None or answer == "" for answer in answers)
    done = len(questions) - blank
    st.progress(done / len(questions), text=f"{done} of {len(questions)} answered")
    with st.container(horizontal=True):
        if st.button("Submit exam", type="primary", icon=":material/check:"):
            if blank:
                confirm_submit(exam, questions, answers, blank)
            else:
                submit(exam, questions, answers)
        if st.button("Finish later", type="tertiary"):
            open_exam(None)
        if st.button("Discard exam", type="tertiary"):
            confirm_discard(exam["id"], done)


@st.dialog("Discard this exam?")
def confirm_discard(exam_id: int, done: int) -> None:
    st.write(f"The questions and your {plural(done, 'answer')} will be deleted. "
             "To come back to it, close this and choose “Finish later”.")
    if st.button("Discard it", type="primary"):
        database.discard_exam(exam_id)
        open_exam(None)


@st.dialog("Submit with blank answers?")
def confirm_submit(exam, questions, answers, blank) -> None:
    st.write(f"{plural(blank, 'question')} will score zero. You cannot change answers afterwards.")
    if st.button("Submit anyway", type="primary"):
        submit(exam, questions, answers)


def submit(exam, questions, answers) -> None:
    with friendly_errors(), st.spinner("Marking your answers"):
        results = grade_exam(questions, answers, state.llm())
        database.submit_exam(
            exam["id"], answers, [r.to_dict() for r in results], topic_rows(questions, results))
        open_review(exam["id"])


def open_review(exam_id: int) -> None:
    st.session_state["review_exam"] = exam_id
    st.session_state["exam_scroll_top"] = True
    st.rerun()


# --- 3. Results -------------------------------------------------------------------------------
def review(exam: dict) -> None:
    questions = [Question(**raw) for raw in exam["questions"]]
    results = [Result(**raw) for raw in exam["results"]]
    several = len({question.doc_id for question in questions}) > 1
    stats([
        (f"{percent(results)}%", "score"),
        (f"{exam['earned']:g} / {exam['possible']:g}", "points"),
        (sum(r.is_full_marks for r in results), f"of {len(results)} with full marks"),
    ])
    taken = state.local_time(exam["submitted_at"])
    st.download_button(
        "Download as PDF",
        exam_to_pdf(questions, exam["answers"], results,
                    f"{exam['difficulty'].capitalize()} exam, taken on {taken:%d %B %Y at %H:%M}",
                    lambda doc_id, page: page_label(doc_id, page, several)),
        file_name=f"mock_exam_{taken:%Y-%m-%d_%H-%M}.pdf",
        mime="application/pdf",
        icon=":material/download:",
        on_click="ignore",
    )

    lost: dict[tuple[str, str], set[int]] = {}
    for question, result in zip(questions, results, strict=True):
        if not result.is_full_marks:
            lost.setdefault((question.doc_id, question.topic), set()).add(question.page)
    if lost:
        with st.container(border=True):
            st.markdown("**Revise these next**")
            for (doc_id, topic), pages in lost.items():
                badges = " ".join(cite(doc_id, page, several) for page in sorted(pages))
                st.markdown(f"{md(topic)} {badges}")
    else:
        st.success("Full marks. Try a harder exam next.", icon=":material/celebration:")

    for number, (question, answer, result) in enumerate(
            zip(questions, exam["answers"], results, strict=True), 1):
        with st.container(border=True):
            mark = (":green-badge[Correct]" if result.is_full_marks
                    else ":orange-badge[Partly right]" if result.earned else ":red-badge[Wrong]")
            st.markdown(f"**{number}. {md(question.question)}**")
            st.markdown(f"{mark} :gray[{result.earned:g} of {plural(result.possible, 'point')}]")
            if question.kind == "mcq":
                yours = "No answer" if answer is None else md(question.options[answer])
                if not result.is_full_marks:
                    st.markdown(f":red[Your answer:] {yours}")
                st.markdown(f":green[Correct answer:] {md(question.options[question.correct])}")
            else:
                st.markdown(f"Your answer: {md(answer or 'No answer')}")
                for point, covered in zip(question.key_points, result.covered or [], strict=False):
                    icon = ":green[:material/check_circle:]" if covered else ":red[:material/cancel:]"
                    st.markdown(f"{icon} {md(point)}")
                if result.feedback:
                    st.caption(md(result.feedback))
                st.markdown(f":green[Model answer:] {md(question.model_answer)}")
            st.markdown(f"{md(question.explanation)} "
                        f"{cite(question.doc_id, question.page, several)}")

    if st.button("Take another exam", type="primary"):
        del st.session_state["review_exam"]
        st.session_state["exam_scroll_top"] = True
        st.rerun()


if st.session_state.pop("exam_scroll_top", False):
    scroll_to_top()
page_header("Mock exam", "Test yourself on your own lectures. Answers and explanations appear "
                         "after you submit.")
reviewing = st.session_state.get("review_exam")
finished = database.get_exam(reviewing) if reviewing else None
if finished and finished["submitted_at"]:
    review(finished)
else:
    active = need_documents()
    doc_ids = sorted(document.id for document in active)
    if st.session_state.get("exam_docs") != doc_ids:  # other material: forget the open exam
        st.session_state["exam_docs"] = doc_ids
        st.session_state.pop("taking_exam", None)
    if "taking_exam" in st.session_state:
        current = database.get_exam(st.session_state["taking_exam"] or 0)
    else:  # a fresh visit continues where the student stopped
        current = database.open_exam(doc_ids)
    if current and not current["submitted_at"]:
        take(current)
    else:
        setup(active)

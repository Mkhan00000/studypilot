"""Progress at a glance, and exactly what to revise next."""

import streamlit as st

from studypilot.progress import TopicProgress, build_overview
from ui import charts, state
from ui.components import cite, md, need_documents, page_header, stats

page_header("Dashboard", "Where you stand, and what to revise next.")
documents = need_documents()
several = len(documents) > 1
everything = len(documents) == len(state.library().list())
overview = build_overview(state.database(), documents, everything)
scores = overview.exam_scores
total_cards = sum(overview.cards.values())

stats([
    (f"{overview.topics_covered} / {len(overview.topics)}", "topics covered"),
    (overview.questions_asked, "questions asked"),
    (f"{scores[-1]['percent']}%" if scores else "None yet", "latest exam score"),
    (f"{overview.cards['mastered']} / {total_cards}" if total_cards else "None yet",
     "flashcards mastered"),
])


def weak_area(position: int, topic: TopicProgress, has_cards: bool) -> None:
    with st.container(border=True):
        badges = " ".join(cite(topic.doc_id, page, several) for page in topic.pages_to_revise[:6])
        st.markdown(f"**{position}. {md(topic.topic)}** &nbsp; Read again: {badges}")
        st.caption(f"Mastery {topic.mastery:.0%}, based on {topic.reason}")
        with st.container(horizontal=True):
            if st.button("Explain it simply", key=f"explain_{topic.doc_id}_{topic.topic}"):
                st.session_state["explain_topic"] = topic.topic
                st.switch_page("views/explain.py")
            if has_cards and st.button("Practise its flashcards",
                                       key=f"cards_{topic.doc_id}_{topic.topic}"):
                st.session_state["card_topic"] = topic.topic
                st.switch_page("views/flashcards.py")


st.header("Weak areas", anchor=False)
card_topics = {
    (card["doc_id"], card["topic"])
    for card in state.database().cards([document.id for document in documents])
}
if overview.weak_areas:
    for number, weak in enumerate(overview.weak_areas[:5], start=1):
        weak_area(number, weak, (weak.doc_id, weak.topic) in card_topics)
elif len(overview.untested) == len(overview.topics):
    st.write("Take a mock exam or study some flashcards, and your weak topics will appear here.")
    st.page_link("views/exam.py", label="Take a mock exam", icon=":material/quiz:")
else:
    st.success("No weak areas in what you have practised so far.", icon=":material/check_circle:")
    if overview.untested:
        names = ", ".join(md(topic.topic) for topic in overview.untested[:4])
        st.markdown(f"Not tested yet: {names}")

left, right = st.columns([3, 2], gap="large")
with left:
    st.header("Exam scores", anchor=False)
    if scores:
        charts.exam_scores(scores)
    else:
        st.write("Your scores will be charted here after your first exam.")
with right:
    st.header("Flashcards", anchor=False)
    if total_cards:
        charts.card_levels(overview.cards)
        st.caption("A card counts as mastered after you know it three times in a row.")
    else:
        st.write("You have no flashcards for this material yet.")
        st.page_link("views/flashcards.py", label="Make some", icon=":material/style:")

st.header("Topics", anchor=False)
charts.topic_table(overview.topics, several)

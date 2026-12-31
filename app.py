"""StudyPilot entry point. Run with:  streamlit run app.py"""

import streamlit as st

from studypilot import config
from ui import sidebar, state, tour
from ui.components import friendly_errors
from ui.theme import apply_theme

config.load_environment()
st.set_page_config(page_title="StudyPilot", page_icon=":material/school:", layout="wide")
apply_theme()

pages = [
    st.Page("views/material.py", title="Your material", icon=":material/folder_open:", default=True),
    st.Page("views/ask.py", title="Ask questions", icon=":material/chat:"),
    st.Page("views/exam.py", title="Mock exam", icon=":material/quiz:"),
    st.Page("views/flashcards.py", title="Flashcards", icon=":material/style:"),
    st.Page("views/revise.py", title="Revise in 10 minutes", icon=":material/timer:"),
    st.Page("views/explain.py", title="Explain it simply", icon=":material/lightbulb:"),
    st.Page("views/dashboard.py", title="Dashboard", icon=":material/monitoring:"),
]

page = st.navigation(pages, position="hidden")  # drawn by the sidebar, under the brand
sidebar.brand_and_links(pages)
with friendly_errors():
    if state.in_demo():
        state.open_demo()
        tour.bar(page.title)
    sidebar.controls()
with friendly_errors():
    page.run()

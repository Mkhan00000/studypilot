"""Study flashcards with spaced repetition, make new ones, and export them to Anki."""

import time

import streamlit as st

from studypilot.flashcards import (
    after_early_review,
    after_review,
    card_level,
    due_cards,
    generate_flashcards,
    next_card,
    to_anki_csv,
)
from ui import state
from ui.components import (
    cite,
    esc,
    friendly_errors,
    key_notice,
    md,
    need_documents,
    page_header,
    page_label,
    plural,
    stats,
)

page_header("Flashcards", "Cards you miss come back in about a minute. Cards you know come back "
                          "after 1, 3, 7, then 16 days.")
documents = need_documents()
doc_ids = [document.id for document in documents]
several = len(documents) > 1
database = state.database()
all_cards = database.cards(doc_ids)


def study_card(card: dict, early: bool) -> None:
    flipped = st.session_state.get("flipped") == card["id"]
    label = esc(page_label(card["doc_id"], card["page"], several))
    if flipped:
        body = (f'<div class="sp-card back"><div class="side"><span>{esc(card["front"])}</span></div>'
                f'<div class="face">{esc(card["back"])}</div>'
                f'<div class="side"><span>{esc(card["topic"])}</span>'
                f'<span class="sp-cite">{label}</span></div></div>')
    else:
        body = (f'<div class="sp-card"><div class="side"><span>Question</span></div>'
                f'<div class="face">{esc(card["front"])}</div>'
                f'<div class="side"><span>{esc(card["topic"])}</span></div></div>')
    st.html(f'<div class="sp-scene">{body}</div>')
    st.html('<p class="sp-keys">Keys: <kbd>Space</kbd> flip <kbd>←</kbd> I don\'t know it '
            '<kbd>→</kbd> I know it <kbd>U</kbd> undo</p>')

    if not flipped:
        if st.button("Show answer", type="primary", width="stretch", shortcut="Space",
                     key=f"flip_{card['id']}"):
            st.session_state["flipped"] = card["id"]
            st.rerun()
        return
    left, right = st.columns(2)
    missed = left.button("I don't know it", width="stretch", shortcut="Left",
                         key=f"miss_{card['id']}", icon=":material/replay:")
    knew = right.button("I know it", type="primary", width="stretch", shortcut="Right",
                        key=f"know_{card['id']}", icon=":material/check:")
    if st.button("Show question", type="tertiary", shortcut="Space", key=f"back_{card['id']}"):
        st.session_state["flipped"] = None
        st.rerun()
    if missed or knew:
        now = time.time()
        if early:
            box, due_at = after_early_review(card, knew, now)
            st.session_state.setdefault("early_done", set()).add(card["id"])
        else:
            box, due_at = after_review(card["box"], knew, now)
        database.update_card(card["id"], box, due_at, knew)
        st.session_state["last_review"] = card  # as it was before this answer
        st.session_state["flipped"] = None
        st.rerun()


def undo_button() -> None:
    """One wrong tap can hide a card for days, so the last answer can be taken back."""
    card = st.session_state.get("last_review")
    if card and st.button("Undo last answer", type="tertiary", icon=":material/undo:", shortcut="U"):
        database.restore_card(card)
        st.session_state.get("early_done", set()).discard(card["id"])
        del st.session_state["last_review"]
        st.session_state["flipped"] = None
        st.rerun()


def study(cards: list[dict]) -> None:
    now = time.time()
    card = next_card(cards, now)
    if card:
        st.session_state.pop("early_done", None)
        st.caption(f"{plural(max(len(due_cards(cards, now)), 1), 'card')} left in this session")
        study_card(card, early=False)
        return

    done = st.session_state.get("early_done")
    remaining = [c for c in cards if c["id"] not in done] if done is not None else []
    if remaining:
        st.caption(f"{plural(len(remaining), 'card')} left in this extra round")
        study_card(min(remaining, key=lambda c: c["due_at"]), early=True)
        return
    with st.container(border=True):
        st.subheader("You are done for now", anchor=False)
        wait = min(c["due_at"] for c in cards) - now
        hours = wait / 3600
        when = "in under an hour" if hours < 1 else (
            f"in {plural(round(hours), 'hour')}" if hours < 36
            else f"in {plural(round(hours / 24), 'day')}")
        st.write(f"The next card is due {when}. Spacing out practice helps you remember longer.")
        if st.button("Practise anyway"):
            st.session_state["early_done"] = set()
            st.rerun()


def make_cards(expanded: bool) -> None:
    with st.expander("Make new cards", expanded=expanded, icon=":material/add:"):
        model = state.llm()
        if model is None:
            key_notice("The sample lectures come with ready-made cards you can study now.",
                       in_demo="Writing new cards needs a free AI key.")
        count = st.slider("How many?", 5, 20, 10, step=5)
        if st.button("Make flashcards", type="primary", disabled=model is None):
            with friendly_errors():
                bar = st.progress(0.0, text="Writing flashcards. Stay on this page, it can take a minute")
                cards = generate_flashcards(
                    model, state.retriever(documents).store.chunks, state.topic_of, count,
                    existing_fronts=[card["front"] for card in all_cards],
                    on_progress=lambda done: bar.progress(
                        done / count, text=f"{done} of {count} cards written"),
                )
                added = database.add_cards(cards)
                st.session_state["cards_note"] = f"Added {plural(added, 'card')}."
                st.rerun()


def browse(cards: list[dict]) -> None:
    with st.expander(f"All cards ({len(cards)})", icon=":material/list:"):
        for card in cards:
            left, right = st.columns([8, 1], vertical_alignment="center")
            left.markdown(f"**{md(card['front'])}**  \n{md(card['back'])} "
                          f"{cite(card['doc_id'], card['page'], several)}")
            if right.button("Delete", key=f"remove_{card['id']}", type="tertiary"):
                database.delete_card(card["id"])
                st.rerun()


def source_of(card: dict) -> tuple[str, str]:
    document = state.document(card["doc_id"])
    return document.short_name, document.page_label(card["page"])


if note := st.session_state.pop("cards_note", None):
    st.toast(note, icon=":material/check:")

if not all_cards:
    st.markdown("**You have no cards for this material yet.**")
    make_cards(expanded=True)
    st.stop()

levels = [card_level(card) for card in all_cards]
stats([(levels.count(level), level) for level in ("new", "learning", "mastered")])

topics = sorted({card["topic"] for card in all_cards})
if st.session_state.get("card_topic") not in topics:
    st.session_state["card_topic"] = None
chosen = st.selectbox("Topic", topics, key="card_topic", placeholder="All topics")
cards = [card for card in all_cards if chosen in (None, card["topic"])]

study(cards)
undo_button()
st.space("small")
make_cards(expanded=False)
browse(cards)
st.download_button(
    f"Export {plural(len(cards), 'card')} for Anki (CSV)",
    to_anki_csv(cards, source_of).encode("utf-8"),
    file_name="studypilot_flashcards.csv",
    mime="text/csv",
    icon=":material/download:",
    help="In Anki choose File, then Import, and pick this file.",
    on_click="ignore",
)

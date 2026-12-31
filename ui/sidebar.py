"""The sidebar: brand, choice of material and AI model status."""

from __future__ import annotations

import streamlit as st

from studypilot import config
from studypilot.errors import StudyPilotError

from . import state
from .components import md
from .theme import dark_mode_switch

_IN_APP_PROVIDERS = ("groq", "gemini")


def brand_and_links(pages: list) -> None:
    with st.sidebar:
        st.html('<div class="sp-brand">Study<span>Pilot</span></div>')
        with st.container(gap="xxsmall", key="nav"):
            for page in pages:
                st.page_link(page)


def controls() -> None:
    with st.sidebar:
        _material_picker()
        _model_status()
        dark_mode_switch()


def _material_picker() -> None:
    documents = state.library().list()
    if not documents:
        return
    names = {document.id: document.short_name for document in documents}
    options = [document.id for document in documents]
    if len(options) > 1:
        options.insert(0, state.EVERYTHING)
        names[state.EVERYTHING] = "All my material"
    if (pending := st.session_state.pop("pending_studying", None)) in options:
        st.session_state["studying"] = pending  # a file that was just added
    if st.session_state.get("studying") not in options:
        st.session_state["studying"] = options[0]
    st.selectbox("Studying", options, format_func=names.get, key="studying")


def _model_status() -> None:
    settings = state.llm_settings()
    if settings.is_ready:
        label, css = f"{settings.provider.label} connected", "sp-status on"
    elif state.in_demo():
        label, css = "Demo, no AI key needed", "sp-status on"
    else:
        label, css = "No AI model connected", "sp-status"
    st.html(f'<div class="{css}"><i></i>{label}</div>')
    with st.popover("AI model", icon=":material/tune:", width="stretch"):
        _model_form(settings)


def _model_form(settings: config.LLMSettings) -> None:
    st.markdown("**Connect a free AI model**")
    provider_name = st.radio(
        "Provider",
        _IN_APP_PROVIDERS,
        index=1 if settings.provider.name == "gemini" else 0,
        format_func=lambda name: config.PROVIDERS[name].label,
        horizontal=True,
    )
    provider = config.PROVIDERS[provider_name]
    key = st.text_input(f"{provider.label} API key", type="password", placeholder="Paste your key")
    keep = "" if config.is_multiuser() else " To keep it for next time, put it in the .env file."
    st.caption(
        f"[Get a free key]({provider.key_url}). It stays in this browser session and is "
        f"never saved.{keep}"
    )
    st.caption(
        f"Privacy: your questions and the parts of your files needed to answer them are sent to "
        f"{provider.label}. Without an AI model, nothing is sent."
    )
    if st.button("Connect", type="primary", disabled=not key.strip()):
        try:
            with st.spinner("Testing the key"):
                state.test_key(provider_name, key.strip())
        except StudyPilotError as error:
            st.error(md(str(error)))  # a key that already works stays connected
        else:
            st.session_state["llm_provider"] = provider_name
            st.session_state["llm_key"] = key.strip()
            st.rerun()
    if st.session_state.get("llm_key") and st.button("Disconnect"):
        del st.session_state["llm_provider"], st.session_state["llm_key"]
        st.rerun()

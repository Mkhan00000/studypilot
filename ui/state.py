"""What the current visitor has open: their files, database, AI model and selection."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import streamlit as st

from studypilot import config, demo
from studypilot.embeddings import LocalEmbedder
from studypilot.library import DocumentInfo, Library
from studypilot.llm import LLM, OpenAICompatibleLLM
from studypilot.quota import HourlyQuota, SharedLLM
from studypilot.retrieval import Retriever
from studypilot.spaces import open_space, remove_old_spaces
from studypilot.storage import Database

EVERYTHING = "everything"
# Everything else in the session belongs to one workspace, so it is dropped on a change.
_KEPT_IN_SESSION = ("space", "llm_provider", "llm_key", "_llm", "_llm_settings")


# --- Workspace --------------------------------------------------------------------------
def workspace() -> Path:
    """Where the open files and scores live. The demo has its own place."""
    if not in_demo():
        return _own_space()
    if st.query_params.get("demo") != "1":
        st.query_params["demo"] = "1"  # so a refresh, or a shared link, opens the demo too
    return _own_space() / "demo"


def _own_space() -> Path:
    """Where this visitor's data lives.

    On your own computer there is one workspace. On a public site each visitor gets a
    private one, named by a long random code in the page address.
    """
    if not config.is_multiuser():
        return config.data_dir() / "default"
    root = config.data_dir() / "spaces"
    _clean_up(str(root))
    code = st.session_state.get("space") or st.query_params.get("space", "")
    folder = open_space(root, code)
    st.session_state["space"] = folder.name
    if st.query_params.get("space") != folder.name:
        st.query_params["space"] = folder.name
    return folder


# --- Demo ---------------------------------------------------------------------------------
def in_demo() -> bool:
    if "demo" not in st.session_state:
        st.session_state["demo"] = st.query_params.get("demo") == "1"
    return st.session_state["demo"]


def open_demo() -> None:
    demo.open_demo(workspace(), _LazyEmbedder())


def start_demo() -> None:
    _change_workspace(to_demo=True)
    demo.restart_demo(workspace())


def leave_demo() -> None:
    _change_workspace(to_demo=False)
    st.query_params.pop("demo", None)


def _change_workspace(to_demo: bool) -> None:
    for name in list(st.session_state):
        if name not in _KEPT_IN_SESSION:
            del st.session_state[name]
    st.session_state["demo"] = to_demo


@st.cache_resource(ttl=3600, show_spinner=False)
def _clean_up(root: str) -> int:
    return remove_old_spaces(Path(root))  # the cache makes this run once an hour


@st.cache_resource(show_spinner="Loading the local search model. The first time takes a minute")
def _embedder() -> LocalEmbedder:
    return LocalEmbedder()


class _LazyEmbedder:
    """Loads the model only when something needs it, so pages open instantly."""

    def embed_documents(self, texts):
        saved = demo.saved_vectors(texts)  # the sample lectures need no model at all
        return _embedder().embed_documents(texts) if saved is None else saved

    def embed_query(self, text):
        return _embedder().embed_query(text)


def library() -> Library:
    return Library(workspace() / "docs", _LazyEmbedder())


def database() -> Database:
    return Database(workspace() / "studypilot.db")


# --- Documents ----------------------------------------------------------------------------
def document(doc_id: str) -> DocumentInfo | None:
    return library().get(doc_id)


def active_documents() -> list[DocumentInfo]:
    """The documents chosen under "Studying" in the sidebar."""
    documents = library().list()
    chosen = st.session_state.get("studying", EVERYTHING)
    return [d for d in documents if d.id == chosen] or documents


def topic_of(doc_id: str, page: int) -> str:
    found = document(doc_id)
    return found.topic_of(page) if found else "General"


def retriever(documents: list[DocumentInfo]) -> Retriever:
    return _retriever(str(library().folder), tuple(sorted(d.id for d in documents)))


@st.cache_resource(show_spinner=False, max_entries=16)
def _retriever(folder: str, doc_ids: tuple[str, ...]) -> Retriever:
    source = Library(Path(folder), _LazyEmbedder())
    return Retriever(source.store(list(doc_ids)), source.embedder)


def delete_document(doc_id: str) -> None:
    """Remove a file, everything learned from it, and the copy held in memory."""
    library().delete(doc_id)
    database().forget_document(doc_id)
    _retriever.clear()
    for name in ("explanation", "last_review", "just_added", "failed_question"):
        st.session_state.pop(name, None)


# --- Time ----------------------------------------------------------------------------------
def local_time(timestamp: float) -> datetime:
    """The time on the visitor's own clock. A public server usually runs on UTC."""
    try:
        return datetime.fromtimestamp(timestamp, ZoneInfo(st.context.timezone))
    except (TypeError, ValueError, KeyError, OSError):  # the browser did not say, or oddly
        return datetime.fromtimestamp(timestamp)


# --- AI model -------------------------------------------------------------------------------
def llm_settings() -> config.LLMSettings:
    """A key typed in the sidebar is kept in this browser session only."""
    return config.get_llm_settings(
        st.session_state.get("llm_provider"), st.session_state.get("llm_key")
    )


def llm() -> LLM | None:
    settings = llm_settings()
    if not settings.is_ready:
        return None
    if st.session_state.get("_llm_settings") != settings:
        st.session_state["_llm"] = OpenAICompatibleLLM(settings)
        st.session_state["_llm_settings"] = settings
    model = st.session_state["_llm"]
    if config.is_multiuser() and not st.session_state.get("llm_key"):
        return SharedLLM(model, _shared_quota(), _own_space().name)  # the site owner's key
    return model


@st.cache_resource
def _shared_quota() -> HourlyQuota:
    return HourlyQuota(config.SHARED_REQUESTS_PER_VISITOR, config.SHARED_REQUESTS_TOTAL)


def test_key(provider_name: str, key: str) -> None:
    """Make one tiny request. Raises a clear error if the key does not work."""
    model = OpenAICompatibleLLM(config.get_llm_settings(provider_name, key))
    model.chat("Reply with the word ready.", [{"role": "user", "content": "Are you ready?"}],
               max_tokens=200)

"""The student's uploaded files: add, list, open and delete.

Adding a file runs the whole pipeline: extract -> chunk -> embed -> save.
Each document gets its own folder, and `info.json` is written last, so a folder
without it is an interrupted upload and is ignored.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from . import config
from .chunking import Chunk, chunk_pages
from .embeddings import Embedder
from .errors import LibraryFullError
from .extraction import ExtractedDocument, Page, extract
from .llm import LLM
from .topics import (
    Topic,
    ask_for_topics,
    find_topics,
    titles_are_good,
    topic_for_page,
    topics_from_headings,
)
from .vector_store import VectorStore

INFO_FILE = "info.json"
EMBED_BATCH = 16
Progress = Callable[[float, str], None]


@dataclass(frozen=True)
class DocumentInfo:
    id: str
    name: str
    kind: str
    unit: str  # "page" or "slide"
    total_pages: int
    pages_without_text: int
    word_count: int
    reading_minutes: int
    chunk_count: int
    added_at: float
    topics: list[Topic]
    rough_topics: bool = False  # guessed from poor titles, so the AI could do better

    @property
    def short_name(self) -> str:
        return self.name.rsplit(".", 1)[0]

    def topic_of(self, page: int) -> str:
        return topic_for_page(self.topics, page)

    def page_label(self, page: int) -> str:
        return f"slide {page}" if self.unit == "slide" else f"p. {page}"


def document_id(data: bytes) -> str:
    """The same file always gets the same id, whatever it is called."""
    return hashlib.sha256(data).hexdigest()[:16]


def _free_name(name: str, taken: set[str]) -> str:
    """'notes.pdf' becomes 'notes (2).pdf' when another file already has that name."""
    stem, _dot, extension = name.rpartition(".")
    candidate, number = name, 2
    while candidate in taken:
        candidate, number = f"{stem} ({number}).{extension}", number + 1
    return candidate


class Library:
    def __init__(self, folder: Path, embedder: Embedder):
        self.folder = folder
        self.embedder = embedder
        folder.mkdir(parents=True, exist_ok=True)

    def add(
        self,
        file_name: str,
        data: bytes,
        llm: LLM | None = None,
        on_progress: Progress = lambda fraction, message: None,
    ) -> DocumentInfo:
        """Process a file and save it. Uploading the same file twice is harmless."""
        doc_id = document_id(data)
        existing = self.get(doc_id)
        if existing:
            on_progress(1.0, "Already in your library")
            return existing
        others = self.list()
        if len(others) >= config.limits().files:
            raise LibraryFullError(
                f"Your library is full ({config.limits().files} files). Delete a file you no "
                "longer need, then upload this one again."
            )

        on_progress(0.05, "Reading the file")
        document = extract(file_name, data)
        document = replace(document, name=_free_name(document.name, {d.name for d in others}))
        on_progress(0.25, f"Read {document.total_pages} {document.unit}s. Splitting the text")
        chunks = chunk_pages(document.pages, doc_id)
        vectors = self._embed(chunks, on_progress)
        on_progress(0.9, "Finding the topics")
        info = self._describe(doc_id, document, chunks, find_topics(document.pages, llm))

        VectorStore(chunks, vectors).save(self.folder / doc_id)
        self._save_info(info)
        on_progress(1.0, "Ready")
        return info

    def improve_topics(self, doc_id: str, llm: LLM) -> DocumentInfo:
        """Let the AI group the pages of a file that was added before an AI was connected."""
        starts: dict[int, str] = {}
        for chunk in self.store([doc_id]).chunks:
            starts.setdefault(chunk.page, chunk.text)
        topics = ask_for_topics([Page(number, text) for number, text in starts.items()], llm)
        info = replace(self.get(doc_id), topics=topics, rough_topics=False)
        self._save_info(info)
        return info

    def _save_info(self, info: DocumentInfo) -> None:
        """Write to a spare file first, so an interruption cannot leave half a record."""
        spare = self.folder / info.id / f"{INFO_FILE}.new"
        text = json.dumps(asdict(info), ensure_ascii=False, indent=2)
        spare.write_text(text, encoding="utf-8")
        spare.replace(self.folder / info.id / INFO_FILE)

    def list(self) -> list[DocumentInfo]:
        """Every finished document, newest first."""
        documents = [self.get(path.name) for path in self.folder.iterdir() if path.is_dir()]
        return sorted((d for d in documents if d), key=lambda d: d.added_at, reverse=True)

    def get(self, doc_id: str) -> DocumentInfo | None:
        try:
            record = json.loads((self.folder / doc_id / INFO_FILE).read_text(encoding="utf-8"))
            record["topics"] = [Topic(**topic) for topic in record["topics"]]
            return DocumentInfo(**record)
        except (OSError, ValueError, TypeError, KeyError):
            return None  # missing, or left half-written by an interrupted upload

    def store(self, doc_ids: list[str]) -> VectorStore:
        """One searchable store covering all the given documents."""
        return VectorStore.merge([VectorStore.load(self.folder / doc_id) for doc_id in doc_ids])

    def delete(self, doc_id: str) -> None:
        folder = self.folder / doc_id
        if doc_id and folder.parent == self.folder and folder.is_dir():
            (folder / INFO_FILE).unlink(missing_ok=True)  # hides it even if a file is locked
            shutil.rmtree(folder, ignore_errors=True)

    def _embed(self, chunks: list[Chunk], on_progress: Progress):
        import numpy as np

        texts = [chunk.text_for_embedding() for chunk in chunks]
        parts = []
        for start in range(0, len(texts), EMBED_BATCH):
            parts.append(self.embedder.embed_documents(texts[start : start + EMBED_BATCH]))
            done = min(start + EMBED_BATCH, len(texts))
            on_progress(0.3 + 0.6 * done / len(texts), f"Embedding part {done} of {len(texts)}")
        return np.vstack(parts)

    @staticmethod
    def _describe(
        doc_id: str, document: ExtractedDocument, chunks: list[Chunk], topics: list[Topic]
    ) -> DocumentInfo:
        return DocumentInfo(
            id=doc_id,
            name=document.name,
            kind=document.kind,
            unit=document.unit,
            total_pages=document.total_pages,
            pages_without_text=document.pages_without_text,
            word_count=document.word_count,
            reading_minutes=document.reading_minutes,
            chunk_count=len(chunks),
            added_at=time.time(),
            topics=topics,
            rough_topics=topics == topics_from_headings(document.pages)
            and not titles_are_good(document.pages),
        )

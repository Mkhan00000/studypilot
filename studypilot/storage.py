"""Progress data in one SQLite file: questions, exams, flashcards and explanations."""

from __future__ import annotations

import json
import sqlite3
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY, asked_at REAL NOT NULL, question TEXT NOT NULL,
    found INTEGER NOT NULL, doc_ids TEXT
);
CREATE TABLE IF NOT EXISTS question_pages (
    question_id INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
    doc_id TEXT NOT NULL, topic TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chat (
    id INTEGER PRIMARY KEY, doc_ids TEXT NOT NULL, answer TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS exams (
    id INTEGER PRIMARY KEY, created_at REAL NOT NULL, submitted_at REAL,
    difficulty TEXT NOT NULL, doc_ids TEXT NOT NULL, questions TEXT NOT NULL,
    answers TEXT, results TEXT, earned REAL, possible REAL
);
CREATE TABLE IF NOT EXISTS topic_results (
    exam_id INTEGER NOT NULL REFERENCES exams(id) ON DELETE CASCADE,
    at REAL NOT NULL, doc_id TEXT NOT NULL, topic TEXT NOT NULL, page INTEGER NOT NULL,
    earned REAL NOT NULL, possible REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS cards (
    id INTEGER PRIMARY KEY, doc_id TEXT NOT NULL, front TEXT NOT NULL, back TEXT NOT NULL,
    page INTEGER NOT NULL, topic TEXT NOT NULL, box INTEGER NOT NULL DEFAULT 1,
    due_at REAL NOT NULL, reviews INTEGER NOT NULL DEFAULT 0, last_knew INTEGER,
    UNIQUE (doc_id, front)
);
CREATE TABLE IF NOT EXISTS revision_sheets (doc_id TEXT PRIMARY KEY, sheet TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS explanations (
    id INTEGER PRIMARY KEY, at REAL NOT NULL, title TEXT NOT NULL, doc_id TEXT, topic TEXT
);
"""


class Database:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            connection.executescript(SCHEMA)
            columns = {row["name"] for row in connection.execute("PRAGMA table_info(questions)")}
            if "doc_ids" not in columns:  # a database made by version 1
                connection.execute("ALTER TABLE questions ADD COLUMN doc_ids TEXT")

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        """A short-lived connection. Saves on success, undoes everything on error."""
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def rows(self, sql: str, values: tuple = ()) -> list[dict]:
        with self.connect() as connection:
            return [dict(row) for row in connection.execute(sql, values)]

    # --- Questions and explanations --------------------------------------------
    def log_question(
        self, question: str, found: bool, topics: list[tuple[str, str]], doc_ids: list[str] = ()
    ) -> None:
        """`topics` is a list of (doc_id, topic) pairs that the answer cited."""
        with self.connect() as connection:
            question_id = connection.execute(
                "INSERT INTO questions (asked_at, question, found, doc_ids) VALUES (?, ?, ?, ?)",
                (time.time(), question, int(found), json.dumps(list(doc_ids))),
            ).lastrowid
            connection.executemany(
                "INSERT INTO question_pages VALUES (?, ?, ?)",
                [(question_id, doc_id, topic) for doc_id, topic in dict.fromkeys(topics)],
            )

    def questions(self) -> list[dict]:
        """Each question with the files it was about: those cited, or else those searched."""
        rows = self.rows(
            "SELECT q.found, q.doc_ids, GROUP_CONCAT(DISTINCT p.doc_id) AS cited FROM questions q "
            "LEFT JOIN question_pages p ON p.question_id = q.id GROUP BY q.id"
        )
        return [
            {
                "found": row["found"],
                "doc_ids": row["cited"].split(",") if row["cited"]
                else json.loads(row["doc_ids"] or "[]"),
            }
            for row in rows
        ]

    def chat(self, doc_ids: list[str], last: int = 30) -> list[dict]:
        """The conversation about these documents, oldest first."""
        found = self.rows(
            "SELECT answer FROM chat WHERE doc_ids = ? ORDER BY id DESC LIMIT ?",
            (json.dumps(sorted(doc_ids)), last),
        )
        return [json.loads(row["answer"]) for row in reversed(found)]

    def add_to_chat(self, doc_ids: list[str], answer: dict) -> None:
        with self.connect() as connection:
            connection.execute(
                "INSERT INTO chat (doc_ids, answer) VALUES (?, ?)",
                (json.dumps(sorted(doc_ids)), json.dumps(answer)),
            )

    def clear_chat(self, doc_ids: list[str]) -> None:
        with self.connect() as connection:
            connection.execute("DELETE FROM chat WHERE doc_ids = ?", (json.dumps(sorted(doc_ids)),))

    def log_explanation(self, title: str, doc_id: str | None, topic: str | None) -> None:
        with self.connect() as connection:
            connection.execute(
                "INSERT INTO explanations (at, title, doc_id, topic) VALUES (?, ?, ?, ?)",
                (time.time(), title, doc_id, topic),
            )

    # --- Exams -------------------------------------------------------------------
    def save_exam(self, doc_ids: list[str], difficulty: str, questions: list[dict]) -> int:
        with self.connect() as connection:
            return connection.execute(
                "INSERT INTO exams (created_at, difficulty, doc_ids, questions) VALUES (?, ?, ?, ?)",
                (time.time(), difficulty, json.dumps(sorted(doc_ids)), json.dumps(questions)),
            ).lastrowid

    def save_answers(self, exam_id: int, answers: list) -> None:
        """Keep the answers given so far, so a refresh or a locked phone loses nothing."""
        with self.connect() as connection:
            connection.execute(
                "UPDATE exams SET answers = ? WHERE id = ? AND submitted_at IS NULL",
                (json.dumps(answers), exam_id),
            )

    def submit_exam(
        self, exam_id: int, answers: list, results: list[dict], topic_rows: list[dict],
        at: float | None = None,
    ) -> bool:
        """Record a finished exam. Returns False if it was already submitted."""
        now = time.time() if at is None else at
        earned = sum(result["earned"] for result in results)
        possible = sum(result["possible"] for result in results)
        with self.connect() as connection:
            updated = connection.execute(
                "UPDATE exams SET submitted_at = ?, answers = ?, results = ?, earned = ?, "
                "possible = ? WHERE id = ? AND submitted_at IS NULL",
                (now, json.dumps(answers), json.dumps(results), earned, possible, exam_id),
            ).rowcount
            if updated:
                connection.executemany(
                    "INSERT INTO topic_results VALUES (?, ?, ?, ?, ?, ?, ?)",
                    [
                        (exam_id, now, row["doc_id"], row["topic"], row["page"],
                         row["earned"], row["possible"])
                        for row in topic_rows
                    ],
                )
            return bool(updated)

    def get_exam(self, exam_id: int) -> dict | None:
        found = self.rows("SELECT * FROM exams WHERE id = ?", (exam_id,))
        return _decode_exam(found[0]) if found else None

    def open_exam(self, doc_ids: list[str]) -> dict | None:
        """The newest unfinished exam for these documents, so a refresh loses nothing."""
        found = self.rows(
            "SELECT * FROM exams WHERE submitted_at IS NULL AND doc_ids = ? "
            "ORDER BY id DESC LIMIT 1",
            (json.dumps(sorted(doc_ids)),),
        )
        return _decode_exam(found[0]) if found else None

    def unfinished_exams(self) -> list[dict]:
        found = self.rows("SELECT * FROM exams WHERE submitted_at IS NULL ORDER BY id DESC")
        return [_decode_exam(row) for row in found]

    def discard_exam(self, exam_id: int) -> None:
        with self.connect() as connection:
            connection.execute(
                "DELETE FROM exams WHERE id = ? AND submitted_at IS NULL", (exam_id,)
            )

    def finished_exams(self) -> list[dict]:
        found = self.rows(
            "SELECT * FROM exams WHERE submitted_at IS NOT NULL ORDER BY submitted_at"
        )
        return [_decode_exam(row) for row in found]

    # --- Flashcards ----------------------------------------------------------------
    def add_cards(self, cards: list[dict]) -> int:
        """Save new cards. A card with the same front is skipped. Returns how many were new."""
        now = time.time()
        with self.connect() as connection:
            before = connection.total_changes
            connection.executemany(
                "INSERT OR IGNORE INTO cards (doc_id, front, back, page, topic, due_at) "
                "VALUES (:doc_id, :front, :back, :page, :topic, :due_at)",
                [{**card, "due_at": now} for card in cards],
            )
            return connection.total_changes - before

    def cards(self, doc_ids: list[str]) -> list[dict]:
        if not doc_ids:
            return []
        marks = ",".join("?" * len(doc_ids))
        return self.rows(f"SELECT * FROM cards WHERE doc_id IN ({marks}) ORDER BY id", (*doc_ids,))

    def update_card(self, card_id: int, box: int, due_at: float, knew: bool) -> None:
        with self.connect() as connection:
            connection.execute(
                "UPDATE cards SET box = ?, due_at = ?, last_knew = ?, reviews = reviews + 1 "
                "WHERE id = ?",
                (box, due_at, int(knew), card_id),
            )

    def restore_card(self, card: dict) -> None:
        """Put a card back exactly as it was before the last answer."""
        with self.connect() as connection:
            connection.execute(
                "UPDATE cards SET box = :box, due_at = :due_at, last_knew = :last_knew, "
                "reviews = :reviews WHERE id = :id",
                card,
            )

    def rename_topics(
        self, doc_id: str, topic_of: Callable[[int], str], renamed: dict[str, str]
    ) -> None:
        """Topic names changed. A row with a page looks it up; others follow their old name."""
        with self.connect() as connection:
            for table in ("cards", "topic_results"):
                pages = connection.execute(
                    f"SELECT DISTINCT page FROM {table} WHERE doc_id = ?", (doc_id,)).fetchall()
                connection.executemany(
                    f"UPDATE {table} SET topic = ? WHERE doc_id = ? AND page = ?",
                    [(topic_of(row["page"]), doc_id, row["page"]) for row in pages])
            for table in ("question_pages", "explanations"):
                rows = connection.execute(
                    f"SELECT rowid AS number, topic FROM {table} WHERE doc_id = ?", (doc_id,)
                ).fetchall()
                connection.executemany(
                    f"UPDATE {table} SET topic = ? WHERE rowid = ?",
                    [(renamed.get(row["topic"], row["topic"]), row["number"]) for row in rows])

    def delete_card(self, card_id: int) -> None:
        with self.connect() as connection:
            connection.execute("DELETE FROM cards WHERE id = ?", (card_id,))

    # --- Revision sheets --------------------------------------------------------------
    def save_revision_sheet(self, doc_id: str, sheet: dict) -> None:
        with self.connect() as connection:
            connection.execute("INSERT OR REPLACE INTO revision_sheets VALUES (?, ?)",
                               (doc_id, json.dumps(sheet)))

    def revision_sheet(self, doc_id: str) -> dict | None:
        found = self.rows("SELECT sheet FROM revision_sheets WHERE doc_id = ?", (doc_id,))
        return json.loads(found[0]["sheet"]) if found else None

    # --- Removing a document -----------------------------------------------------------
    def forget_document(self, doc_id: str) -> None:
        """Delete everything recorded about one document. Exam scores stay as history."""
        with self.connect() as connection:
            for table in ("cards", "topic_results", "question_pages", "explanations", "revision_sheets"):
                connection.execute(f"DELETE FROM {table} WHERE doc_id = ?", (doc_id,))
            connection.execute(
                "DELETE FROM exams WHERE submitted_at IS NULL AND doc_ids LIKE ?",
                (f'%"{doc_id}"%',),
            )
            connection.execute("DELETE FROM chat WHERE doc_ids LIKE ?", (f'%"{doc_id}"%',))


def _decode_exam(row: dict) -> dict:
    for name in ("doc_ids", "questions", "answers", "results"):
        row[name] = json.loads(row[name]) if row[name] else None
    return row

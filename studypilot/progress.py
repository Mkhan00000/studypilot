"""Turn saved activity into the dashboard: totals, topic mastery and weak areas."""

from __future__ import annotations

from dataclasses import dataclass, field

from .flashcards import card_level
from .library import DocumentInfo
from .storage import Database

RECENT_EXAMS = 3  # only the latest exams on a topic count, so improvement shows quickly
CARD_WEIGHT = 0.5  # saying "I know it" is weaker evidence than answering a question
WEAK_BELOW = 0.7


@dataclass
class TopicProgress:
    doc_id: str
    doc_name: str
    topic: str
    pages: list[int]
    earned: float = 0.0
    possible: float = 0.0
    cards_reviewed: int = 0
    cards_known: int = 0
    questions_asked: int = 0
    explanations: int = 0
    missed_pages: list[int] = field(default_factory=list)  # where exam points were lost

    @property
    def is_covered(self) -> bool:
        """The student has done something with this topic."""
        return bool(
            self.possible or self.cards_reviewed or self.questions_asked or self.explanations
        )

    @property
    def mastery(self) -> float | None:
        """0 to 1, or None when the student has not been tested on it yet."""
        weight = self.possible + CARD_WEIGHT * self.cards_reviewed
        if not weight:
            return None
        return (self.earned + CARD_WEIGHT * self.cards_known) / weight

    @property
    def is_weak(self) -> bool:
        return self.mastery is not None and self.mastery < WEAK_BELOW

    @property
    def reason(self) -> str:
        """Everything the mastery number is made of, in words."""
        parts = []
        if self.possible:
            word = "point" if self.possible == 1 else "points"
            parts.append(f"{self.earned:g} of {self.possible:g} exam {word}")
        if self.cards_reviewed:
            word = "flashcard" if self.cards_reviewed == 1 else "flashcards"
            parts.append(f"{self.cards_known} of {self.cards_reviewed} {word} known")
        return " and ".join(parts)

    @property
    def pages_to_revise(self) -> list[int]:
        return self.missed_pages or self.pages


@dataclass(frozen=True)
class Overview:
    topics: list[TopicProgress]
    questions_asked: int
    questions_answered: int
    exam_scores: list[dict]  # {"at", "percent", "difficulty", "questions"}
    cards: dict[str, int]  # how many are "new", "learning" and "mastered"

    @property
    def topics_covered(self) -> int:
        return sum(topic.is_covered for topic in self.topics)

    @property
    def weak_areas(self) -> list[TopicProgress]:
        """Weakest first. When two are equal, the one with more evidence comes first."""
        weak = [topic for topic in self.topics if topic.is_weak]
        return sorted(weak, key=lambda t: (t.mastery, -(t.possible + t.cards_reviewed)))

    @property
    def untested(self) -> list[TopicProgress]:
        return [topic for topic in self.topics if topic.mastery is None]


def build_overview(
    database: Database, documents: list[DocumentInfo], everything: bool = True
) -> Overview:
    """With `everything`, scores and questions about deleted files still count."""
    chosen = {document.id for document in documents}

    def is_about_these(doc_ids) -> bool:
        return everything or not chosen.isdisjoint(doc_ids)

    by_id = {document.id: document for document in documents}
    topics = {
        (document.id, topic.name): TopicProgress(
            document.id, document.short_name, topic.name, topic.pages
        )
        for document in documents
        for topic in document.topics
    }

    # Newest first, so the first RECENT_EXAMS exams seen for a topic are the latest.
    exams_seen: dict[tuple[str, str], list[int]] = {}
    for row in database.rows("SELECT * FROM topic_results ORDER BY at DESC, exam_id DESC"):
        document = by_id.get(row["doc_id"])
        # By page, because an exam started before the topics were improved has old names.
        key = (row["doc_id"], document.topic_of(row["page"]) if document else row["topic"])
        if key not in topics:
            continue
        seen = exams_seen.setdefault(key, [])
        if row["exam_id"] not in seen:
            if len(seen) == RECENT_EXAMS:
                continue
            seen.append(row["exam_id"])
        topic = topics[key]
        topic.earned += row["earned"]
        topic.possible += row["possible"]
        if row["earned"] < row["possible"] and row["page"] not in topic.missed_pages:
            topic.missed_pages = sorted([*topic.missed_pages, row["page"]])

    cards = database.cards([document.id for document in documents])
    levels = {"new": 0, "learning": 0, "mastered": 0}
    for card in cards:
        levels[card_level(card)] += 1
        topic = topics.get((card["doc_id"], card["topic"]))
        if topic and card["reviews"]:
            topic.cards_reviewed += 1
            topic.cards_known += int(card["last_knew"] == 1)

    for table, name in (("question_pages", "questions_asked"), ("explanations", "explanations")):
        for row in database.rows(
            f"SELECT doc_id, topic, COUNT(*) AS n FROM {table} GROUP BY doc_id, topic"
        ):
            topic = topics.get((row["doc_id"], row["topic"]))
            if topic:
                setattr(topic, name, row["n"])

    asked = [question for question in database.questions() if is_about_these(question["doc_ids"])]
    scores = [
        {
            "at": exam["submitted_at"],
            "percent": round(100 * exam["earned"] / exam["possible"]) if exam["possible"] else 0,
            "difficulty": exam["difficulty"],
            "questions": len(exam["questions"]),
        }
        for exam in database.finished_exams()
        if is_about_these({question["doc_id"] for question in exam["questions"]})
    ]
    answered = sum(question["found"] for question in asked)
    return Overview(list(topics.values()), len(asked), answered, scores, levels)

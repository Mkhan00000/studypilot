"""Answer questions from the uploaded material, with citations checked in code (RAG).

The steps: make a follow-up question complete -> retrieve chunks -> ask the model ->
check every citation -> return the answer, or an honest "not in your material".
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

from . import config, prompts
from .chunking import Chunk
from .errors import LLMError
from .generation import check_source, normalise_label
from .keyword_search import tokenize
from .llm import LLM
from .retrieval import Retriever

HISTORY_TURNS = 3
MAX_QUESTION_CHARS = 2000

# A message with one of these words points back at the conversation.
_POINTS_BACK = frozenset(
    "it its that this these those they them their he she one ones again more another other else "
    "example examples first second third last next same both above earlier previous before "
    "simpler simplify simply shorter longer".split()
)

# "List all the ways to prevent overfitting": the answer is spread over many pages.
_ASKS_FOR_ALL = re.compile(r"\b(?:all|every|each|list)\b", re.IGNORECASE)

# A checked citation inside an answer looks like ⟦2⟧, meaning citations[2 - 1].
CITATION_MARK = re.compile(r"⟦(\d+)⟧")

# Accepts [S1], [S1, S3], (S2) and the 【S1】 style that some models prefer.
_LABELS = r"\s*(?:sources?\s*)?(S\s?\d+(?:\s*(?:[,;&]|and)+\s*S?\s?\d+)*)"
_CITATION = re.compile(rf"\s*[\[(【]{_LABELS}[^\])】\n]{{0,15}}[\])】]", re.IGNORECASE)
# Round brackets are ambiguous when the lecture has its own S1: "Simple Storage Service (S3)".
_STRICT_CITATION = re.compile(rf"\s*[\[【]{_LABELS}[^\]】\n]{{0,15}}[\]】]", re.IGNORECASE)


@dataclass(frozen=True)
class Citation:
    doc_id: str
    page: int
    snippet: str


@dataclass(frozen=True)
class Answer:
    question: str
    text: str
    found: bool
    citations: list[Citation] = field(default_factory=list)
    closest: list[Citation] = field(default_factory=list)  # shown when nothing was found

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, saved: dict) -> Answer:
        lists = {name: [Citation(**c) for c in saved[name]] for name in ("citations", "closest")}
        return cls(**{**saved, **lists})


def answer_question(
    llm: LLM,
    retriever: Retriever,
    question: str,
    history: list[tuple[str, str]] | None = None,
) -> Answer:
    """`history` is a list of earlier (question, answer) pairs, oldest first."""
    question = question.strip()[:MAX_QUESTION_CHARS]
    recent = (history or [])[-HISTORY_TURNS:]
    search_question = make_standalone(llm, recent, question) if recent else question

    wide = _ASKS_FOR_ALL.search(search_question)
    hits = retriever.search(search_question, top_k=config.TOP_K_FOR_LISTS if wide else config.TOP_K)
    if not hits:
        return Answer(question, "", found=False)  # clearly unrelated: no need to ask the model
    chunks = [hit.chunk for hit in hits]

    messages = [{"role": "user", "content": prompts.qa_request(search_question, chunks)}]
    reply = llm.chat(prompts.QA_SYSTEM, messages, temperature=0.0)
    if is_not_found(reply) and (reworded := in_lecture_terms(llm, search_question, chunks)):
        messages = [{"role": "user", "content": prompts.qa_request(search_question, chunks, reworded)}]
        reply = llm.chat(prompts.QA_SYSTEM, messages, temperature=0.0)
    if not is_not_found(reply) and not _cited_numbers(reply, chunks):
        messages += [
            {"role": "assistant", "content": reply},
            {"role": "user", "content": prompts.QA_CITATION_REMINDER},
        ]
        reply = llm.chat(prompts.QA_SYSTEM, messages, temperature=0.0)

    # An answer that still cites nothing cannot be checked, so it is not shown.
    if is_not_found(reply) or not _cited_numbers(reply, chunks):
        return Answer(question, "", found=False, closest=passages(chunks[:3]))
    text, citations = resolve_citations(reply, chunks)
    return Answer(question, text, found=True, citations=citations)


def make_standalone(llm: LLM, history: list[tuple[str, str]], question: str) -> str:
    """Turn "why is that?" into a full question, because search needs the real words.

    A small model turned "Who won the World Cup?" back into the question before it, and the
    app then answered the wrong question. So when a message makes sense alone, its rewrite
    must keep the student's words and must not bring back an earlier question.
    """
    in_own_words = question if _stands_alone(question) else f"{history[-1][0]} {question}"
    try:
        rewritten = llm.chat(
            prompts.REWRITE_SYSTEM,
            [{"role": "user", "content": prompts.rewrite_request(history, question)}],
            max_tokens=400,
            temperature=0.0,
        ).strip().strip('"')
    except LLMError:
        return in_own_words  # good enough to search with
    is_other_question = _stands_alone(question) and (
        not _shares_words(question, rewritten)
        or any(normalise_label(asked) in normalise_label(rewritten) for asked, _answer in history)
    )
    usable = 0 < len(rewritten) <= 600 and "\n" not in rewritten and not is_other_question
    return rewritten if usable else in_own_words


def _stands_alone(question: str) -> bool:
    points_back = _POINTS_BACK & set(re.findall(r"[a-z]+", question.lower()))
    return bool(tokenize(question)) and not points_back


def _shares_words(question: str, rewritten: str) -> bool:
    """Compares the start of each word, so "prevention" matches "prevented"."""
    starts = [{word[:5] for word in tokenize(text)} for text in (question, rewritten)]
    return bool(starts[0] & starts[1])


def in_lecture_terms(llm: LLM, question: str, chunks: list[Chunk]) -> str | None:
    """A second look before saying "not found".

    Students write "my model does badly on new data" and the lecture says "overfitting".
    Smaller models do not always see that these are the same thing. Returns the question in
    the lecture's words, or None when it is not covered or there is nothing to reword.
    """
    try:
        reply = llm.chat(
            prompts.TERMS_SYSTEM,
            [{"role": "user", "content": prompts.terms_request(question, chunks)}],
            max_tokens=400,
            temperature=0.0,
        ).strip().strip('"')
    except LLMError:
        return None
    is_new = normalise_label(reply) not in ("", normalise_label(question))
    usable = is_new and len(reply) <= 600 and "\n" not in reply and not is_not_found(reply)
    return reply if usable else None


def is_not_found(reply: str) -> bool:
    """True when the reply is a refusal rather than an answer mentioning the token."""
    normalised = reply.upper().replace(" ", "_").replace("\\", "")
    return prompts.NOT_FOUND in normalised[:40] or (
        prompts.NOT_FOUND in normalised and len(reply) < 200
    )


def resolve_citations(reply: str, chunks: list[Chunk]) -> tuple[str, list[Citation]]:
    """Replace [S2] with a mark for a real page. Unknown source numbers are removed."""
    citations: list[Citation] = []
    position: dict[tuple[str, int], int] = {}

    def replace(match: re.Match) -> str:
        marks = []
        numbers = [number for number in _numbers(match.group(1)) if 1 <= number <= len(chunks)]
        for number in numbers:
            chunk = chunks[number - 1]
            if len(numbers) == 1:  # models sometimes write the wrong number after a right fact
                chunk = check_source({"fact": _claim(reply, match)}, chunk, chunks)
            key = (chunk.doc_id, chunk.page)
            if key not in position:  # two chunks of one page share a citation
                citations.append(Citation(chunk.doc_id, chunk.page, chunk.text))
                position[key] = len(citations)
            mark = f"⟦{position[key]}⟧"
            if mark not in marks:
                marks.append(mark)
        return (" " + "".join(marks)) if marks else ""

    text = prompts.restore_label_names(_citation_pattern(chunks).sub(replace, reply))
    text = "\n".join(_tidy_marks(line) for line in text.split("\n"))
    # A long answer may use the token for the part it could not cover.
    text = re.sub(r"\**\bNOT\\?[_ ]FOUND\b\**", "not covered in your material", text)
    # Small models copy the citation style onto terms such as "L1", giving "[L1]".
    text = re.sub(r"\[([A-Za-z]{1,3}\d{1,2})\](?!\()", r"\1", text)
    return text.strip(), citations


def _claim(reply: str, citation: re.Match) -> str:
    """The words a citation belongs to. Some models cite before the sentence: "[S1] It is..."."""
    line = reply[reply.rfind("\n", 0, citation.start() + 1) + 1:]
    if re.match(r"\s*(?:[-*•]|\d+[.)])?\s*[\[(【]\s*S", line):
        return re.split(r"[\[【\n]", reply[citation.end():])[0]
    before = reply[:citation.start()].rstrip().rstrip(".!?")
    return re.split(r"[.!?]\s|\n|[\]】]", before)[-1]


_MARKS = r"(?:⟦\d+⟧\s*)+"


def _tidy_marks(line: str) -> str:
    """Put marks after the text they support, and show each page once per run of facts."""
    leading = re.match(rf"(\s*(?:[-*•]|\d+[.)])?\s*)(?={_MARKS}[^\s⟦])", line)
    if leading:  # some models cite before each sentence instead of after it
        parts = re.split(rf"({_MARKS})", line[leading.end():])
        moved = [f"{text.strip()} {marks.strip()}" for marks, text in zip(parts[1::2], parts[2::2], strict=True)]
        line = leading.group(1) + " ".join(moved)
    # "A ⟦1⟧. B ⟦1⟧." says the same as "A. B ⟦1⟧." and is easier to read.
    return re.sub(r"\s*(⟦\d+⟧)(?=[^⟦]*\1)", "", line)


def passages(chunks: list[Chunk]) -> list[Citation]:
    """One entry per page, for "the closest parts of your material" lists."""
    seen: dict[tuple[str, int], Citation] = {}
    for chunk in chunks:
        seen.setdefault((chunk.doc_id, chunk.page), Citation(chunk.doc_id, chunk.page, chunk.text))
    return list(seen.values())


def plain_text(answer_text: str) -> str:
    """The answer without citation marks, used as conversation history."""
    return re.sub(r"\s*⟦\d+⟧", "", answer_text)


def _numbers(text: str) -> list[int]:
    return [int(number) for number in re.findall(r"\d+", text)]


def _citation_pattern(chunks: list[Chunk]) -> re.Pattern:
    ambiguous = any(prompts.uses_label_names(chunk.text_for_embedding()) for chunk in chunks)
    return _STRICT_CITATION if ambiguous else _CITATION


def _cited_numbers(reply: str, chunks: list[Chunk]) -> set[int]:
    matches = _citation_pattern(chunks).finditer(reply)
    found = {number for match in matches for number in _numbers(match.group(1))}
    return {number for number in found if 1 <= number <= len(chunks)}

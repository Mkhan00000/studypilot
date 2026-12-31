"""Measure answers with the AI model you connected in .env, using questions with known pages.

Run from the project root:  python scripts/evaluate_answers.py
Add --quick to skip the 24 direct questions. It needs an AI key and waits when the free
limit is reached.

Search quality is only half of the story. This checks the finished answer:
- Can the lecture answer it? Then there must be an answer, and it must cite the right page.
- Is it not in the lecture? Then the app must say so.
It cannot judge wording. Read the printed answers for that.
"""

import json
import sys
import time

from evaluate_retrieval import QUESTIONS, ROOT, build_retriever

from studypilot import config
from studypilot.errors import DailyLimitError, RateLimitedError
from studypilot.llm import OpenAICompatibleLLM
from studypilot.qa import Answer, answer_question, plain_text

EXTRA = json.loads((ROOT / "tests" / "answer_questions.json").read_text("utf-8"))


def ask(llm, retriever, question: str, after: list[str] | None = None) -> Answer:
    """`after` is the question and answer that came before, for follow-ups."""
    history = [tuple(after)] if after else None
    for _attempt in range(6):
        try:
            return answer_question(llm, retriever, question, history)
        except DailyLimitError as error:
            raise SystemExit(str(error)) from error
        except RateLimitedError:
            print("  (free limit reached, waiting a minute)", flush=True)
            time.sleep(60)
    raise SystemExit("The free limit is used up. Try again later.")


def check_answerable(llm, retriever, group: str, items: list[dict]) -> None:
    answered = right_page = 0
    for item in items:
        answer = ask(llm, retriever, item["q"], item.get("after"))
        cited = {f"{citation.doc_id}:{citation.page}" for citation in answer.citations}
        answered += answer.found
        right_page += bool(cited & set(item["pages"]))
        show(item["q"], answer, "ok" if cited & set(item["pages"]) else "WRONG")
    print(f"== {group}: answered {answered}/{len(items)}, right page cited {right_page}/{len(items)}\n")


def check_refusals(llm, retriever, group: str, items: list[dict]) -> None:
    refused = 0
    for item in items:
        answer = ask(llm, retriever, item["q"], item.get("after"))
        refused += not answer.found
        show(item["q"], answer, "WRONG" if answer.found else "ok")
    print(f"== {group}: correctly refused {refused}/{len(items)}\n")


def show(question: str, answer: Answer, verdict: str) -> None:
    text = " ".join(plain_text(answer.text).split()) if answer.found else "(not in your material)"
    print(f"{verdict:5} {question}\n      {text[:220]}", flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    config.load_environment()
    settings = config.get_llm_settings()
    if not settings.is_ready:
        raise SystemExit("Connect an AI model first: see .env.example")
    print(f"Model: {settings.provider.label}, {settings.model}\n")
    model, search = OpenAICompatibleLLM(settings), build_retriever()
    if "--quick" not in sys.argv:
        check_answerable(model, search, "direct questions", QUESTIONS["full questions"])
    for name in ("in your own words", "follow-up questions"):
        check_answerable(model, search, name, EXTRA[name])
    for name in ("follow-ups about something else", "not in the lectures"):
        check_refusals(model, search, name, EXTRA[name])

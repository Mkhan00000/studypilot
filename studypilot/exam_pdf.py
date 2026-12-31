"""Turn a marked exam into a PDF the student can print or keep."""

from __future__ import annotations

from collections.abc import Callable

from reportlab.platypus import CondPageBreak, HRFlowable

from .exam import Question
from .pdf import BAD, GOOD, LINE, MUTED, badge, build, paragraph, safe, style
from .scoring import Result, percent


def exam_to_pdf(
    questions: list[Question],
    answers: list,
    results: list[Result],
    subtitle: str,
    label_of: Callable[[str, int], str],
) -> bytes:
    """`label_of` turns a document id and page into words such as "slide 4"."""
    earned = sum(result.earned for result in results)
    possible = sum(result.possible for result in results)
    story = [
        paragraph("Mock exam results", style(19, bold=True, after=2)),
        paragraph(safe(subtitle), style(9.5, colour=MUTED, after=8)),
        paragraph(f"{percent(results)}%", style(26, bold=True, after=1)),
        paragraph(f"{earned:g} of {possible:g} points", style(10, after=8)),
    ]
    if to_revise := _topics_to_revise(questions, results, label_of):
        story += [paragraph("Revise these next", style(12, bold=True, before=4)), *to_revise]
    for number, (question, answer, result) in enumerate(
        zip(questions, answers, results, strict=True), start=1
    ):
        story += [
            CondPageBreak(110),  # do not leave a question alone at the bottom of a page
            HRFlowable(width="100%", color=LINE, spaceBefore=9, spaceAfter=7),
            paragraph(f"{number}. {safe(question.question)}", style(10.5, bold=True)),
            paragraph(_verdict(result), style(8.5, colour=MUTED, after=4)),
            *(_choices(question, answer) if question.kind == "mcq"
              else _written(question, answer, result)),
            paragraph(f"{safe(question.explanation)} {badge(label_of(question.doc_id, question.page))}",
                      style(before=3)),
        ]
    return build("Mock exam results", story)[0]


def _topics_to_revise(questions, results, label_of) -> list:
    pages: dict[str, list[str]] = {}
    for question, result in zip(questions, results, strict=True):
        if not result.is_full_marks:
            labels = pages.setdefault(question.topic, [])
            label = label_of(question.doc_id, question.page)
            if label not in labels:
                labels.append(label)
    return [paragraph(f"{safe(topic)} {' '.join(badge(label) for label in labels)}", style())
            for topic, labels in pages.items()]


def _verdict(result: Result) -> str:
    word, colour = (("Correct", GOOD) if result.is_full_marks
                    else ("Partly right", MUTED.hexval().replace("0x", "#")) if result.earned
                    else ("Wrong", BAD))
    points = f"{result.earned:g} of {result.possible:g} point{'' if result.possible == 1 else 's'}"
    return f'<font color="{colour}"><b>{word}</b></font> {points}'


def _choices(question: Question, answer: int | None) -> list:
    lines = []
    for position, option in enumerate(question.options):
        text = safe(option)
        if position == question.correct:
            text = f'<font color="{GOOD}">✓ <b>{text}</b></font>' + (
                " (your answer)" if answer == position else "")
        elif position == answer:
            text = f'<font color="{BAD}">✗ {text}</font> (your answer)'
        else:
            text = f"• {text}"
        lines.append(paragraph(text, style(after=1.5, indent=8)))
    if answer is None:
        lines.append(paragraph("You did not answer this question.", style(colour=MUTED)))
    return lines


def _written(question: Question, answer: str | None, result: Result) -> list:
    lines = [paragraph(f"<b>Your answer:</b> {safe(answer or 'No answer')}", style(after=4))]
    covered = result.covered or [False] * len(question.key_points)
    for point, has_it in zip(question.key_points, covered, strict=False):
        mark, colour = ("✓", GOOD) if has_it else ("✗", BAD)
        lines.append(paragraph(f'<font color="{colour}">{mark}</font> {safe(point)}',
                               style(after=1.5, indent=8)))
    if result.feedback:
        lines.append(paragraph(safe(result.feedback), style(8.5, colour=MUTED, before=2)))
    lines.append(paragraph(f"<b>Model answer:</b> {safe(question.model_answer)}", style(before=3)))
    return lines

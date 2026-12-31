"""The revision sheet as a PDF that fits on one page."""

from __future__ import annotations

from collections.abc import Callable

from .pdf import MUTED, PETROL, badge, build, paragraph, safe, style
from .revise import RevisionSheet

TEXT_SIZES = (10, 9.5, 9, 8.5, 8, 7.5, 7)


def sheet_to_pdf(
    name: str, sheet: RevisionSheet, topic_of: Callable[[int], str], label_of: Callable[[int], str]
) -> bytes:
    """Tries smaller and smaller text until everything fits on one page."""
    for size in TEXT_SIZES:
        pdf, pages = build(f"{name} in 10 minutes", _story(name, sheet, topic_of, label_of, size), 12)
        if pages == 1:
            break
    return pdf


def _story(name, sheet, topic_of, label_of, size) -> list:
    story = [paragraph(safe(name), style(size + 8, bold=True, after=1)),
             paragraph("Revise in 10 minutes: 6 to read, 3 for the questions, 1 to look again",
                       style(size - 1, colour=MUTED, after=5))]
    if sheet.big_picture:
        story.append(paragraph(f"<b>The big picture.</b> {safe(sheet.big_picture)}", style(size, after=3)))
    for topic, points in sheet.sections(topic_of):
        story.append(paragraph(safe(topic), style(size + 0.5, bold=True, colour=PETROL, before=size / 3, after=0.5)))
        for point in points:
            story.append(paragraph(
                f"• <b>{safe(point.term)}:</b> {safe(point.fact)} {badge(label_of(point.page))}",
                style(size, after=0.5, indent=6)))
    if sheet.missing:
        names = ", ".join(safe(topic) for topic in sheet.missing)
        story.append(paragraph(f"Not on this page: {names}", style(size, colour=MUTED, before=4)))
    if sheet.questions:
        story.append(paragraph("Test yourself", style(size + 1, bold=True, colour=PETROL, before=6, after=1)))
        for number, item in enumerate(sheet.questions, start=1):
            story.append(paragraph(f"{number}. {safe(item.question)}", style(size, after=1, indent=6)))
        answers = " ".join(f"<b>{n}.</b> {safe(item.answer)}" for n, item in enumerate(sheet.questions, 1))
        story.append(paragraph(f"Answers: {answers}", style(size - 1.5, colour=MUTED, before=4)))
    return story

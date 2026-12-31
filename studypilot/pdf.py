"""Shared look of every PDF that StudyPilot makes."""

from __future__ import annotations

import io
import re
import threading
from functools import cache
from html import escape

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Flowable, Paragraph, SimpleDocTemplate

from . import config

INK, MUTED, PETROL, LINE = (HexColor(c) for c in ("#14282B", "#536A6C", "#0B5C5E", "#D3DDDB"))
GOOD, BAD, MARK = "#2B7350", "#B3402A", "#FFE680"

_LOCK = threading.Lock()  # fonts are shared objects, and each visitor runs in a thread


@cache
def _load_fonts() -> None:
    """DejaVu Sans, because the fonts built into PDF have no Greek letters or maths signs."""
    pdfmetrics.registerFont(TTFont("Body", config.FONT_DIR / "DejaVuSans.ttf"))
    pdfmetrics.registerFont(TTFont("Body-Bold", config.FONT_DIR / "DejaVuSans-Bold.ttf"))
    pdfmetrics.registerFontFamily("Body", normal="Body", bold="Body-Bold",
                                  italic="Body", boldItalic="Body-Bold")


def style(size: float = 9.5, *, bold: bool = False, colour=INK, before: float = 0,
          after: float = 3, indent: float = 0) -> ParagraphStyle:
    return ParagraphStyle(
        "text", fontName="Body-Bold" if bold else "Body", fontSize=size, leading=size * 1.42,
        textColor=colour, spaceBefore=before, spaceAfter=after, leftIndent=indent,
    )


def safe(text: object) -> str:
    """Untrusted text for a Paragraph, which would otherwise read < and & as markup."""
    clean = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", " ", str(text))
    return escape(clean).replace("\n", "<br/>")


def badge(label: str) -> str:
    """A page number on yellow, as in the app."""
    words = safe(label).replace(" ", "&nbsp;")  # keeps "p. 8" on one line
    return f'<font backColor="{MARK}">&nbsp;{words}&nbsp;</font>'


def build(title: str, story: list[Flowable], margin: float = 18) -> tuple[bytes, int]:
    """A4 pages with a small footer. Returns the file and how many pages it has."""
    _load_fonts()

    def footer(canvas, document) -> None:
        canvas.setFont("Body", 7.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(margin * mm, 9 * mm, "Made with StudyPilot")
        canvas.drawRightString(A4[0] - margin * mm, 9 * mm, f"Page {document.page}")

    buffer = io.BytesIO()
    template = SimpleDocTemplate(
        buffer, pagesize=A4, title=title, leftMargin=margin * mm, rightMargin=margin * mm,
        topMargin=margin * mm, bottomMargin=margin * mm,
    )
    with _LOCK:
        template.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue(), template.page


def paragraph(text: str, look: ParagraphStyle) -> Paragraph:
    _load_fonts()
    return Paragraph(text, look)

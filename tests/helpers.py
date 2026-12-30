"""Small fakes so tests are fast, free and repeatable."""

from __future__ import annotations

import io
import json
import re
import zlib

import numpy as np
from pptx import Presentation
from pptx.util import Inches
from reportlab.pdfgen import canvas


def make_pdf(pages: list[str], password: str | None = None) -> bytes:
    """A real PDF with one string per page (use \\n for new lines)."""
    buffer = io.BytesIO()
    encrypt = None
    if password:
        from reportlab.lib.pdfencrypt import StandardEncryption

        encrypt = StandardEncryption(password, canPrint=0)
    pdf = canvas.Canvas(buffer, encrypt=encrypt)
    for text in pages:
        y = 800
        for line in text.split("\n"):
            pdf.drawString(50, y, line)
            y -= 16
        pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def make_pptx(slides: list[tuple[str, list[str], str]]) -> bytes:
    """A real PPTX. Each slide is (title, bullet lines, speaker notes)."""
    deck = Presentation()
    for title, bullets, notes in slides:
        slide = deck.slides.add_slide(deck.slide_layouts[5])
        slide.shapes.title.text = title
        if bullets:
            box = slide.shapes.add_textbox(Inches(1), Inches(2), Inches(6), Inches(3))
            box.text_frame.text = "\n".join(bullets)
        if notes:
            slide.notes_slide.notes_text_frame.text = notes
    buffer = io.BytesIO()
    deck.save(buffer)
    return buffer.getvalue()


class FakeEmbedder:
    """Bag-of-words vectors: texts that share words get a high cosine similarity."""

    dimension = 512
    _STOP = set("a an and are as at be by do does for from how in is it its of on or that the this to was what when which why with".split())

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        return np.vstack([self._vector(text) for text in texts]).astype(np.float32)

    def embed_query(self, text: str) -> np.ndarray:
        return self._vector(text).astype(np.float32)

    def _vector(self, text: str) -> np.ndarray:
        vector = np.zeros(self.dimension)
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            if word not in self._STOP:
                vector[zlib.crc32(word.encode()) % self.dimension] += 1.0
        length = np.linalg.norm(vector)
        return vector / length if length else vector


class FakeLLM:
    """Returns prepared replies in order and records every call."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls: list[dict] = []

    def chat(self, system: str, messages: list[dict], **options) -> str:
        self.calls.append({"system": system, "messages": messages, **options})
        if not self.replies:
            raise AssertionError("FakeLLM was called more often than expected")
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        if callable(reply):
            reply = reply(system, messages)
        return reply if isinstance(reply, str) else json.dumps(reply)

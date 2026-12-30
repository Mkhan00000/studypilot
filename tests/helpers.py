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


def add_smartart(deck_bytes: bytes, lines: list[str]) -> bytes:
    """Put a SmartArt diagram on the first slide, stored the way PowerPoint stores it."""
    from pptx.opc.package import Part
    from pptx.opc.packuri import PackURI
    from pptx.oxml import parse_xml

    drawing = "http://schemas.openxmlformats.org/drawingml/2006"
    office = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    deck = Presentation(io.BytesIO(deck_bytes))
    slide = deck.slides[0]
    points = "".join(
        f"<dgm:pt><dgm:t><a:p><a:r><a:t>{line}</a:t></a:r></a:p></dgm:t></dgm:pt>" for line in lines
    )
    blob = (f'<dgm:dataModel xmlns:dgm="{drawing}/diagram" xmlns:a="{drawing}/main">'
            f"<dgm:ptLst>{points}</dgm:ptLst></dgm:dataModel>").encode()
    kind = "application/vnd.openxmlformats-officedocument.drawingml.diagramData+xml"
    part = Part(PackURI("/ppt/diagrams/data1.xml"), kind, deck.part.package, blob)
    link = slide.part.relate_to(part, f"{office}/diagramData")
    slide.shapes._spTree.append(parse_xml(
        '<p:graphicFrame xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
        f'xmlns:a="{drawing}/main" xmlns:r="{office}"><p:nvGraphicFramePr>'
        '<p:cNvPr id="99" name="Diagram"/><p:cNvGraphicFramePr/><p:nvPr/></p:nvGraphicFramePr>'
        '<p:xfrm><a:off x="0" y="5000000"/><a:ext cx="100" cy="100"/></p:xfrm><a:graphic>'
        f'<a:graphicData uri="{drawing}/diagram"><dgm:relIds xmlns:dgm="{drawing}/diagram" '
        f'r:dm="{link}"/></a:graphicData></a:graphic></p:graphicFrame>'))
    buffer = io.BytesIO()
    deck.save(buffer)
    return buffer.getvalue()

"""Turn a PDF or PPTX into clean text, one entry per page or slide.

Page numbers are attached here and never recalculated later. Every citation in
the app traces back to the `Page.number` set in this file.
"""

from __future__ import annotations

import io
import math
import re
import threading
import zipfile
from collections import Counter
from dataclasses import dataclass
from pathlib import PurePath

import pypdfium2 as pdfium
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.oxml import parse_xml
from pptx.oxml.ns import qn

from . import config
from .errors import (
    CorruptFileError,
    EmptyFileError,
    FileTooLargeError,
    NoTextError,
    ProtectedFileError,
    UnsupportedFileError,
)

NOTES_LABEL = "Speaker notes:"

# PDFium crashes the whole program when two threads use it at once, and Streamlit gives
# every visitor a thread of their own. So PDFs are read one at a time.
_PDFIUM_LOCK = threading.Lock()


@dataclass(frozen=True)
class Page:
    number: int  # 1-based, exactly what the student sees in their viewer
    text: str


@dataclass(frozen=True)
class ExtractedDocument:
    name: str
    kind: str  # "pdf" or "pptx"
    pages: list[Page]  # only pages that contain text
    total_pages: int  # every page, including picture-only ones

    @property
    def unit(self) -> str:
        return "slide" if self.kind == "pptx" else "page"

    @property
    def word_count(self) -> int:
        return sum(len(page.text.split()) for page in self.pages)

    @property
    def reading_minutes(self) -> int:
        return max(1, math.ceil(self.word_count / config.WORDS_PER_MINUTE))

    @property
    def pages_without_text(self) -> int:
        return self.total_pages - len(self.pages)


def extract(file_name: str, data: bytes) -> ExtractedDocument:
    """Read an uploaded file. Raises an ExtractionError with a clear message."""
    extension = PurePath(file_name).suffix.lower()
    if extension == ".ppt":
        raise UnsupportedFileError(
            "This is an old-style .ppt file. Open it in PowerPoint or Google Slides, "
            "save it as .pptx, then upload it again."
        )
    if extension not in (".pdf", ".pptx"):
        raise UnsupportedFileError(
            f"“{file_name}” is not a supported file. Upload a PDF or a PPTX."
        )
    if not data:
        raise EmptyFileError(f"“{file_name}” is empty (0 bytes). Export it again and re-upload.")
    if len(data) > config.MAX_FILE_MB * 1024 * 1024:
        raise FileTooLargeError(
            f"“{file_name}” is larger than {config.MAX_FILE_MB} MB. "
            "Split it into parts or compress the images."
        )

    raw_pages = _read_pdf(file_name, data) if extension == ".pdf" else _read_pptx(file_name, data)
    if not raw_pages:
        raise EmptyFileError(f"“{file_name}” has no pages or slides in it.")

    texts = [clean_text(text) for text in raw_pages]
    texts = remove_repeated_lines(texts, keep_titles=extension == ".pptx")
    if extension == ".pdf":
        texts = [join_wrapped_lines(text) for text in texts]
    pages = [Page(number, text) for number, text in enumerate(texts, start=1) if text]
    words = sum(len(page.text.split()) for page in pages)
    if words > config.limits().words:
        raise FileTooLargeError(
            f"“{file_name}” has {words:,} words. The limit is {config.limits().words:,}. "
            "Split it into chapters and upload the ones you need."
        )
    if not pages:
        raise NoTextError(
            f"No readable text found in “{file_name}”. It is probably a scan or made of "
            "pictures. Run it through a free OCR tool first, then upload the new version."
        )
    return ExtractedDocument(
        name=PurePath(file_name).name,
        kind=extension.lstrip("."),
        pages=pages,
        total_pages=len(raw_pages),
    )


# --- PDF -------------------------------------------------------------------
def _read_pdf(file_name: str, data: bytes) -> list[str]:
    with _PDFIUM_LOCK:
        return _read_pdf_pages(file_name, data)


def _read_pdf_pages(file_name: str, data: bytes) -> list[str]:
    try:
        pdf = pdfium.PdfDocument(data)
    except pdfium.PdfiumError as error:
        if "password" in str(error).lower():
            raise ProtectedFileError(
                f"“{file_name}” is password-protected. Remove the password and upload it again."
            ) from error
        raise CorruptFileError(
            f"“{file_name}” could not be opened. The file looks damaged or is not a real PDF."
        ) from error

    texts: list[str] = []
    try:
        if len(pdf) > config.limits().pages:
            raise _too_many_pages(file_name, len(pdf), "pages")
        for index in range(len(pdf)):
            try:
                page = pdf[index]
                text_page = page.get_textpage()
                texts.append(text_page.get_text_bounded())
                text_page.close()
                page.close()
            except pdfium.PdfiumError:
                texts.append("")  # one bad page should not lose the whole file
    finally:
        pdf.close()
    return texts


def _too_many_pages(file_name: str, count: int, unit: str) -> FileTooLargeError:
    return FileTooLargeError(
        f"“{file_name}” has {count:,} {unit}. The limit is {config.limits().pages:,}. "
        "Split it into parts and upload the ones you need."
    )


# --- PPTX ------------------------------------------------------------------
def _read_pptx(file_name: str, data: bytes) -> list[str]:
    damaged = CorruptFileError(
        f"“{file_name}” could not be opened. The file looks damaged or is not a real PPTX."
    )
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            files = archive.infolist()
            unpacked = sum(item.file_size for item in files)
            xml = sum(item.file_size for item in files if item.filename.endswith((".xml", ".rels")))
    except zipfile.BadZipFile as error:
        # Password-protected Office files are stored in this older container format.
        if data.startswith(b"\xd0\xcf\x11\xe0"):
            raise ProtectedFileError(
                f"“{file_name}” is password-protected or an old PowerPoint format. "
                "Save an unprotected .pptx copy and upload that."
            ) from error
        raise damaged from error
    megabyte = 1024 * 1024
    if unpacked > config.MAX_UNPACKED_MB * megabyte or xml > config.MAX_XML_MB * megabyte:
        raise FileTooLargeError(f"“{file_name}” is too large once unpacked. Compress its media.")

    try:
        slides = Presentation(io.BytesIO(data)).slides
        count = len(slides)
        texts = [_slide_text(slide) for slide in slides] if count <= config.limits().pages else []
    except Exception as error:  # python-pptx raises many types for malformed XML
        raise damaged from error
    if count > config.limits().pages:
        raise _too_many_pages(file_name, count, "slides")
    return texts


def _slide_text(slide) -> str:
    lines: list[str] = []
    title = slide.shapes.title
    if title is not None and title.has_text_frame:
        lines.append(title.text_frame.text)
    title_id = title.shape_id if title is not None else None

    # Read top-to-bottom, left-to-right, the way a person would.
    others = [shape for shape in slide.shapes if shape.shape_id != title_id]
    others.sort(key=lambda shape: (shape.top or 0, shape.left or 0))
    for shape in others:
        lines.extend(_shape_lines(shape))

    if slide.has_notes_slide and slide.notes_slide.notes_text_frame is not None:
        notes = slide.notes_slide.notes_text_frame.text.strip()
        if notes:
            lines.append(f"{NOTES_LABEL} {notes}")
    return "\n".join(line for line in lines if line.strip())


def _shape_lines(shape) -> list[str]:
    if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
        return [line for child in shape.shapes for line in _shape_lines(child)]
    if getattr(shape, "has_table", False) and shape.has_table:
        return [" | ".join(cell.text.strip() for cell in row.cells) for row in shape.table.rows]
    if shape.has_text_frame:
        return [paragraph.text for paragraph in shape.text_frame.paragraphs]
    return _smartart_lines(shape)


_SMARTART = "{http://schemas.openxmlformats.org/drawingml/2006/diagram}relIds"


def _smartart_lines(shape) -> list[str]:
    """The text of a SmartArt diagram, which PowerPoint keeps in a separate file."""
    link = next(shape._element.iter(_SMARTART), None)
    if link is None:
        return []
    try:
        diagram = parse_xml(shape.part.related_part(link.get(qn("r:dm"))).blob)
    except (KeyError, ValueError, SyntaxError):  # a broken diagram should not lose the slide
        return []
    return ["".join(text.text or "" for text in p.iter(qn("a:t"))) for p in diagram.iter(qn("a:p"))]


# --- Cleaning ----------------------------------------------------------------
# Only ligatures are normalised. Full Unicode normalisation (NFKC) would also turn
# "x²" into "x2", which silently changes the meaning of maths in lecture notes.
_LIGATURES = {"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl"}
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0c\x0e-\x1f\x7f\ufffe\uffff\u200b\u200e\u200f\ufeff]")
_PAGE_NUMBER_LINE = re.compile(
    r"^\s*(page|slide)?\s*(\d{1,4})\s*(?:(?:/|of)\s*\d{1,4})?\s*$", re.IGNORECASE
)


def clean_text(text: str) -> str:
    """Repair the usual damage from PDF and slide extraction."""
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x0b", "\n")
    # PDFium marks a word hyphenated across two lines with U+FFFE or U+0002.
    text = re.sub(r"[\ufffe\x02]\n?", "", text)
    text = _CONTROL_CHARS.sub("", text).replace("\u00a0", " ").replace("\u00ad", "")
    for ligature, letters in _LIGATURES.items():
        text = text.replace(ligature, letters)
    text = re.sub(r"(?<=[a-z])-\n(?=[a-z])", "", text)  # "gradi-\nent" -> "gradient"
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def remove_repeated_lines(texts: list[str], keep_titles: bool = False) -> list[str]:
    """Drop headers and footers that repeat on most pages, then page numbers.

    Left in, a footer such as "COMP3010, Dr Lee" would end up inside every chunk
    and make unrelated pages look similar to each other. `keep_titles` protects the first
    line, for slides: five slides called "Gradient Descent" really are about that.
    """
    split_pages = [text.split("\n") for text in texts]
    repeated: set[str] = set()
    if len(texts) >= 4:
        counts: Counter[str] = Counter()
        for lines in split_pages:
            filled = [line for line in lines if line]
            edges = filled[-2:] if keep_titles else filled[:2] + filled[-2:]
            counts.update(set(edges))
        repeated = {line for line, count in counts.items() if count > len(texts) * 0.6}

    cleaned = []
    for lines in split_pages:
        title, rest = (lines[:1], lines[1:]) if keep_titles else ([], lines)
        kept = title + [line for line in rest if line not in repeated]
        cleaned.append(re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip())
    return _remove_page_numbers(cleaned)  # last: a number often hides beneath a header


def _remove_page_numbers(texts: list[str]) -> list[str]:
    """Remove a bare number only if it counts up with the pages.

    A slide can also end in a real number: "6 x 7 is" and then "42". Page numbers give
    themselves away because number minus position is the same on page after page.
    """
    edges = []  # (page position, line position, match) for the first and last lines
    for index, text in enumerate(texts):
        lines = text.split("\n")
        for position in {0, len(lines) - 1}:
            if match := _PAGE_NUMBER_LINE.match(lines[position]):
                edges.append((index, position, match))
    steps = Counter(int(match[2]) - (index + 1) for index, _position, match in edges)
    steady = {step for step, count in steps.items() if count >= max(2, 0.3 * len(texts))} | {0}

    pages = [text.split("\n") for text in texts]
    for index, position, match in edges:
        if match[1] or int(match[2]) - (index + 1) in steady:  # "Page 7", or part of a count
            pages[index][position] = ""
    return ["\n".join(lines).strip() for lines in pages]


_BULLET = re.compile(r"^(?:[•▪◦‣●○■–*-]|\d{1,2}[.)])\s")


def join_wrapped_lines(text: str) -> str:
    """Undo PDF line wrapping so sentences become whole again.

    A line continues on the next one when it does not end a sentence and either the
    next line starts in lower case or this line runs close to the full page width.
    """
    lines = text.split("\n")
    full_width = max(len(line) for line in lines)
    joined = [lines[0]]
    previous = lines[0]
    for line in lines[1:]:
        continues = (
            bool(previous)
            and bool(line)
            and previous[-1] not in ".!?:;"
            and not _BULLET.match(line)
            and (line[0].islower() or len(previous) >= 0.75 * full_width >= 30)
        )
        if continues:
            joined[-1] += " " + line
        else:
            joined.append(line)
        previous = line
    return "\n".join(joined)

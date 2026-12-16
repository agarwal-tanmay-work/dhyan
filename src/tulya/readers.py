"""Turn an uploaded file into plain text: .txt, .docx and .pdf. No model is involved."""

from __future__ import annotations

import io
import re
import unicodedata

from .segment import CELL, letters


class Unreadable(ValueError):
    """The file holds no text Tulya can use. The message is safe to show to a user."""


def _docx(data: bytes) -> str:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    document, lines = Document(io.BytesIO(data)), []
    for element in document.element.body.iterchildren():
        if element.tag.endswith("}p"):
            lines.append(Paragraph(element, document).text)
        elif element.tag.endswith("}tbl"):
            for row in Table(element, document).rows:
                cells = [re.sub(r"\s+", " ", cell.text).strip() for cell in row.cells]
                lines.append(CELL.join(c for i, c in enumerate(cells) if c and (i == 0 or c != cells[i - 1])))
    return "\n".join(lines)


def _pdf(data: bytes) -> str:
    from pypdf import PdfReader

    lines: list[str] = []
    for page in PdfReader(io.BytesIO(data)).pages:
        paragraph = ""
        for line in (page.extract_text() or "").split("\n"):
            line = line.strip()
            # PDF lines break anywhere, so a line goes on until a sentence or a heading ends.
            if paragraph and (not line or re.search(r"[.।॥۔᱾᱿꯫?!:]$", paragraph)):
                lines.append(paragraph)
                paragraph = ""
            paragraph = f"{paragraph} {line}".strip()
        if paragraph:
            lines.append(paragraph)
    return "\n".join(lines)


def read_file(name: str, data: bytes) -> str:
    kind = name.lower().rsplit(".", 1)[-1]
    try:
        if kind == "docx":
            text = _docx(data)
        elif kind == "pdf":
            text = _pdf(data)
        elif kind in ("txt", "md", "text"):
            text = data.decode("utf-8-sig", errors="strict")
        else:
            raise Unreadable("Tulya reads .txt, .docx and .pdf files.")
    except (Unreadable, ImportError):      # a missing library is our fault, not the file's
        raise
    except UnicodeDecodeError:
        raise Unreadable("This text file is not in UTF-8. Save it again as UTF-8 and retry.") from None
    except Exception:
        raise Unreadable("This file could not be opened. It may be damaged or protected.") from None

    text = unicodedata.normalize("NFC", text)
    if letters(text) < 12:
        raise Unreadable("No text was found in this file. Scanned pages have to be typed or run through OCR first.")
    return text

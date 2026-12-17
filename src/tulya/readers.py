"""Turn an uploaded file into plain text: .txt, .docx, .odt, .pdf and .html. No model is involved."""

from __future__ import annotations

import io
import itertools
import re
import unicodedata
import zipfile
from xml.etree import ElementTree

from .segment import CELL, letters


class Unreadable(ValueError):
    """The file holds no text Dhyan can use. The message is safe to show to a user."""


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
    """Read with PDFium: it keeps the letters of Indian scripts in order. Many PDF readers do not.

    A PDF knows no lines, only letters at places. Letters on one baseline make a printed line,
    and a wide jump within it separates two cells of a table.
    """
    from ctypes import c_double

    import pypdfium2

    x, y = c_double(), c_double()
    lines: list[str] = []
    for page in pypdfium2.PdfDocument(data):
        sheet, before = page.get_textpage(), 0.0
        rows: list[list] = []                        # printed lines: [text, leftmost, rightmost, baseline]
        for k, letter in enumerate(sheet.get_text_range()):
            if letter.isspace():
                if rows and not rows[-1][0].endswith(" "):
                    rows[-1][0] += " "
                continue
            pypdfium2.raw.FPDFText_GetCharOrigin(sheet, k, x, y)
            if rows and abs(rows[-1][3] - y.value) < 5:
                row = rows[-1]
                if abs(x.value - before) > 30:
                    row[0] = row[0].rstrip() + CELL
                row[0], row[1], row[2] = row[0] + letter, min(row[1], x.value), max(row[2], x.value)
            else:
                rows.append([letter, x.value, x.value, y.value])
            before = x.value
        lines += _paragraphs([(text.strip(), right - left, height) for text, left, right, height in rows])
    return "\n".join(lines)


def _paragraphs(rows: list[tuple[str, float, float]]) -> list[str]:
    """Join the printed lines (text, width, height on the page) of one page into paragraphs.

    A paragraph goes on until a sentence ends, a line stops short, or a wider gap follows.
    A table row stands alone.
    """
    full = max((width for _, width, _ in rows), default=0)
    steps = sorted(abs(y - below) for (*_, y), (*_, below) in itertools.pairwise(rows))
    usual = steps[len(steps) // 4] if steps else 0
    found: list[str] = []
    for i, (text, _, y) in enumerate(rows):
        goes_on = i > 0 and CELL not in found[-1] + text and not re.search(r"[.।॥۔᱾᱿꯫?!:]$", found[-1])
        if goes_on and rows[i - 1][1] > 0.75 * full and abs(rows[i - 1][2] - y) < 1.3 * usual:
            found[-1] += f" {text}"
        else:
            found.append(text)
    return found


def _odt(data: bytes) -> str:
    """LibreOffice Writer: paragraphs, headings and table rows from content.xml."""
    office = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
    table = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
    with zipfile.ZipFile(io.BytesIO(data)) as package:
        root = ElementTree.fromstring(package.read("content.xml"))
    lines: list[str] = []

    def walk(element: ElementTree.Element) -> None:
        for child in element:
            if child.tag in (office + "p", office + "h"):
                lines.append(re.sub(r"\s+", " ", "".join(child.itertext())).strip())
            elif child.tag == table + "table-row":
                cells = [re.sub(r"\s+", " ", "".join(cell.itertext())).strip() for cell in child]
                lines.append(CELL.join(c for c in cells if c))
            else:
                walk(child)

    walk(root)
    return "\n".join(lines)


def _html(data: bytes) -> str:
    """A saved web page, such as a PIB release: its paragraphs, list items and table rows."""
    from bs4 import BeautifulSoup

    from .pib import blocks

    page = BeautifulSoup(data, "lxml")
    return "\n".join(blocks(page.body or page))


def _plain(data: bytes) -> str:
    """Text as Windows and Linux save it: UTF-8, or UTF-16 as Notepad's "Unicode" option writes."""
    for mark, codec in ((b"\xef\xbb\xbf", "utf-8-sig"), (b"\xff\xfe", "utf-16"), (b"\xfe\xff", "utf-16")):
        if data.startswith(mark):
            return data.decode(codec)
    return data.decode("utf-8")


READERS = {"docx": _docx, "odt": _odt, "pdf": _pdf, "html": _html, "htm": _html, "txt": _plain, "text": _plain, "md": _plain}
KINDS = ".txt, .docx, .odt, .pdf and .html"


def read_file(name: str, data: bytes) -> str:
    kind = name.lower().rsplit(".", 1)[-1] if "." in name else ""
    if kind == "doc":
        raise Unreadable("Old .doc files cannot be read. Save it as .docx or PDF and try again.")
    if kind not in READERS:
        raise Unreadable(f"Dhyan reads {KINDS} files.")
    if not data.strip():
        raise Unreadable("This file is empty.")
    try:
        text = READERS[kind](data)
    except (Unreadable, ImportError):      # a missing library is our fault, not the file's
        raise
    except UnicodeDecodeError:
        raise Unreadable("This text file is not in UTF-8. Save it again as UTF-8 and retry.") from None
    except Exception:
        raise Unreadable("This file could not be opened. It may be damaged or protected.") from None

    text = unicodedata.normalize("NFC", text)
    if letters(text) < 12:
        scanned = " Scanned pages have to be typed or run through OCR first." if kind == "pdf" else ""
        raise Unreadable(f"No text was found in this file.{scanned}")
    return text

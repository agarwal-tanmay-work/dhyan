"""Split a notice into points: one sentence, list item or table row each.

Rules only. Sentence enders differ by script (। in Hindi, ۔ in Urdu, ᱾ in Santali, ꯫ in
Manipuri), and a full stop does not always end a sentence (Rs. 500, ரூ. 500, Dr. Rao).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from collections.abc import Callable, Sequence

from .figures import ascii_digits

CELL = " · "                 # how the cells of a table row are joined

_BREAK = re.compile(
    r"[।॥۔᱾᱿꯫]+[\"'”’)\]»]*\s*"                 # the full stops of Indian scripts
    r"|[.?!؟]+[\"'”’)\]»]*(?=\s|$)"            # . ? ! only before a space, so 2.5 and links survive
    r"|\s\|\s"                                # a bar typed in place of a danda
)

# Short words that take a full stop without ending the sentence.
_ABBREVIATIONS = set(
    """rs shri smt dr mr mrs ms no nos st prof hon sh vs viz etc lt gen col capt maj art sec approx govt
    dept ltd pvt co inc jan feb mar apr jun jul aug sep sept oct nov dec km kg cr i.e e.g a.m p.m
    रु रू डॉ श्री प्रो कि मी सं क्र रुपये ₹ ডঃ ডা টা মি কি ড. ટકા રૂ ડો શ્રી ਰੁ ਡਾ ସ୍ ଡ ଟଙ୍କା ரூ திரு டாக்டர் கி மீ
    డా రూ శ్రీ కి మీ ಡಾ ರೂ ಶ್ರೀ ಕಿ ಮೀ ഡോ രൂ ശ്രീ കി മീ ڈاکٹر""".split()
)
_LIST_MARK = re.compile(r"^[(\[]?(?:[0-9०-९০-৯૦-૯୦-୯௦-௯౦-౯೦-೯൦-൯]{1,3}|[ivxIVX]{1,5}|[a-zA-Z])$")

# Lines that carry no information for a reader.
_NOISE = [
    re.compile(r"^[\W_]*[A-Z]{2,6}[\W_]*$"),                          # MJPS
    re.compile(r"\bU[.\-\s]*R?[.\-\s]*No\b", re.I),                   # U. No. 2462
    re.compile(r"release\s*id|रिलीज़?\s*आई\s*डी|ریلیز\s*آئی|posted on|visitor counter", re.I),
    re.compile(r"^\W*(click here|read more|follow us|see also)\b", re.I),
    re.compile(r"மேலும் விவரங்களுக்கு.*(?:ஆங்கில|செய்தி)"),                  # "For details see the English release"
]
_SOCIAL = re.compile(r"@PIB|/PIBMumbai|pibmumbai\W", re.I)               # "Follow us" lines, any length
_LINK = re.compile(r"(?:https?://|www\.)\S*", re.I)
_DATELINE = re.compile(r"20\d\d")


@dataclass(frozen=True)
class Point:
    text: str
    block: int       # which paragraph it came from; -1 for the headline, -2 for a sub-headline
    heading: bool    # a label such as "Impact:" that announces points but says nothing itself


def letters(text: str) -> int:
    """Length of a text in letters and vowel signs, ignoring spaces, digits and marks."""
    return sum(unicodedata.category(ch)[0] in "LM" for ch in text)


def _ends_here(before: str, after: str) -> bool:
    """Does the full stop between `before` and `after` end the sentence?"""
    word = before.rsplit(None, 1)[-1] if before.strip() else ""
    bare = word.strip("(“\"'‘[").lower()
    if bare in _ABBREVIATIONS or (_LIST_MARK.match(word) and before.strip() == word):
        return False
    if letters(bare) <= 1 and not bare[-1:].isdigit():
        return False                                                  # initials: A. P. J.
    if "." in bare and len(bare) <= 8 and not any(ch.isdigit() for ch in bare):
        return False                                                  # S.C.  এস.তি.
    if len(bare) <= 3 and after[:1].isdigit() and not bare[-1:].isdigit():
        return False                                                  # ரூ. 500
    return True


def split_sentences(paragraph: str) -> list[str]:
    text = re.sub(r"\s+", " ", paragraph).strip()
    if CELL in text:
        return [text]                                                 # a table row is one point
    parts, start = [], 0
    for mark in _BREAK.finditer(text):
        if mark.group()[0] == "." and not _ends_here(text[start : mark.start()], text[mark.end() :].lstrip()):
            continue
        piece = text[start : mark.end()].strip(" |")
        if piece:
            parts.append(piece)
        start = mark.end()
    tail = text[start:].strip(" |")
    if tail:
        parts.append(tail)

    # A stray fragment ("5%)." or a lone list mark) belongs to its neighbour.
    joined: list[str] = []
    for piece in parts:
        if joined and (letters(piece) < 3 or letters(joined[-1]) < 3):
            joined[-1] = f"{joined[-1]} {piece}"
        else:
            joined.append(piece)
    return joined


def _is_signature(line: str) -> bool:
    """The desk codes or staff names that close a release: MJPS/AK, पीके/केसी, (ش ح – ا ب ن)."""
    if len(line) > 70 or any(ch.isdigit() for ch in line):
        return False
    parts = [part for part in re.split(r"[/\\]", line) if part.strip()]
    if len(parts) >= 2:
        return all(len(part.split()) <= 2 and len(part.strip()) <= 18 for part in parts)
    # Vowel signs are not "word characters" to a regular expression, so cut at spaces and marks.
    tokens = [t for t in re.split(r"[\s().,:;|–—\-۔।*]+", line) if letters(t)]
    if len(tokens) >= 3:
        return all(letters(t) <= 3 for t in tokens) and sum(letters(t) <= 2 for t in tokens) >= 0.7 * len(tokens)
    return len(line.split()) == 1 and len(line) <= 16 and line[-1:] not in ":।॥۔᱾᱿꯫.?!,"


def is_noise(line: str) -> bool:
    if CELL in line:
        return not (letters(line) and any(ch.isdigit() for ch in line)) and letters(line) < 3
    return letters(line) < 3 or bool(_SOCIAL.search(line)) or (len(line) < 90 and any(p.search(line) for p in _NOISE))


def is_heading(text: str) -> bool:
    """Lines that announce points but make none: "Impact:", "Background", "It will support:"."""
    stripped = text.rstrip()
    if stripped.endswith((":", ":-", ":–")) and CELL not in stripped and len(stripped.split()) <= 18:
        return True
    if any(ch.isdigit() for ch in stripped):
        return False
    if CELL in stripped:
        return all(len(cell.split()) <= 4 for cell in stripped.split(CELL))
    words = stripped.split()
    if len(words) > 9:
        return False
    return stripped.endswith((":", ":-", "：", ":–", "ঃ")) or (len(words) <= 3 and stripped[-1:] not in "।॥۔᱾᱿꯫.?!")


def points(blocks: list[str], headline: str = "", subheads: Sequence[str] = ()) -> list[Point]:
    """All the points a notice makes, in reading order."""
    found: list[Point] = []
    if headline.strip():
        found.append(Point(re.sub(r"\s+", " ", headline).strip(), -1, False))
    for line in subheads:
        if not is_noise(line):
            found.append(Point(re.sub(r"\s+", " ", line).strip(), -2, False))
    for index, block in enumerate(blocks):
        for line in block.split("\n"):
            line = _LINK.sub("", line).strip()
            dateline = index < 2 and len(line) < 50 and len(line.split()) <= 6 and _DATELINE.search(ascii_digits(line))
            closing = index >= len(blocks) - 4 and _is_signature(line)
            if not line or dateline or closing or is_noise(line):
                continue
            for sentence in split_sentences(line):
                if letters(sentence) >= 3 or CELL in sentence:
                    found.append(Point(sentence, index, is_heading(sentence)))
    return found


def points_from_text(text: str, is_known: Callable[[str], bool] = lambda line: False) -> list[Point]:
    """Points of plain pasted text. Each line is a paragraph, and a short first line is the headline.

    A line that is already a known sentence is kept whole. That way a notice that was written
    out with text_of(), one point per line, reads back as exactly the same points.
    """
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.replace("\r", "").split("\n") if line.strip()]
    first = lines[0] if len(lines) >= 3 else ""
    headline = first and (is_known(first) or (len(first) <= 220 and len(split_sentences(first)) == 1 and not is_noise(first)))
    found: list[Point] = []
    unsplit: list[str] = []

    def flush(block: int) -> None:
        found.extend(Point(p.text, block + p.block, p.heading) for p in points(unsplit) if p.block >= 0)
        unsplit.clear()

    for block, line in enumerate(lines):
        if block == 0 and headline:
            found.append(Point(line, -1, False))
        elif is_known(line):
            flush(block - len(unsplit))
            found.append(Point(line, block, is_heading(line)))
        else:
            unsplit.append(line)
    flush(len(lines) - len(unsplit))
    return found


def text_of(found: list[Point]) -> str:
    """The points as plain text, one per line."""
    return "\n".join(point.text for point in found)

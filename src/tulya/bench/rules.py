"""Checks that need no model. They are cheap enough to run on every item of a benchmark."""

from __future__ import annotations

import re
from collections import Counter
from itertools import pairwise

from ..figures import ascii_digits
from .items import BROKEN, CHECK, WEAKENED, Found, Pair, letter, plain

CUT = 0.45          # a translation shorter than this share of the usual length has likely lost a part
CUT_FROM = 120      # ... judged only for questions of at least this many characters in English


def numbers(text: str) -> set[str]:
    """The numbers in a text, in any Indian script, written one way: "1,00,000" and "१००००० " → "100000"."""
    text = re.sub(r"(?<=\d),(?=\d{2,3}\b)", "", ascii_digits(text))
    found = set()
    for number in re.findall(r"\d+(?:\.\d+)?", text):
        whole, _, part = number.partition(".")
        part = part.rstrip("0")
        found.add((whole.lstrip("0") or "0") + (f".{part}" if part else ""))
    return found


FRACTION = re.compile(r"\b\d{1,3}/\d{1,3}\b")
MONTH = re.compile(r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b")


def _missing(lost, text: str, kept: set[str] | None = None) -> str:
    """The evidence for a lost figure, in words."""
    note = "missing: " + ", ".join(sorted(lost, key=len, reverse=True)[:4])
    if kept:
        note += f" (translated has {', '.join(sorted(kept))})"
    if re.search(r"\d।\d", text):
        note += "; a decimal point became a danda (।)"
    return note


def _words(text: str) -> list[str]:
    return [w for w in text.split() if any(ch.isalpha() for ch in w)]


def repeats_itself(text: str) -> bool:
    """True for a translation that went round in circles: "ஏற்கனவே ஏற்கனவே ஏற்கனவே ஏற்கனவே ..."."""
    words = _words(text)
    run = 1
    for a, b in pairwise(words):
        run = run + 1 if a == b else 1
        if run >= 4:
            return True
    for n in (1, 2, 3):
        grams = [tuple(words[i : i + n]) for i in range(len(words) - n + 1)]
        if len(grams) >= 12:
            top = Counter(grams).most_common(1)[0][1]
            if top >= 6 and top * n / len(words) >= 0.35:
                return True
    return False


def _latin_words(text: str) -> int:
    return len(re.findall(r"[A-Za-z]{3,}", text))


def check(pair: Pair, found: Found, usual_ratio: float = 1.0) -> None:
    """Add every rule-based issue of `pair` to `found`."""
    en, tr = pair.english, pair.translated
    if len(tr.options) != len(en.options):
        found.add("count", BROKEN, "options", f"{len(en.options)} in English, {len(tr.options)} translated")
        return
    if not tr.question.strip():
        found.add("empty", BROKEN, "question")
    for i, option in enumerate(tr.options):
        if not option.strip():
            found.add("empty", BROKEN, letter(i))

    # Options that became the same text.
    same_tr = [plain(o) for o in tr.options]
    same_en = [plain(o) for o in en.options]
    for i in range(len(tr.options)):
        for j in range(i + 1, len(tr.options)):
            if same_tr[i] and same_tr[i] == same_tr[j] and same_en[i] != same_en[j]:
                key = en.answer in (i, j)
                found.add("key-collapsed" if key else "collapsed", BROKEN if key else WEAKENED,
                          f"{letter(i)}{letter(j)}", f"{letter(i)} and {letter(j)} both read: {tr.options[i].strip()}")

    # A spreadsheet that opened the file turned fractions into dates: "5/4" became "4-May".
    for i, (o_en, o_tr) in enumerate(zip(en.options, tr.options, strict=True)):
        if FRACTION.search(o_en) and MONTH.search(o_tr) and not MONTH.search(o_en):
            found.add("date", BROKEN if i == en.answer else WEAKENED, letter(i), f"{o_en.strip()} became {o_tr.strip()}")

    # Numbers: every number of the English question must still be in the translated item. A
    # lost single digit may only have been written as a word ("$1" as "एक डॉलर"), so it is a
    # thing to check, not a fault.
    everywhere = numbers(tr.question).union(*(numbers(o) for o in tr.options))
    lost = sorted(numbers(en.question) - everywhere, key=len, reverse=True)
    if lost:
        small = all(len(n) == 1 for n in lost)
        found.add("figure", CHECK if small else BROKEN, "question", _missing(lost, tr.question))
    dated = {issue.where for issue in found.issues if issue.kind == "date"}
    for i, (o_en, o_tr) in enumerate(zip(en.options, tr.options, strict=True)):
        gone = numbers(o_en) - numbers(o_tr)
        if gone and letter(i) not in dated:
            level = BROKEN if i == en.answer else WEAKENED
            if all(len(n) == 1 for n in gone):
                level = CHECK
            found.add("figure", level, letter(i), _missing(gone, o_tr, numbers(o_tr)))

    # Text that went round in circles, or lost a part.
    for where, a, b in [("question", en.question, tr.question), *[(letter(i), x, y) for i, (x, y) in enumerate(zip(en.options, tr.options, strict=True))]]:
        if repeats_itself(b) and not repeats_itself(a):
            found.add("garbled", BROKEN, where)
    if len(en.question) >= CUT_FROM and len(tr.question) < CUT * usual_ratio * len(en.question):
        found.add("cut", BROKEN, "question", f"{len(tr.question)} characters where about {round(usual_ratio * len(en.question))} are usual")

    # Left in English: only worth a look, since names, formulas and code stay as they are.
    for i, (o_en, o_tr) in enumerate(zip(en.options, tr.options, strict=True)):
        if plain(o_en) == plain(o_tr) and _latin_words(o_en) >= 2:
            found.add("english", CHECK, letter(i))

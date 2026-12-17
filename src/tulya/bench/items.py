"""A benchmark item, its translation, and what can be wrong with the translation."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

LETTERS = "ABCDEFGHIJ"

# How bad a problem is, worst first.
BROKEN = "broken"        # the item no longer tests what it should: a model that knows the answer can fail it
WEAKENED = "weakened"    # still answerable, but easier or different: a distractor is lost or changed
CHECK = "check"          # worth a look by a person
LEVELS = (BROKEN, WEAKENED, CHECK)


@dataclass(frozen=True)
class Item:
    """One multiple-choice question. `answer` is the index of the right option."""

    question: str
    options: tuple[str, ...]
    answer: int
    subject: str = ""

    @staticmethod
    def of(question: str, options: list[str] | tuple[str, ...], answer: int | str, subject: str = "") -> Item:
        index = LETTERS.index(answer.strip().upper()) if isinstance(answer, str) and not answer.strip().isdigit() else int(answer)
        return Item(str(question), tuple(str(o) for o in options), index, subject)


@dataclass(frozen=True)
class Pair:
    """An English item and its translation. `id` names the row, for example "sarvam-ta:4120"."""

    id: str
    english: Item
    translated: Item
    language: str


@dataclass(frozen=True)
class Issue:
    kind: str        # what went wrong, one of the keys of NOTES
    level: str       # BROKEN, WEAKENED or CHECK
    where: str       # "question", or the letter of an option
    detail: str = "" # the evidence in a few words, for example "B and C both read: महामारी"


@dataclass
class Found:
    """All issues of one item, with the numbers that led to them."""

    issues: list[Issue] = field(default_factory=list)
    scores: dict[str, float] = field(default_factory=dict)

    def add(self, kind: str, level: str, where: str, detail: str = "") -> None:
        if not any(i.kind == kind and i.where == where for i in self.issues):
            self.issues.append(Issue(kind, level, where, detail))

    @property
    def level(self) -> str:
        for level in LEVELS:
            if any(i.level == level for i in self.issues):
                return level
        return "clean"


# What each kind of issue means, in words a reader can act on.
NOTES = {
    "key-collapsed": "The right answer now reads the same as a wrong one.",
    "collapsed": "Two wrong options now read the same: one distractor is lost.",
    "same-meaning": "Two options mean the same in the translation, though they differ in English.",
    "order": "An option was translated from a different English option: the answer key may point to the wrong one.",
    "figure": "A number in the English is missing from the translation.",
    "date": "A spreadsheet turned a fraction into a date: 5/4 became 4-May.",
    "garbled": "The translation repeats itself instead of saying what the English says.",
    "cut": "The translation is far shorter than usual: part of it is likely missing.",
    "drift": "The translated question is unusually far in meaning from the English.",
    "english": "An option was left in English.",
    "count": "The translation has a different number of options.",
    "empty": "A field of the translation is empty.",
}


def plain(text: str) -> str:
    """For comparing two strings: one Unicode form, single spaces, no end stop, no case."""
    text = re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip()
    return text.rstrip("।॥.").strip().casefold()


def letter(i: int) -> str:
    return LETTERS[i] if i < len(LETTERS) else str(i + 1)

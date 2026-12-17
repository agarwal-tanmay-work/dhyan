"""Checks that need Param 2 Embedding: does each translated field still mean its English field?

Every question and option, in English and translated, becomes one vector. The vectors of a
language share a common direction that says "this is Hindi" more than what the text means, so
the usual vector of each language is taken away first (see `tulya.align.centre`). Then:

* order        Each translated option should be closest to its own English option. If the best
               one-to-one matching pairs them differently, the answer key may point to a
               translation of another option.
* same-meaning Two translated options that are nearly the same vector, while their English
               originals are clearly different, no longer offer a real choice.
* drift        A translated question much further from its English than the other questions of
               the same benchmark is worth a look.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import permutations

import numpy as np

from .. import param2
from ..align import centre
from ..check import usual
from .items import BROKEN, CHECK, WEAKENED, Found, Pair, letter, plain

ORDER_GAIN = 0.35      # how much better a different matching of options must be than the given one
ORDER_EACH = 0.10      # ... and how much closer each moved option must be to its new partner than to its own
SAME_TR = 0.86         # two translated options this similar ...
SAME_GAP = 0.25        # ... while their English options are this much less similar
DRIFT_SPREAD = 4.0     # a question this many spreads below the usual similarity drifted
DRIFT_FLOOR = 0.45     # ... and below this similarity in absolute terms


@dataclass
class Vectors:
    """Centred vectors of one pair: question first, then the options, in English and translated."""

    english: np.ndarray
    translated: np.ndarray


def _has_words(text: str) -> bool:
    """Options like "4" or "x^2" carry too little meaning for a vector; figures are checked by rules."""
    return sum(ch.isalpha() for ch in text) >= 3


def embed(pairs: list[Pair], why: str, api_key: str | None = None, usage: param2.Usage | None = None) -> list[Vectors]:
    """One request per 96 new texts; texts seen before cost nothing."""
    texts: list[str] = []
    for p in pairs:
        texts += [p.english.question, *p.english.options, p.translated.question, *p.translated.options]
    raw = param2.embed(texts, why, api_key, usage)
    out, at = [], 0
    for p in pairs:
        n = 1 + len(p.english.options)
        m = 1 + len(p.translated.options)
        out.append(Vectors(raw[at : at + n], raw[at + n : at + n + m]))
        at += n + m
    # Take each language's usual direction away, over all texts of that language in this batch.
    for language in {p.language for p in pairs} | {"en"}:
        rows = [(k, side) for k, p in enumerate(pairs) for side in ("english", "translated")
                if (p.language if side == "translated" else "en") == language]
        if not rows:
            continue
        stacked = np.concatenate([getattr(out[k], side) for k, side in rows])
        centred = centre(stacked, usual(language))
        at = 0
        for k, side in rows:
            n = len(getattr(out[k], side))
            setattr(out[k], side, centred[at : at + n])
            at += n
    return out


def option_order(pair: Pair, v: Vectors) -> tuple[tuple[int, ...], float] | None:
    """The matching of translated to English options, if a different one fits clearly better."""
    usable = [i for i, (a, b) in enumerate(zip(pair.english.options, pair.translated.options, strict=True))
              if _has_words(a) and _has_words(b)]
    if len(usable) < 2 or len(usable) > 6 or len({plain(pair.translated.options[i]) for i in usable}) < len(usable):
        return None
    sims = v.translated[1:][usable] @ v.english[1:][usable].T
    given = float(np.trace(sims))
    best, order = given, tuple(range(len(usable)))
    for p in permutations(range(len(usable))):
        score = float(sum(sims[i, p[i]] for i in range(len(usable))))
        if score > best:
            best, order = score, p
    if best - given < ORDER_GAIN:
        return None
    # Every option that moves must clearly prefer its new partner. Single words like "wildfire"
    # and "flood" otherwise trade places on a whim of the vectors.
    if any(order[i] != i and sims[i, order[i]] - sims[i, i] < ORDER_EACH for i in range(len(usable))):
        return None
    full = list(range(len(pair.english.options)))
    for i, j in enumerate(order):
        full[usable[i]] = usable[j]
    return tuple(full), best - given


def check(pair: Pair, v: Vectors, found: Found, typical: tuple[float, float] | None = None) -> None:
    """Add the meaning-based issues of `pair` to `found`. `typical` is (median, spread) of
    question similarity in this benchmark and language, for the drift check."""
    en, tr = pair.english, pair.translated
    if len(en.options) != len(tr.options):
        return
    question = float(v.translated[0] @ v.english[0])
    found.scores["question"] = round(question, 3)

    moved = option_order(pair, v)
    if moved:
        order, gain = moved
        found.scores["order_gain"] = round(gain, 3)
        shifted = [i for i, j in enumerate(order) if i != j]
        names = ", ".join(f"{letter(i)} reads like English {letter(order[i])}" for i in shifted)
        found.add("order", BROKEN if en.answer in shifted else CHECK, "".join(letter(i) for i in shifted), names)

    t = v.translated[1:] @ v.translated[1:].T
    e = v.english[1:] @ v.english[1:].T
    for i in range(len(tr.options)):
        for j in range(i + 1, len(tr.options)):
            if plain(tr.options[i]) == plain(tr.options[j]) or not (_has_words(tr.options[i]) and _has_words(tr.options[j])):
                continue
            if t[i, j] >= SAME_TR and e[i, j] <= t[i, j] - SAME_GAP:
                key = en.answer in (i, j)
                found.add("same-meaning", BROKEN if key else WEAKENED, f"{letter(i)}{letter(j)}",
                          f"{letter(i)} and {letter(j)}: {t[i, j]:.2f} alike translated, {e[i, j]:.2f} in English")

    if typical:
        middle, spread = typical
        if question < DRIFT_FLOOR and question < middle - DRIFT_SPREAD * spread:
            found.add("drift", CHECK, "question", f"similarity {question:.2f}, usual {middle:.2f}")

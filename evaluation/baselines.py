"""What we compare Tulya with. None of these is part of the product.

keyword   word search across scripts. Words are reduced to their consonants in Latin letters
          (केरल, கேரளா and Kerala all become "krl") so that names and loan words can match,
          and figures are compared in ASCII digits. This is keyword search at its best:
          a plain one finds nothing at all between, say, English and Tamil.
length    the classic way to align translations without understanding them: long sentences
          tend to have long translations (Gale and Church, 1993).
nearest   Param 2 without Tulya: take the closest sentence, and call the point missing if
          that sentence is not close enough.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter

import numpy as np

from tulya.figures import ascii_digits

_ARABIC = {
    "BEH": "b", "PEH": "p", "TEH": "t", "TTEH": "t", "THEH": "s", "JEEM": "j", "TCHEH": "c", "HAH": "h", "KHAH": "k",
    "DAL": "d", "DDAL": "d", "THAL": "j", "REH": "r", "RREH": "r", "ZAIN": "j", "JEH": "j", "SEEN": "s", "SHEEN": "s",
    "SAD": "s", "DAD": "j", "TAH": "t", "ZAH": "j", "GHAIN": "g", "FEH": "f", "QAF": "k", "KEHEH": "k", "KAF": "k",
    "GAF": "g", "LAM": "l", "MEEM": "m", "NOON": "n", "WAW": "v",
}
_LATIN = {"c": "k", "q": "k", "w": "v", "z": "j", "x": "ks"}
_memo: dict[str, str] = {}


def _consonant(ch: str) -> str:
    if ch in _memo:
        return _memo[ch]
    name, out = unicodedata.name(ch, ""), ""
    if name.startswith("LATIN"):
        low = ch.lower()
        out = "" if low in "aeiouyh" else _LATIN.get(low, low if low.isascii() else "")
    elif " LETTER " in name:
        letter = name.split(" LETTER ")[1].split(" ")
        if name.startswith("ARABIC"):
            out = _ARABIC.get(letter[0], "")
        else:
            sound = letter[0].lower()
            # Ol Chiki letters are named vowel first (AAK is k), all others consonant first (KA).
            head = re.search(r"[^aeiou]+$", sound) if name.startswith("OL CHIKI") else re.match(r"[^aeiou]+", sound)
            if head:
                out = {"c": "c", "ng": "n", "ny": "n", "nn": "n", "tt": "t", "dd": "d", "ss": "s", "sh": "s",
                       "ll": "l", "rr": "r"}.get(head.group(), head.group().replace("h", "") or "h")[:1]
    _memo[ch] = out
    return out


def keys(text: str) -> list[str]:
    plain = ascii_digits(unicodedata.normalize("NFC", text))
    found = [n.replace(",", "") for n in re.findall(r"\d[\d,.]*\d|\d", plain)]
    for word in re.findall(r"[^\s\d।॥۔،,.!?()\[\]\"'“”‘’|:;/\-–—᱾᱿꯫]+", plain):
        skeleton = re.sub(r"(.)\1+", r"\1", "".join(_consonant(ch) for ch in word))
        if len(skeleton) >= 3:
            found += [skeleton, skeleton[:3] + "*"]   # the start alone, because case endings differ
    return found


def keyword_similarity(source: list[str], target: list[str]) -> np.ndarray:
    """Cosine similarity of shared words, rare words counting more (TF-IDF)."""
    a, b = [Counter(keys(x)) for x in source], [Counter(keys(x)) for x in target]
    seen = Counter(k for doc in a + b for k in doc)
    total = len(a) + len(b)
    weight = {k: math.log(1 + total / n) for k, n in seen.items()}

    def length(doc: Counter) -> float:
        return math.sqrt(sum((c * weight[k]) ** 2 for k, c in doc.items())) or 1.0

    out = np.zeros((len(a), len(b)))
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            shared = sum(c * y[k] * weight[k] ** 2 for k, c in x.items() if k in y)
            out[i, j] = shared / (length(x) * length(y))
    return out


def length_alignment(source: list[str], target: list[str]) -> set[int]:
    """Gale and Church (1993). Returns the source sentences left without a partner."""
    a, b = [len(x) for x in source], [len(x) for x in target]
    ratio = sum(b) / max(sum(a), 1)
    prior = {(1, 1): 0.89, (1, 0): 0.0099, (0, 1): 0.0099, (2, 1): 0.089, (1, 2): 0.089, (2, 2): 0.011}

    def cost(x: int, y: int, shape: tuple[int, int]) -> float:
        mean = (x + y / ratio) / 2
        delta = (y - x * ratio) / math.sqrt(6.8 * max(mean, 1) * ratio)
        tail = max(math.erfc(abs(delta) / math.sqrt(2)), 1e-12)
        return -100 * (math.log(tail) + math.log(prior[shape]))

    m, n = len(a), len(b)
    best = {(0, 0): (0.0, None)}
    for i in range(m + 1):
        for j in range(n + 1):
            if i == j == 0:
                continue
            options = []
            for (p, q) in prior:
                if i >= p and j >= q and (i - p, j - q) in best:
                    options.append((best[(i - p, j - q)][0] + cost(sum(a[i - p : i]), sum(b[j - q : j]), (p, q)), (p, q)))
            best[(i, j)] = min(options)
    alone, i, j = set(), m, n
    while i or j:
        p, q = best[(i, j)][1]
        if (p, q) == (1, 0):
            alone.add(i - 1)
        i, j = i - p, j - q
    return alone

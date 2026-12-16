"""Put a whole check together: one original, any number of language versions."""

from __future__ import annotations

import numpy as np

from . import figures, memory
from .align import centre
from .check import Version, compare, usual
from .param2 import unit

SMALL = 512          # Param 2 vectors can be cut to their first 512 numbers; enough for the memory


def small(vectors: np.ndarray) -> np.ndarray:
    return unit(vectors[:, :SMALL])


def meaning(version: Version) -> np.ndarray:
    """The short, centred vectors that the translation memory is searched with."""
    return small(centre(version.vectors, usual(version.language)))


def _votes(comparisons: dict[str, dict], versions: dict[str, Version], language: str, clash: dict) -> list[str]:
    """Which other versions give the figure the way the original does."""
    wanted = figures.figures(clash["source"])
    plain = clash["source"].replace(",", "")
    agree = []
    for other, found in comparisons.items():
        if other == language:
            continue
        said = [
            f for match in found["matches"] if set(match["s"]) & set(clash["s"])
            for j in match["t"] for f in figures.figures(versions[other].points[j].text)
        ]
        if not figures.missing_from(wanted, said) or plain in {f.shown.replace(",", "") for f in said}:
            agree.append(other)
    return agree


def has_figures(text: str) -> bool:
    """Does the point give an amount, a date or another telling figure?"""
    return any(f.telling or f.number >= 1900 for f in figures.figures(text))


def _points(version: Version) -> list[dict]:
    listed = []
    for point in version.points:
        entry: dict = {"text": point.text, "block": point.block}
        if point.heading:
            entry["heading"] = True
        elif has_figures(point.text):
            entry["figures"] = True
        listed.append(entry)
    return listed


def build(source: Version, versions: dict[str, Version], past: memory.Memory, notice: str = "") -> dict:
    """Everything the screen shows about one notice. Makes no model call."""
    comparisons = {code: compare(source, version) for code, version in versions.items()}
    clean = meaning(source)
    report = {
        "language": source.language,
        "points": _points(source),
        "versions": {},
    }
    for code, found in comparisons.items():
        for clash in found["figures"]:
            clash["agree"] = _votes(comparisons, versions, code, clash)
        language = versions[code].language
        before = {
            i: hits for i, state in enumerate(found["source_status"])
            if state == "missing" and (hits := past.find(clean[i], language, skip_notice=notice))
        }
        report["versions"][code] = {"language": language, "points": _points(versions[code]), **found, "before": before}
    return report

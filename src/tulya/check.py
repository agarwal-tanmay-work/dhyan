"""Compare two versions of a notice and say, point by point, what one of them leaves out."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import figures, param2
from .align import Alignment, Match, Settings, align, centre
from .segment import Point, letters

DATA = Path(__file__).resolve().parents[1] / "data"

# Two points of the same notice say the same thing above these levels (document average
# removed). A headline repeats the body on purpose, so it needs less to count as a repeat.
REPEATS_HEADLINE = 0.45
REPEATS_BODY = 0.65
# A telling figure (Rs. 4,111 crore) that nothing else explains settles a doubtful pair, as
# long as the two sentences are at least this related.
FIGURE_NEEDS = 0.15


@dataclass
class Version:
    """One language version of a notice, with the Param 2 vector of each of its points."""

    language: str
    points: list[Point]
    vectors: np.ndarray

    @classmethod
    def of(
        cls, language: str, points: list[Point], why: str,
        api_key: str | None = None, usage: param2.Usage | None = None,
    ) -> Version:
        return cls(language, points, param2.embed([p.text for p in points], why, api_key, usage))


@lru_cache(maxsize=1)
def _usual() -> dict[str, np.ndarray]:
    """The average sentence vector of each language. Needed only for very short texts."""
    path = DATA / "usual.npz"
    if not path.exists():
        return {}
    with np.load(path) as stored:
        return {code: stored[code].astype(np.float32) for code in stored.files}


def usual(language: str) -> np.ndarray | None:
    known = _usual()
    return known.get(language.split("-", maxsplit=1)[0], known.get("all"))


def repeats(version: Version) -> dict[int, int]:
    """Points that only repeat another point of the same notice: {repeat: the point it repeats}.

    The headline and the lines under it repeat the body. The body sentence is the one kept.
    """
    if len(version.points) < 2:
        return {}
    v = centre(version.vectors, usual(version.language))
    sims = v @ v.T
    body = [i for i, p in enumerate(version.points) if p.block >= 0 and not p.heading]
    found: dict[int, int] = {}
    for i, point in enumerate(version.points):
        if point.heading:
            continue
        others = [j for j in body if j != i and j not in found]
        if not others:
            continue
        mine = figures.figures(point.text)
        telling = [f for f in mine if f.telling]
        j = max(others, key=lambda k: sims[i, k])
        if sims[i, j] >= (REPEATS_HEADLINE if point.block < 0 else REPEATS_BODY):
            if not figures.missing_from(mine, figures.figures(version.points[j].text)):
                found[i] = j
        elif point.block < 0 and telling:
            # "Target: 2.5 lakh beneficiaries" over a long sentence that says so among other things.
            same = [k for k in others if sims[i, k] >= FIGURE_NEEDS / 2
                    and not figures.missing_from(telling, figures.figures(version.points[k].text))]
            if same:
                found[i] = max(same, key=lambda k: sims[i, k])
    return found


def _rescue(own: Version, other: Version, status: list[str], owners: dict[int, list[int]], sims: np.ndarray) -> dict[int, int]:
    """Leftover points that the other version does carry after all: {point: where}.

    1. It has a telling figure, the other sentence has it too, and the points already matched
       to that sentence do not explain the figure.
    2. It is a headline, and some sentence says it clearly. Headlines repeat the body on
       purpose, so the sentence may already belong to a body point.
    """
    found = {}
    theirs = [figures.figures(p.text) for p in other.points]
    for i, point in enumerate(own.points):
        if status[i] != "missing" or point.heading or not len(other.points):
            continue
        telling = [f for f in figures.figures(point.text) if f.telling]
        order = np.argsort(-sims[i])
        if telling:
            for j in order[:6]:
                explained = [f for k in owners.get(int(j), []) for f in figures.figures(own.points[k].text)]
                if sims[i, j] < FIGURE_NEEDS or figures.missing_from(telling, theirs[j]):
                    continue
                if figures.missing_from(telling, explained):
                    found[i] = int(j)
                    break
        elif point.block < 0 and sims[i, order[0]] >= REPEATS_HEADLINE:
            found[i] = int(order[0])
    return found


def _settle(points: list[Point], status: list[str], repeat: dict[int, int], loose: set[int]) -> list[str]:
    """Turn the aligner's words into what a reader needs to know about each point.

    there    the other version says it
    check    something similar is there, but a person should look
    missing  the other version does not say it
    repeat   not matched, but the same thing is said by a point that is there
    label    a heading, which says nothing by itself
    """
    final = []
    twins: dict[int, list[int]] = {i: [j] for i, j in repeat.items()}
    for i, j in repeat.items():
        twins.setdefault(j, []).append(i)
    for i, (point, state) in enumerate(zip(points, status, strict=True)):
        if point.heading:
            final.append("label")
        elif state != "missing":
            final.append("check" if i in loose else "there")
        elif any(status[j] != "missing" for j in twins.get(i, [])):
            final.append("repeat")
        else:
            final.append("missing")
    return final


def _attach(found: Alignment, here: int, there: int, side: str, score: float) -> None:
    """Record a rescued point in the match its partner belongs to, or in a new one."""
    for match in found.matches:
        if there in (match.all_target if side == "source" else match.all_source):
            (match.folded_source if side == "source" else match.folded_target).append(here)
            return
    pair = ([here], [there]) if side == "source" else ([there], [here])
    found.matches.append(Match(*pair, score))
    (found.target_status if side == "source" else found.source_status)[there] = "matched"


def compare(source: Version, target: Version, cfg: Settings = Settings()) -> dict:
    """What `target` leaves out of `source`, and what it adds. Makes no model call."""
    found: Alignment = align(
        source.vectors, target.vectors,
        [letters(p.text) for p in source.points], [letters(p.text) for p in target.points],
        usual(source.language), usual(target.language), cfg,
    )
    s, t = centre(source.vectors, usual(source.language), cfg), centre(target.vectors, usual(target.language), cfg)
    sims = s @ t.T
    by_target = {j: m.all_source for m in found.matches for j in m.all_target}
    by_source = {i: m.all_target for m in found.matches for i in m.all_source}
    for i, j in _rescue(source, target, found.source_status, by_target, sims).items():
        found.source_status[i] = "folded"
        _attach(found, i, j, "source", float(sims[i, j]))
    for j, i in _rescue(target, source, found.target_status, by_source, sims.T).items():
        found.target_status[j] = "folded"
        _attach(found, j, i, "target", float(sims[i, j]))

    repeat_s, repeat_t = repeats(source), repeats(target)
    unsure = [m for m in found.matches if m.score < cfg.sure]
    src = _settle(source.points, found.source_status, repeat_s, {i for m in unsure for i in m.all_source})
    tgt = _settle(target.points, found.target_status, repeat_t, {j for m in unsure for j in m.all_target})

    differ, absent = [], []
    passages = [
        (" ".join(source.points[i].text for i in m.all_source), " ".join(target.points[j].text for j in m.all_target))
        for m in found.matches
    ]
    alone = [p.text for p, state in zip(target.points, found.target_status, strict=True) if state == "missing"]
    for match, texts, spare in zip(found.matches, passages, figures.spare_figures(passages, alone), strict=True):
        if match.score < cfg.sure:
            continue                                   # not surely the same passage: nothing to compare
        place = {"s": match.all_source, "t": match.all_target}
        wrong, gone = figures.compare_figures(*texts, spare, one_to_one=len(place["s"]) == len(place["t"]) == 1)
        differ += [{**place, "source": mine, "target": theirs} for mine, theirs in wrong]
        if gone:
            absent.append({**place, "figures": gone})

    # A point counts once: labels say nothing, and a headline that repeats the body is not extra.
    counted = [i for i, p in enumerate(source.points) if not p.heading and i not in repeat_s]
    nearest = sims.argmax(1) if len(target.points) else []
    return {
        "source_status": src,
        "target_status": tgt,
        "matches": [
            {"s": m.all_source, "t": m.all_target, "score": round(m.score, 3), "how": m.how}
            for m in sorted(found.matches, key=lambda m: m.all_source[0])
        ],
        "figures": differ,
        "absent": absent,
        "counted": counted,
        "carried": sum(src[i] in ("there", "repeat") for i in counted),
        "to_check": sum(src[i] == "check" for i in counted),
        "nearest": {i: int(nearest[i]) for i, state in enumerate(src) if state == "missing" and len(target.points)},
    }

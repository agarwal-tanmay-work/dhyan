"""Match the points of two notices by meaning, and find the points with no match.

A similarity search is not enough for this. Ask "is this point in the Tamil version?" and
a search returns the closest Tamil sentence, which is often close because it is about the
same scheme, not because it says the same thing. So Dhyan aligns the two notices as wholes:

    a sentence that is already the translation of one point cannot vouch for another.

The method is plain arithmetic on Param 2 vectors:

0. Clean the vectors. In a notice about one scheme every sentence resembles every other, and
   each language adds its own offset. Both are shared by the whole document, so Dhyan takes
   the document's average away from each sentence, and then asks how much closer two
   sentences are than their neighbours are, not how close they are. This needs no training
   and no extra model call, and it matters most for the languages that score lowest
   (Manipuri, Kashmiri, Santali). The second half of the idea is CSLS (Conneau et al., 2018).
1. Walk both notices in order and pick the set of matches with the highest total score
   (dynamic programming). One sentence may match two or three, because translators split
   and join sentences, but a joined match must beat its own parts.
2. Pair up leftovers that were moved to another place in the notice.
3. Give a leftover a second chance inside an existing match. If adding it makes the match
   more similar, the translator folded it in. Length is the tie-breaker: a sentence that is
   as long as two originals together probably holds both.

What is still left over is missing from the other version.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass(frozen=True)
class Settings:
    """The cut-offs. Chosen once on the development documents, then frozen."""

    match: float = 0.09       # how much closer than its neighbours a match must be
    moved: float = 0.17       # the same, when the order of the notice does not support it
    join_gain: float = 0.02   # joining sentences must raise the similarity by this much
    fold_gain: float = 0.03   # step 3: a folded-in point must raise the match by this much
    fold_extra: float = 0.0   # the same for a sentence that looks added: part of a split, or new?
    length: float = 0.15      # how much the lengths count, next to the meaning
    sure: float = 0.50        # matches below this similarity are shown as "please check"
    neighbours: int = 3       # how many neighbours set the local level
    shrink: float = 8.0       # how many sentences' worth of trust the usual average gets


@dataclass
class Match:
    source: list[int]
    target: list[int]
    score: float
    how: str = "matched"                          # matched | moved
    folded_source: list[int] = field(default_factory=list)
    folded_target: list[int] = field(default_factory=list)

    @property
    def all_source(self) -> list[int]:
        return sorted(self.source + self.folded_source)

    @property
    def all_target(self) -> list[int]:
        return sorted(self.target + self.folded_target)


@dataclass
class Alignment:
    matches: list[Match]
    source_status: list[str]                      # matched | moved | folded | missing
    target_status: list[str]
    source_score: list[float]                     # the similarity that decided the status
    target_score: list[float]


_SHAPES = [(1, 1), (1, 2), (2, 1), (1, 3), (3, 1), (2, 2)]


def _unit(v: np.ndarray) -> np.ndarray:
    return v / max(float(np.linalg.norm(v)), 1e-9)


def blend(vectors: np.ndarray, weights: np.ndarray, rows: list[int]) -> np.ndarray:
    """Vector of several sentences taken together, weighted by length.

    Param 2 averages over the words of a text, so the average of its parts is a close
    stand-in for the vector of the joined text, and it costs no extra model call.
    """
    return _unit((vectors[rows] * weights[rows, None]).sum(0))


def _runs(vectors: np.ndarray, weights: np.ndarray, size: int) -> np.ndarray:
    """Unit vectors of every run of `size` neighbouring sentences."""
    count = len(vectors) - size + 1
    if count <= 0:
        return np.zeros((0, vectors.shape[1]), np.float32)
    total = sum(vectors[k : k + count] * weights[k : k + count, None] for k in range(size))
    return total / np.maximum(np.linalg.norm(total, axis=1, keepdims=True), 1e-9)


def centre(vectors: np.ndarray, usual: np.ndarray | None, cfg: Settings = Settings()) -> np.ndarray:
    """Take the document's average away from every sentence.

    A short text has no reliable average of its own, so it is mixed with `usual`, the average
    sentence of that language.
    """
    if not len(vectors):
        return vectors
    if usual is None:
        mean = vectors.mean(0)
    else:
        mean = (vectors.sum(0) + cfg.shrink * usual) / (len(vectors) + cfg.shrink)
    out = vectors - mean
    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)


def _levels(sims: np.ndarray, k: int) -> np.ndarray:
    """For each row, the similarity of its neighbours: the next best `k` after the best one.

    Never below zero: in a very short text there may be no neighbours to speak of.
    """
    ranked = -np.sort(-sims, axis=1)[:, 1 : k + 1]
    return np.maximum(ranked.sum(1) / k, 0.0)


def _runs_without(vectors: np.ndarray, weights: np.ndarray, size: int, drop: int) -> tuple[np.ndarray, np.ndarray]:
    """The same runs with one of their sentences left out, and their lengths."""
    count = len(vectors) - size + 1
    keep = [k for k in range(size) if k != drop]
    total = sum(vectors[k : k + count] * weights[k : k + count, None] for k in keep)
    return total / np.maximum(np.linalg.norm(total, axis=1, keepdims=True), 1e-9), sum(weights[k : k + count] for k in keep)


def _run_sum(values: np.ndarray, size: int) -> np.ndarray:
    count = max(len(values) - size + 1, 0)
    return sum(values[k : k + count] for k in range(size))


def _misfit(size_s, size_t, ratio: float):
    """How far the two lengths are from being translations of each other. Zero is perfect."""
    return np.abs(np.log(np.maximum(size_t, 1.0) / (ratio * np.maximum(size_s, 1.0))))


def _shape_values(
    s: np.ndarray, t: np.ndarray, ws: np.ndarray, wt: np.ndarray,
    level_s: np.ndarray, level_t: np.ndarray, ratio: float, cfg: Settings,
):
    """Similarity and worth of every possible match of every shape."""
    runs_s = {k: _runs(s, ws, k) for k in (1, 2, 3)}
    runs_t = {k: _runs(t, wt, k) for k in (1, 2, 3)}
    sim = {(a, b): runs_s[a] @ runs_t[b].T for a, b in _SHAPES}
    worth = {}
    for (a, b), score in sim.items():
        if not score.size:
            worth[(a, b)] = score
            continue
        level = (_run_sum(level_s, a)[:, None] / a + _run_sum(level_t, b)[None, :] / b) / 2
        value = score - level - cfg.match
        allowed = value > 0
        if (a, b) != (1, 1):
            fit = _misfit(_run_sum(ws, a)[:, None], _run_sum(wt, b)[None, :], ratio)
            # Every sentence of a joined match must pull its weight: leave out each in turn.
            for drop in range(a if a > 1 else 0):
                kept, size = _runs_without(s, ws, a, drop)
                allowed &= score - kept @ runs_t[b].T + cfg.length * (
                    _misfit(size[:, None], _run_sum(wt, b)[None, :], ratio) - fit) >= cfg.join_gain
            for drop in range(b if b > 1 else 0):
                kept, size = _runs_without(t, wt, b, drop)
                allowed &= score - runs_s[a] @ kept.T + cfg.length * (
                    _misfit(_run_sum(ws, a)[:, None], size[None, :], ratio) - fit) >= cfg.join_gain
        worth[(a, b)] = np.where(allowed, value, -np.inf)
    return sim, worth


def _length_ratio(sims: np.ndarray, ws: np.ndarray, wt: np.ndarray) -> float:
    """How long this translation usually is per letter of the original.

    Read off the pairs that choose each other, which are the surest ones in the document.
    """
    if not sims.size:
        return 1.0
    to, back = sims.argmax(1), sims.argmax(0)
    pairs = [(i, j) for i, j in enumerate(to) if back[j] == i]
    return float(np.median([wt[j] / max(ws[i], 1.0) for i, j in pairs])) or 1.0


def _in_order(
    s: np.ndarray, t: np.ndarray, ws: np.ndarray, wt: np.ndarray,
    level_s: np.ndarray, level_t: np.ndarray, ratio: float, cfg: Settings,
) -> list[Match]:
    """Step 1: the best set of matches that keeps both notices in order."""
    m, n = len(s), len(t)
    sim, worth = _shape_values(s, t, ws, wt, level_s, level_t, ratio, cfg)
    best = np.zeros((m + 1, n + 1))
    step = np.zeros((m + 1, n + 1), np.int8)      # 0: skip a target, 1: skip a source, 2+: a match
    for i in range(1, m + 1):
        row, choice = best[i - 1].copy(), np.ones(n + 1, np.int8)
        for k, (a, b) in enumerate(_SHAPES):
            if i < a or n < b:
                continue
            candidate = np.full(n + 1, -np.inf)
            candidate[b:] = best[i - a, : n + 1 - b] + worth[(a, b)][i - a]
            better = candidate > row
            row[better], choice[better] = candidate[better], k + 2
        running = np.maximum.accumulate(row)
        choice[running > row] = 0
        best[i], step[i] = running, choice

    matches, i, j = [], m, n
    while i > 0 and j > 0:
        if step[i, j] == 0:
            j -= 1
        elif step[i, j] == 1:
            i -= 1
        else:
            a, b = _SHAPES[step[i, j] - 2]
            i, j = i - a, j - b
            matches.append(Match(list(range(i, i + a)), list(range(j, j + b)), float(sim[(a, b)][i, j])))
    return matches[::-1]


def _second_chance(
    matches: list[Match], own: np.ndarray, other: np.ndarray, w_own: np.ndarray, w_other: np.ndarray,
    left: list[int], side: str, ratio: float, cfg: Settings,
) -> dict[int, float]:
    """Step 3: leftovers on one side that belong inside an existing match."""
    folded = {}
    needed = cfg.fold_gain if side == "source" else cfg.fold_extra
    for i in left:
        best_gain, best = needed, None
        for match in matches:
            rows, across = (match.all_source, match.all_target) if side == "source" else (match.all_target, match.all_source)
            if min(abs(i - r) for r in rows) > 3:
                continue                          # a translator folds a point into its surroundings
            anchor = blend(other, w_other, across)
            before = float(blend(own, w_own, rows) @ anchor)
            after = float(blend(own, w_own, rows + [i]) @ anchor)
            facing, kept = w_other[across].sum(), w_own[rows].sum()
            longer = _misfit(kept, facing, ratio) - _misfit(kept + w_own[i], facing, ratio)
            gain = after - before + cfg.length * float(longer)
            if gain >= best_gain:
                best_gain, best = gain, (match, after)
        if best:
            match, score = best
            (match.folded_source if side == "source" else match.folded_target).append(i)
            folded[i] = score
    return folded


def align(
    s: np.ndarray, t: np.ndarray, source_lengths: list[int], target_lengths: list[int],
    usual_s: np.ndarray | None = None, usual_t: np.ndarray | None = None, cfg: Settings = Settings(),
) -> Alignment:
    """Align two notices, given the Param 2 vector and the length of each of their points.

    `usual_s` and `usual_t` are the average sentence vectors of the two languages, if known.
    """
    s, t = centre(s, usual_s, cfg), centre(t, usual_t, cfg)
    ws, wt = np.asarray(source_lengths, np.float32), np.asarray(target_lengths, np.float32)
    m, n = len(s), len(t)
    status_s, status_t = ["missing"] * m, ["missing"] * n
    sims = s @ t.T if m and n else np.zeros((m, n))
    level_s, level_t = _levels(sims, cfg.neighbours), _levels(sims.T, cfg.neighbours)
    ratio = _length_ratio(sims, ws, wt)
    matches = _in_order(s, t, ws, wt, level_s, level_t, ratio, cfg) if m and n else []
    score_s = [float(sims[i].max()) if n else 0.0 for i in range(m)]
    score_t = [float(sims[:, j].max()) if m else 0.0 for j in range(n)]

    def settle(match: Match) -> None:
        for i in match.source:
            status_s[i], score_s[i] = match.how, match.score
        for j in match.target:
            status_t[j], score_t[j] = match.how, match.score

    for match in matches:
        settle(match)

    # Step 2: leftovers that moved.
    closer = sims - (level_s[:, None] + level_t[None, :]) / 2
    left_s = [i for i in range(m) if status_s[i] == "missing"]
    left_t = [j for j in range(n) if status_t[j] == "missing"]
    while left_s and left_t:
        block = closer[np.ix_(left_s, left_t)]
        x, y = np.unravel_index(int(block.argmax()), block.shape)
        if block[x, y] < cfg.moved:
            break
        match = Match([left_s[x]], [left_t[y]], float(sims[left_s[x], left_t[y]]), how="moved")
        matches.append(match)
        settle(match)
        left_s.pop(x)
        left_t.pop(y)

    # Step 3: leftovers folded into a neighbour by the translator.
    for side, own, other, w_own, w_other, left, status, score, rate in (
        ("source", s, t, ws, wt, left_s, status_s, score_s, ratio),
        ("target", t, s, wt, ws, left_t, status_t, score_t, 1 / ratio),
    ):
        for i, value in _second_chance(matches, own, other, w_own, w_other, left, side, rate, cfg).items():
            status[i], score[i] = "folded", value

    matches.sort(key=lambda match: match.all_source[0])
    return Alignment(matches, status_s, status_t, score_s, score_t)

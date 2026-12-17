"""One verdict per item: the rule checks for every item, the Param 2 checks where vectors exist."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np

from .. import param2
from . import meaning, rules
from .items import Found, Issue, Pair

CALIBRATION = Path(__file__).resolve().parents[2] / "data" / "bench" / "calibration.json"


@dataclass
class Verdict:
    id: str
    level: str                                   # broken | weakened | check | clean
    issues: list[Issue] = field(default_factory=list)
    scores: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {"id": self.id, "level": self.level, "issues": [asdict(i) for i in self.issues], "scores": self.scores}


@lru_cache(maxsize=1)
def calibration() -> dict:
    """Per language: the usual length of a translated question against its English, and the usual
    Param 2 similarity of a question to its English (median, spread). Measured once on whole
    benchmarks by evaluation/bench_build.py, so that a single item can be judged on its own."""
    if CALIBRATION.exists():
        return json.loads(CALIBRATION.read_text(encoding="utf-8"))
    return {"ratio": {}, "question": {}}


def typical(similarities: list[float]) -> tuple[float, float]:
    """Median and spread (1.4826 times the median absolute deviation) of question similarity."""
    values = np.asarray(similarities, dtype=float)
    middle = float(np.median(values))
    return middle, float(1.4826 * np.median(np.abs(values - middle))) or 0.05


def card(pair: Pair, verdict: Verdict, longest: int = 1400) -> dict:
    """One audited item as the web app shows it: both texts, the right answer and every issue."""
    cut = lambda s: s if len(s) <= longest else s[:longest] + " …"  # noqa: E731
    return {
        "id": pair.id, "subject": pair.english.subject, "answer": pair.english.answer, "level": verdict.level,
        "issues": [asdict(i) for i in verdict.issues], "scores": verdict.scores,
        "english": {"question": cut(pair.english.question), "options": list(pair.english.options)},
        "translated": {"question": cut(pair.translated.question), "options": list(pair.translated.options)},
    }


def audit_pairs(
    pairs: list[Pair],
    *,
    use_model: bool = True,
    why: str = "audit: benchmark items",
    api_key: str | None = None,
    usage: param2.Usage | None = None,
) -> list[Verdict]:
    """Audit every pair. With `use_model`, Param 2 is asked for the vectors it does not have yet."""
    known = calibration()
    founds = [Found() for _ in pairs]
    for pair, found in zip(pairs, founds, strict=True):
        rules.check(pair, found, known["ratio"].get(pair.language, 1.0))

    if use_model and pairs:
        vectors = meaning.embed(pairs, why, api_key, usage)
        by_language: dict[str, list[float]] = {}
        for pair, v in zip(pairs, vectors, strict=True):
            by_language.setdefault(pair.language, []).append(float(v.translated[0] @ v.english[0]))
        # The yardstick is the human translation measured once (calibration.json). A batch is
        # only its own yardstick when there is none: a batch of broken items would hide itself.
        usual: dict[str, tuple[float, float] | None] = {}
        for language, values in by_language.items():
            stored = known["question"].get(language)
            usual[language] = tuple(stored) if stored else (typical(values) if len(values) >= 30 else None)
        for pair, v, found in zip(pairs, vectors, founds, strict=True):
            meaning.check(pair, v, found, usual[pair.language])

    return [Verdict(p.id, f.level, f.issues, f.scores) for p, f in zip(pairs, founds, strict=True)]

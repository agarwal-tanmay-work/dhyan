"""Test 1. Known gaps in all 22 languages.

We remove known sentences from professional translations and ask each method which ones are
gone. Every method's cut-offs are chosen on the 6 development documents. The numbers we
report come from the 10 test documents, which were not looked at while choosing.

    python evaluation/seeded_gaps.py            report on the test documents
    python evaluation/seeded_gaps.py --tune     search the cut-offs on the development documents
"""

from __future__ import annotations

import csv
import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

from in22_documents import DEV, INDIAN, ROOT, TEST, Case, damage, documents, table

from baselines import keyword_similarity, length_alignment
from tulya import param2
from tulya.align import Settings
from tulya.check import Version, compare
from tulya.languages import LANGUAGES
from tulya.segment import Point

TRIALS = 6
RESULTS = Path(__file__).parent / "results"


def load(doc_numbers: range, trials: int) -> list[tuple[Case, np.ndarray, np.ndarray]]:
    data = table()
    docs = documents(data)
    loaded = []
    for k in doc_numbers:
        for language in INDIAN:
            for trial in range(trials):
                case = damage(data, docs, k, language, trial)
                loaded.append((case, param2.embed(case.source, "evaluation"), param2.embed(case.target, "evaluation")))
    return loaded


def tulya_says(case: Case, s: np.ndarray, t: np.ndarray, cfg: Settings = Settings()) -> tuple[set[int], set[int]]:
    """What the product reports: (points left out, sentences added)."""
    found = compare(
        Version("en", [Point(x, i, False) for i, x in enumerate(case.source)], s),
        Version(case.language, [Point(x, i, False) for i, x in enumerate(case.target)], t),
        cfg,
    )
    return tuple({i for i, state in enumerate(found[side]) if state == "missing"} for side in ("source_status", "target_status"))


def score(pairs: list[tuple[set[int], set[int], int]]) -> dict[str, float]:
    """pairs of (truly missing, said to be missing, number of sentences)."""
    hit = sum(len(truth & said) for truth, said, _ in pairs)
    said = sum(len(said) for _, said, _ in pairs)
    truth = sum(len(truth) for truth, _, _ in pairs)
    present = sum(n - len(truth) for truth, _, n in pairs)
    precision, recall = hit / said if said else 0.0, hit / truth if truth else 0.0
    return {
        "found": recall,
        "right": precision,
        "f1": 2 * precision * recall / (precision + recall) if hit else 0.0,
        "false_alarms": (said - hit) / present if present else 0.0,
        "gaps": truth,
        "sentences": sum(n for _, _, n in pairs),
    }


def best_cutoff(similarities: list[tuple[Case, np.ndarray]]) -> float:
    grid = np.unique(np.quantile(np.concatenate([x.max(1) for _, x in similarities]), np.linspace(0, 0.6, 121)))
    return float(max(grid, key=lambda cut: score(
        [(c.missing, set(np.flatnonzero(x.max(1) < cut).tolist()), len(c.source)) for c, x in similarities])["f1"]))


def tune() -> None:
    """Change one cut-off at a time, keep the best, go round twice."""
    cases = load(range(DEV), 3)
    grid = {
        "match": (0.03, 0.06, 0.09, 0.12, 0.15, 0.18, 0.22),
        "moved": (0.08, 0.11, 0.14, 0.17, 0.20, 0.25),
        "length": (0.05, 0.10, 0.15, 0.20),
        "fold_gain": (0.02, 0.03, 0.05, 0.07),
        "join_gain": (0.0, 0.02, 0.04),
    }

    def f1(cfg: Settings) -> dict[str, float]:
        said = [(c, *tulya_says(c, s, t, cfg)) for c, s, t in cases]
        gaps = score([(c.missing, left_out, len(c.source)) for c, left_out, _ in said])
        extra = score([(c.added, added, len(c.target)) for c, _, added in said])
        return {**gaps, "extra": (round(extra["f1"], 3), round(extra["found"], 3), round(extra["right"], 3))}

    best = Settings()
    for _ in range(2):
        for name, values in grid.items():
            tried = {value: f1(replace(best, **{name: value})) for value in values}
            print(name, {v: (round(r["f1"], 4), round(r["found"], 3), round(r["right"], 3), "extra", r["extra"]) for v, r in tried.items()}, flush=True)
            best = replace(best, **{name: max(tried, key=lambda v: tried[v]["f1"])})
    print(best)


def report() -> None:
    dev = load(range(DEV), 4)
    keyword_dev = [(c, keyword_similarity(c.source, c.target)) for c, _, _ in dev]
    cut_keyword = best_cutoff(keyword_dev)
    cut_nearest = best_cutoff([(c, s @ t.T) for c, s, t in dev])

    said: dict[str, dict[str, list]] = {m: {code: [] for code in INDIAN} for m in ("tulya", "nearest", "keyword", "length")}
    extras, lines = [], []
    for case, s, t in load(range(DEV, DEV + TEST), TRIALS):
        n = len(case.source)
        left_out, added = tulya_says(case, s, t)
        extras.append((case.added, added, len(case.target)))
        answers = {
            "tulya": left_out,
            "nearest": set(np.flatnonzero((s @ t.T).max(1) < cut_nearest).tolist()),
            "keyword": set(np.flatnonzero(keyword_similarity(case.source, case.target).max(1) < cut_keyword).tolist()),
            "length": length_alignment(case.source, case.target),
        }
        for method, answer in answers.items():
            said[method][case.language].append((case.missing, answer, n))
        lines.append([case.doc, case.language, *(" ".join(map(str, sorted(x))) for x in (case.missing, *answers.values()))])

    out = {
        "what": "Sentences removed from IN22-Gen translations, test documents only",
        "documents": TEST, "trials": TRIALS, "settings": Settings().__dict__,
        "cutoffs_of_baselines": {"keyword": cut_keyword, "nearest": cut_nearest},
        "overall": {m: score([p for pairs in by.values() for p in pairs]) for m, by in said.items()},
        "added_sentences": score(extras),
        "by_language": {code: {m: score(by[code]) for m, by in said.items()} for code in INDIAN},
    }
    RESULTS.mkdir(exist_ok=True)
    with open(RESULTS / "seeded_cases.csv", "w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["document", "language", "sentences removed", *(f"{m} said" for m in said)])
        writer.writerows(lines)
    (RESULTS / "seeded_gaps.json").write_text(json.dumps(out, indent=1), encoding="utf-8")

    print("added   ", {k: round(v, 3) for k, v in out["added_sentences"].items()})
    for method, numbers in out["overall"].items():
        print(f"{method:8}", {k: round(v, 3) for k, v in numbers.items()})
    for code in sorted(INDIAN, key=lambda c: -out["by_language"][c]["tulya"]["f1"]):
        row = out["by_language"][code]
        print(f"{LANGUAGES[code].name:10}", *(f"{m}: found {row[m]['found']:.2f} right {row[m]['right']:.2f} |" for m in row))


def development() -> None:
    """The current settings on the development documents. For use while changing the method."""
    cases = load(range(DEV), 3)
    said = [(c, *tulya_says(c, s, t)) for c, s, t in cases]
    print("left out", {k: round(v, 4) for k, v in score([(c.missing, g, len(c.source)) for c, g, _ in said]).items()})
    print("added   ", {k: round(v, 4) for k, v in score([(c.added, a, len(c.target)) for c, _, a in said]).items()})


if __name__ == "__main__":
    tune() if "--tune" in sys.argv else development() if "--dev" in sys.argv else report()

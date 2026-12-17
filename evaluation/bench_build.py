"""Audit translated MMLU in 10 Indian languages, and write what the web app and the README show.

    python evaluation/bench_build.py

1. The rule checks run on every item of all 12 translated sets: 168,504 items, no model call.
2. A sample of 300 English items (question at most 1,000 characters, seed 2026) is the same in all
   12 sets. These 3,600 translated items, and their 300 English originals, are also checked with
   Param 2 Embedding. Vectors are kept in .cache, so a second run costs nothing; the vectors of the
   sample are written to evaluation/bench_vectors.npz so that anyone can repeat it without a key.
3. Writes src/data/bench/ (for the web app) and evaluation/results/bench_*.json (all numbers).
"""

from __future__ import annotations

import json
import random
import statistics
import sys
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "src"))

from bench_sources import SETS, aligned_rows, pairs  # noqa: E402

from tulya import param2  # noqa: E402
from tulya.bench import audit as audit_module  # noqa: E402
from tulya.bench import audit_pairs  # noqa: E402
from tulya.bench.audit import card  # noqa: E402
from tulya.bench.items import NOTES  # noqa: E402

SAMPLE, SEED, LONGEST = 300, 2026, 1000
EXAMPLES = 24                     # examples per kind of issue and set, shipped for the web app
DATA = HERE.parent / "src" / "data" / "bench"
RESULTS = HERE / "results"
VECTORS = HERE / "bench_vectors.npz"
ABOUT = {
    "sarvam": {"name": "Sarvam mmlu-indic", "how": "machine translation", "link": "https://huggingface.co/datasets/sarvamai/mmlu-indic"},
    "openai": {"name": "OpenAI MMMLU", "how": "professional human translation", "link": "https://huggingface.co/datasets/openai/MMMLU"},
}


def counts(verdicts) -> dict:
    levels = Counter(v.level for v in verdicts)
    kinds = Counter(i.kind for v in verdicts for i in {(i.kind, i.level): i for i in v.issues}.values())
    worst = Counter(f"{i.kind}:{i.level}" for v in verdicts for i in v.issues)
    return {"items": len(verdicts), **{k: levels.get(k, 0) for k in ("broken", "weakened", "check", "clean")},
            "kinds": dict(kinds.most_common()), "by_level": dict(worst.most_common())}


def ranges(rows: list[int]) -> list[list[int]]:
    """[[first, last], ...] of runs of consecutive rows: the clean rows of a set, written short."""
    out: list[list[int]] = []
    for r in rows:
        if out and r == out[-1][1] + 1:
            out[-1][1] = r
        else:
            out.append([r, r])
    return out


def main() -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / "sets").mkdir(exist_ok=True)
    RESULTS.mkdir(exist_ok=True)
    everything = {f"{source}-{language}": pairs(source, language) for source, language in SETS}

    # Calibration: the usual length of a translated question, against its English, per language.
    ratio = {}
    for language in sorted({language for _, language in SETS}):
        values = [len(p.translated.question) / len(p.english.question)
                  for key, ps in everything.items() if key.endswith(f"-{language}") for p in ps if len(p.english.question) >= 120]
        ratio[language] = round(statistics.median(values), 3)
    calibration = {"ratio": ratio, "question": {}}
    (DATA / "calibration.json").write_text(json.dumps(calibration, indent=1), encoding="utf-8")
    audit_module.calibration.cache_clear()

    # 1. Rules on every item.
    rules = {key: audit_pairs(ps, use_model=False) for key, ps in everything.items()}
    print("rules done", flush=True)

    # 2. The same sample of English items in every set, with Param 2.
    chosen = sorted(random.Random(SEED).sample(aligned_rows(LONGEST), SAMPLE))
    usage = param2.Usage()
    sample = {}
    for key, ps in everything.items():
        rows = [a if key.startswith("sarvam") else b for a, b in chosen]
        picked = [ps[r] for r in rows]
        sample[key] = (picked, audit_pairs(picked, use_model=True, why="build: benchmark audit sample", usage=usage))
        print(key, "sample done", usage, flush=True)

    # Question similarity in the human translations is the yardstick for one item on its own.
    for language in sorted({language for _, language in SETS}):
        values = [v.scores["question"] for key, (_, vs) in sample.items() if key == f"openai-{language}" for v in vs if "question" in v.scores]
        if not values:
            values = [v.scores["question"] for key, (_, vs) in sample.items() if key.endswith(f"-{language}") for v in vs if "question" in v.scores]
        calibration["question"][language] = [round(x, 4) for x in audit_module.typical(values)]
    (DATA / "calibration.json").write_text(json.dumps(calibration, indent=1), encoding="utf-8")

    # 3. Write it all.
    index = {"sample": {"size": SAMPLE, "seed": SEED, "longest_question": LONGEST}, "sources": ABOUT, "notes": NOTES, "sets": []}
    for key, ps in everything.items():
        source, language = key.split("-")
        verdicts = rules[key]
        picked, sampled = sample[key]
        found_rules, found_sample = counts(verdicts), counts(sampled)
        by_kind: dict[str, list[dict]] = {}
        rng = random.Random(f"{SEED}-{key}")
        flagged = [(p, v) for p, v in zip(ps, verdicts, strict=True) if v.level != "clean"]
        flagged += [(p, v) for p, v in zip(picked, sampled, strict=True) if any(i.kind in ("order", "same-meaning", "drift") for i in v.issues)]
        for p, v in flagged:
            for kind in {i.kind for i in v.issues}:
                by_kind.setdefault(kind, []).append(card(p, v))
        examples = {kind: rng.sample(found, min(EXAMPLES, len(found))) for kind, found in by_kind.items()}
        clean = [k for k, v in enumerate(verdicts) if v.level in ("clean", "check")]
        subjects = Counter(p.english.subject for p, v in zip(ps, verdicts, strict=True) if v.level == "broken")
        summary = {"id": key, "source": source, "language": language, "rules": found_rules, "sample": found_sample,
                   "broken_subjects": dict(subjects.most_common(8))}
        index["sets"].append(summary)
        (DATA / "sets" / f"{key}.json").write_text(json.dumps(
            {**summary, "examples": examples, "clean_rows": ranges(clean)},
            ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"{key}: rules {found_rules['broken']} broken of {found_rules['items']}; sample {found_sample['broken']} of {found_sample['items']}")

    index["usage"] = usage.__dict__
    (DATA / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    (RESULTS / "bench_audit.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")

    # The vectors of the sample, so the Param 2 checks can be repeated without a key.
    texts = sorted({t for picked, _ in sample.values() for p in picked
                    for t in (p.english.question, *p.english.options, p.translated.question, *p.translated.options)})
    found = param2.cache.get_many([param2.text_key(t) for t in texts])
    keys = [param2.text_key(t) for t in texts if param2.text_key(t) in found]
    np.savez_compressed(VECTORS, keys=np.array([np.frombuffer(k, np.uint8) for k in keys]),
                        vectors=param2.squeeze(np.stack([found[k] for k in keys])))
    print("vectors shipped:", len(keys), "texts", VECTORS.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    if "--offline" in sys.argv and VECTORS.exists():
        param2.cache.preload(VECTORS)
    main()

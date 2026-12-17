"""How well does the audit find a broken translation? Break good ones on purpose and count.

    python evaluation/bench_seeded.py            (needs a key, or the shipped vectors with --offline)

The base is the human translation (OpenAI MMMLU, Hindi and Bengali) of the 300 English items that
bench_build.py sampled: 600 items. Each item is broken in six ways that machine translation
breaks items in practice:

  swapped     the right answer and a wrong option trade places in the translation
  duplicated  a wrong option is replaced by the right answer's text
  number      a number of two or more digits in the question is changed
  cut         the question keeps only its first 40%
  other       the question is replaced by the question of another item
  garbled     the question becomes one word, repeated

A broken item counts as found if the audit flags it at all (anything but "left in English") and
did not already flag the unbroken item. Alarms on the 600 unbroken items are counted too.
Only the cut questions need new vectors from Param 2; every other text was embedded by
bench_build.py already. Writes evaluation/results/bench_seeded.json and src/data/bench/evaluation.json.
"""

from __future__ import annotations

import json
import random
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "src"))

from bench_build import LONGEST, SAMPLE, SEED, VECTORS  # noqa: E402
from bench_sources import aligned_rows, pairs  # noqa: E402

from tulya import param2  # noqa: E402
from tulya.bench import Item, Pair, audit_pairs  # noqa: E402
from tulya.bench.meaning import _has_words  # noqa: E402

MEANING = {"order", "same-meaning", "drift"}
IGNORED = {"english"}


def flagged(verdict, kinds: set[str] | None = None) -> bool:
    return any(i.kind not in IGNORED and (kinds is None or i.kind in kinds) for i in verdict.issues)


def broken_in(pair: Pair, how: str, rng: random.Random, others: list[Pair]) -> Pair | None:
    """`pair` broken in one way, or None when that way does not apply to it."""
    tr = pair.translated
    options = list(tr.options)
    key = pair.english.answer
    if how in ("swapped", "duplicated"):
        wrong = [j for j in range(len(options)) if j != key and _has_words(options[j]) and _has_words(options[key])
                 and options[j].strip() != options[key].strip()]
        if not wrong:
            return None
        j = rng.choice(wrong)
        if how == "swapped":
            options[key], options[j] = options[j], options[key]
        else:
            options[j] = options[key]
        return Pair(pair.id, pair.english, Item(tr.question, tuple(options), tr.answer, tr.subject), pair.language)
    question = tr.question
    if how == "number":
        found = [m for m in re.finditer(r"\d{2,}", question)]
        if not found:
            return None
        m = rng.choice(found)
        question = question[: m.start()] + str(int(m.group()) + 7) + question[m.end():]
    elif how == "cut":
        if len(pair.english.question) < 120:
            return None
        question = question[: int(len(question) * 0.4)]
    elif how == "other":
        question = rng.choice([o for o in others if o.id != pair.id]).translated.question
    elif how == "garbled":
        words = question.split()
        if not words:
            return None
        question = " ".join([words[0]] * 8)
    return Pair(pair.id, pair.english, Item(question, tr.options, tr.answer, tr.subject), pair.language)


WAYS = {
    "swapped": "The right answer and a wrong option trade places",
    "duplicated": "A wrong option becomes the right answer's text",
    "number": "A number in the question is changed",
    "cut": "The question keeps only its first 40%",
    "other": "The question is replaced by another item's",
    "garbled": "The question becomes one word, repeated",
}


def main() -> None:
    chosen = sorted(random.Random(SEED).sample(aligned_rows(LONGEST), SAMPLE))
    base = [p for language in ("hi", "bn") for p in (lambda all_: [all_[b] for _, b in chosen])(pairs("openai", language))]
    before = audit_pairs(base, use_model=True, why="evaluation: unbroken human translations")
    clean = [k for k, v in enumerate(before) if not flagged(v)]
    rows, usage = [], param2.Usage()
    for how, name in WAYS.items():
        rng = random.Random(f"{SEED}-{how}")
        made = [(k, broken_in(base[k], how, rng, base)) for k in clean]
        made = [(k, p) for k, p in made if p is not None]
        verdicts = audit_pairs([p for _, p in made], use_model=True, why=f"evaluation: broken on purpose ({how})", usage=usage)
        everything = {i.kind for v in verdicts for i in v.issues}
        share = lambda kinds, found=verdicts, n=len(made): f"{100 * sum(flagged(v, kinds) for v in found) / n:.1f}%"  # noqa: E731
        rows.append({"way": how, "name": name, "items": len(made),
                     "rules": share(everything - MEANING), "meaning": share(MEANING), "both": share(None)})
        print(rows[-1], flush=True)
    alarms = len(base) - len(clean)
    result = {
        "about": (f"The human translations (OpenAI MMMLU) of {SAMPLE} sampled MMLU questions, in Hindi and Bengali, "
                  f"broken on purpose in six ways. {len(clean)} of the {len(base)} items had no flag before they were "
                  f"broken and are used here; the other {alarms} were already flagged as they are."),
        "base": len(base), "unflagged": len(clean), "flagged_as_they_are": alarms, "rows": rows, "usage": usage.__dict__,
    }
    (HERE / "results" / "bench_seeded.json").write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    (HERE.parent / "src" / "data" / "bench" / "evaluation.json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    if "--offline" in sys.argv and VECTORS.exists():
        param2.cache.preload(VECTORS)
    main()

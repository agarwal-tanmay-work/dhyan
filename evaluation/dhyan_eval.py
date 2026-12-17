"""How well does Dhyan listen? Two tests.

    python evaluation/dhyan_eval.py

1. Routes on written caller turns (evaluation/dhyan_turns.json): 70 turns in 12 languages,
   written by us, each with the route a support supervisor would expect. The levels in
   src/dhyan/listen.py were tuned on these turns, so this shows that the routes work as
   designed, not how they do on new calls.
2. Topics on real requests (MASSIVE, Amazon, CC BY 4.0, via mteb/MassiveIntentClassification):
   people's requests to a voice assistant, localised by professional translators. A company gives
   five English examples per topic (60 topics); can Dhyan route Hindi, Tamil, Bengali, Telugu,
   Kannada, Malayalam and Urdu requests with them? Compared with word overlap, and with
   Param 2 without taking each language's usual direction away.

Writes evaluation/results/dhyan_eval.json and src/data/dhyan/evaluation.json.
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from dhyan.listen import Turn, _direction, listen  # noqa: E402
from tulya import param2  # noqa: E402

LANGUAGES = ["hi", "bn", "ta", "te", "kn", "ml", "ur"]   # the Indian languages in MASSIVE
PER_LANGUAGE, EXAMPLES, SEED = 200, 5, 2026
CACHE = HERE.parent / ".cache" / "massive"
EXPECT = {"anger": "de_escalate", "sadness": "gentle", "fear": "afraid", "distress": "safety", "confusion": "simplify", "satisfied": "close",
          "wants_human": "human", "urgency": "emergency", "abuse": "boundary", "anger+sadness": "angry_and_sad", "none": "continue"}


def massive(language: str, split: str) -> pd.DataFrame:
    """One split of MASSIVE for one language, from the Hugging Face repository, kept in .cache."""
    path = CACHE / f"{language}-{split}.parquet"
    if not path.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        url = f"https://huggingface.co/datasets/mteb/MassiveIntentClassification/resolve/main/{language}/{split}-00000-of-00001.parquet"
        reply = httpx.get(url, timeout=120, follow_redirects=True)
        reply.raise_for_status()
        path.write_bytes(reply.content)
    return pd.read_parquet(path)


def routes_on_written_turns() -> dict:
    turns = json.loads((HERE / "dhyan_turns.json").read_text(encoding="utf-8"))["turns"]
    right, misses = 0, []
    for label, language, text in turns:
        [h] = listen([Turn("caller", text, language)])
        if h.route["id"] == EXPECT[label]:
            right += 1
        else:
            misses.append({"expected": EXPECT[label], "got": h.route["id"], "language": language, "text": text})
    return {"turns": len(turns), "right": right, "misses": misses}


def topics_on_massive() -> dict:
    rng = random.Random(SEED)
    english = massive("en", "train")
    counts = english.label.value_counts()
    labels = sorted(counts[counts >= EXAMPLES].index)   # topics with at least five English examples
    examples = {lab: rng.sample(list(english[english.label == lab].text), EXAMPLES) for lab in labels}
    texts = [t for lab in labels for t in examples[lab]]
    raw = param2.embed(texts, "evaluation: English topic examples")
    out = {"topics": len(labels), "examples_per_topic": EXAMPLES, "languages": {}}
    for mode in ("centred", "raw"):
        vecs = _direction(raw, ["en"] * len(texts)) if mode == "centred" else raw
        cents = np.stack([vecs[k * EXAMPLES:(k + 1) * EXAMPLES].mean(0) for k in range(len(labels))])
        cents /= np.linalg.norm(cents, axis=1, keepdims=True)
        for language in LANGUAGES:
            test = (lambda t: t[t.label.isin(labels)])(massive(language, "test")).sample(PER_LANGUAGE, random_state=SEED)
            v = param2.embed(list(test.text), f"evaluation: MASSIVE {language}")
            if mode == "centred":
                v = _direction(v, [language] * len(v))
            got = [labels[i] for i in (v @ cents.T).argmax(1)]
            out["languages"].setdefault(language, {})[mode] = round(float(np.mean([g == t for g, t in zip(got, test.label, strict=True)])), 3)
    # Word overlap with the English examples: what a keyword router would do.
    words = {lab: {w.lower() for t in examples[lab] for w in t.split()} for lab in labels}
    for language in LANGUAGES:
        test = (lambda t: t[t.label.isin(labels)])(massive(language, "test")).sample(PER_LANGUAGE, random_state=SEED)
        got = [max(labels, key=lambda lab: len(words[lab] & {w.lower() for w in t.split()})) for t in test.text]
        out["languages"][language]["keywords"] = round(float(np.mean([g == t for g, t in zip(got, test.label, strict=True)])), 3)
    out["chance"] = round(1 / len(labels), 3)
    out["mean"] = {m: round(float(np.mean([v[m] for v in out["languages"].values()])), 3) for m in ("centred", "raw", "keywords")}
    return out


def main() -> None:
    usage = param2.Usage()
    result = {"written_turns": routes_on_written_turns(), "massive": topics_on_massive()}
    result["note"] = "Levels tuned on the written turns; MASSIVE was not used for tuning. Dhyan routes topics on the raw vectors."
    print(json.dumps({k: v for k, v in result.items() if k != "written_turns"}, indent=1))
    print("written turns:", result["written_turns"]["right"], "of", result["written_turns"]["turns"])
    (HERE / "results" / "dhyan_eval.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    target = HERE.parent / "src" / "data" / "dhyan"
    target.mkdir(parents=True, exist_ok=True)
    (target / "evaluation.json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    print(usage)


if __name__ == "__main__":
    main()

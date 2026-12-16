"""What we found out about Param 2 Embedding while building Tulya. Test documents only.

1. Two cheap corrections to the raw similarities, with no training and no extra model call:
   take away the average vector, then compare each pair with its neighbours. First on plain
   translation matching, in all 253 pairs of languages, then inside documents, as Tulya does.
2. How short a text can get, and what the usual average of a language does for it.
3. How much of each vector is needed.
4. The vector of two joined sentences is nearly the average of their own vectors.
"""

import json
import random

import numpy as np

from in22_documents import DEV, INDIAN, ROOT, SIZE, TEST, documents, joins, table

from tulya import param2
from tulya.align import Settings, _levels, align, blend, centre
from tulya.check import usual
from tulya.languages import LANGUAGES
from tulya.segment import letters

data = table()
every = documents(data)
docs = every[DEV : DEV + TEST]
text = {
    code: [[data[LANGUAGES[code].in22][r].strip() for r in rows] for rows in docs] for code in ["en", *INDIAN]
}
vectors = {code: [param2.embed(doc, "evaluation") for doc in listed] for code, listed in text.items()}
found = {}

# ---------------------------------------------------------------- 1. corrections: plain matching
# Pick the translation of each test sentence out of all 240 of them. The averages come from
# the development sentences, so nothing about the test sentences is used.
def matching(average_of: int) -> dict[tuple[str, str], list[float]]:
    rows = [r for doc in every[:DEV] for r in doc][:average_of]
    raw = {c: np.concatenate(v) for c, v in vectors.items()}
    moved = {c: param2.unit(v - param2.embed([data[LANGUAGES[c].in22][r].strip() for r in rows], "evaluation").mean(0)) for c, v in raw.items()}

    def right(sims: np.ndarray) -> float:
        here = np.arange(len(sims))
        return float(((sims.argmax(1) == here).mean() + (sims.argmax(0) == here).mean()) / 2)

    def neighbours(sims: np.ndarray, k: int = 10) -> np.ndarray:
        return 2 * sims - np.sort(sims, 1)[:, -k:].mean(1)[:, None] - np.sort(sims, 0)[-k:].mean(0)[None, :]

    return {
        (x, y): [right(raw[x] @ raw[y].T), right(moved[x] @ moved[y].T), right(neighbours(moved[x] @ moved[y].T))]
        for i, x in enumerate(raw) for y in list(raw)[i + 1 :]
    }


pairs = matching(DEV * SIZE)
of = lambda keep: [float(np.mean([v[i] for k, v in pairs.items() if keep(k)])) for i in range(3)]
groups = {f"English and {LANGUAGES[c].name}": of(lambda k, c=c: k == ("en", c)) for c in INDIAN}
groups = dict(sorted(groups.items(), key=lambda g: g[1][0]))
groups |= {"Manipuri and each other language": of(lambda k: "mni" in k), f"all {len(pairs)} pairs": of(lambda k: True)}
found["matching"] = groups
print("Right translation picked out of 240 sentences: raw | average taken away | and compared with neighbours")
for name in [*list(groups)[:4], *list(groups)[-2:]]:
    print(f"  {name:33}", " | ".join(f"{v:.1%}" for v in groups[name]))
found["matching_average_of"] = {n: matching(n)["en", "mni"][2] for n in (12, 24, 48, 96, 144)}
print("  English and Manipuri, by sentences behind the average:", {n: f"{v:.1%}" for n, v in found["matching_average_of"].items()})

# ---------------------------------------------------------------- 1. corrections: inside a document
ways = {
    "raw": lambda s, t: s @ t.T,
    "centred": lambda s, t: centre(s, None) @ centre(t, None).T,
}


def closer(sims: np.ndarray) -> np.ndarray:
    return sims - (_levels(sims, 3)[:, None] + _levels(sims.T, 3)[None, :]) / 2


table1 = {}
for code in INDIAN:
    row = {}
    for name in ("raw", "centred", "centred, against neighbours"):
        first, right, wrong = [], [], []
        for s, t in zip(vectors["en"], vectors[code]):
            sims = ways[name.split(",")[0]](s, t)
            sims = closer(sims) if "," in name else sims
            same = np.eye(SIZE, dtype=bool)
            first += (sims.argmax(1) == np.arange(SIZE)).tolist()
            right += sims[same].tolist()
            wrong += np.where(same, -9, sims).max(1).tolist()
        row[name] = {"first": float(np.mean(first)), "overlap": float(np.mean(np.array(right) < np.quantile(wrong, 0.95)))}
    table1[code] = row
found["corrections"] = table1
print("Right sentence ranked first / right pairs that score below the best 5% of wrong ones")
for code in sorted(INDIAN, key=lambda c: table1[c]["raw"]["first"]):
    print(f"  {LANGUAGES[code].name:10}", " | ".join(f"{n}: {v['first']:.1%} / {v['overlap']:.1%}" for n, v in table1[code].items()))
mean = {n: {k: float(np.mean([table1[c][n][k] for c in INDIAN])) for k in ("first", "overlap")} for n in table1["hi"]}
found["corrections_mean"] = mean
print("  all 22    ", " | ".join(f"{n}: {v['first']:.1%} / {v['overlap']:.1%}" for n, v in mean.items()))


# ---------------------------------------------------------------- 2. short texts, 3. short vectors
def gaps(size: int, numbers: int = param2.DIM, with_usual: bool = True) -> dict[str, float]:
    """One sentence in five is removed from stretches of `size` sentences."""
    cut = lambda v: param2.unit(v[..., :numbers])
    average = lambda code: usual(code)[..., :numbers] if with_usual else None
    hit = said = true = 0
    for k in range(TEST):
        for code in INDIAN:
            for trial in range(3):
                rng = random.Random(f"{k}/{code}/{trial}/{size}")
                start = rng.randrange(SIZE - size + 1)
                rows = list(range(start, start + size))
                gone = set(rng.sample(range(size), max(1, size // 5)))
                kept = [r for i, r in enumerate(rows) if i not in gone]
                result = align(
                    cut(vectors["en"][k][rows]), cut(vectors[code][k][kept]),
                    [letters(text["en"][k][r]) for r in rows], [letters(text[code][k][r]) for r in kept],
                    average("en"), average(code), Settings(),
                )
                answer = {i for i, state in enumerate(result.source_status) if state == "missing"}
                hit, said, true = hit + len(answer & gone), said + len(answer), true + len(gone)
    return {"found": hit / true, "right": hit / max(said, 1)}


print("Sentences in the text: gaps found / alarms right, without and with the language's usual average")
found["short"] = {}
for size in (3, 5, 8, 24):
    a, b = gaps(size, with_usual=False), gaps(size)
    found["short"][size] = {"without": a, "with": b}
    print(f"  {size:2}: {a['found']:.1%} / {a['right']:.1%}   {b['found']:.1%} / {b['right']:.1%}")

print("Only the first numbers of each vector: gaps found / alarms right")
found["numbers"] = {}
for numbers in (2048, 1024, 512, 256, 128):
    found["numbers"][numbers] = gaps(SIZE, numbers)
    print(f"  {numbers:4}: {found['numbers'][numbers]['found']:.1%} / {found['numbers'][numbers]['right']:.1%}")

# ---------------------------------------------------------------- 4. joined sentences
alike = []
for k in range(TEST):
    for code in INDIAN:
        for g in joins(DEV + k):
            both = param2.embed([f"{text[code][k][g]} {text[code][k][g + 1]}"], "evaluation")[0]
            alike.append(float(both @ blend(vectors[code][k], np.array([letters(x) for x in text[code][k]], np.float32), [g, g + 1])))
found["joined"] = {"pairs": len(alike), "mean": float(np.mean(alike)), "lowest 5%": float(np.quantile(alike, 0.05))}
print(f"Two joined sentences against the average of their vectors: {np.mean(alike):.3f} on {len(alike)} pairs, 95% above {np.quantile(alike, 0.05):.3f}")

(ROOT / "evaluation" / "results" / "model_findings.json").write_text(json.dumps(found, indent=1), encoding="utf-8")

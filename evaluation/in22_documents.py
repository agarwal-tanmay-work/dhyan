"""Build the 22-language test set: documents whose missing sentences we know exactly.

IN22-Gen (AI4Bharat, CC-BY-4.0) holds 1,024 sentences translated by professionals into all
22 scheduled languages. We turn it into "notices":

* each document is 24 sentences that are as *similar to each other* as possible, so that a
  wrong match is tempting (24 sentences about crops, 24 about temples, and so on);
* to make the "translation", sentences are removed, joined, moved, and foreign ones are
  added, all at known places.

The right answer for every sentence is known by construction. Nobody had to label anything.

The vectors of all these sentences are in vectors.npz, so every test runs without a key.

    python evaluation/in22_documents.py --pack    embed what is missing, then write vectors.npz
"""

from __future__ import annotations

import random
import sys
from dataclasses import dataclass
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tulya import param2  # noqa: E402
from tulya.languages import LANGUAGES  # noqa: E402

URL = "https://huggingface.co/datasets/mteb/IN22-Gen/resolve/main/test.parquet"
SIZE = 24                      # sentences per document
DEV, TEST = 6, 10              # documents used to choose the cut-offs / to report results
INDIAN = [code for code in LANGUAGES if code != "en"]
VECTORS = Path(__file__).with_name("vectors.npz")
PACKED = VECTORS.exists() and "--pack" not in sys.argv

if PACKED:
    param2.cache.preload(VECTORS)


def table() -> pd.DataFrame:
    path = ROOT / ".cache" / "in22-gen.parquet"
    if not path.exists():
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(httpx.get(URL, follow_redirects=True, timeout=120).raise_for_status().content)
    return pd.read_parquet(path)


def documents(data: pd.DataFrame) -> list[list[int]]:
    """Row numbers of each document. Stored, because a rounding error could regroup them."""
    if PACKED:
        with np.load(VECTORS) as stored:
            return stored["documents"].tolist()
    return group(data)


def group(data: pd.DataFrame) -> list[list[int]]:
    """Documents built from the most look-alike English sentences."""
    english = param2.embed(data["eng_Latn"].tolist(), "evaluation: group IN22 sentences")
    sims = english @ english.T
    free = np.ones(len(data), bool)
    docs = []
    for k in range(DEV + TEST):
        masked = np.where(free[:, None] & free[None, :], sims, -1.0)
        nearest = np.sort(masked, axis=1)[:, -SIZE:]
        seed = int(np.argmax(nearest.mean(1)))
        rows = np.argsort(-masked[seed])[:SIZE].tolist()
        free[rows] = False
        random.Random(k).shuffle(rows)
        docs.append(rows)
    return docs


@dataclass
class Case:
    """One source document and one damaged translation of it."""

    doc: int
    language: str
    source: list[str]
    target: list[str]
    missing: set[int]          # positions in `source` that the translation leaves out
    joined: set[int]           # positions that were joined with the next sentence
    added: set[int]            # positions in `target` that have no original


def joins(doc: int) -> list[int]:
    """Two fixed places per document where neighbouring sentences are joined."""
    rng = random.Random(1000 + doc)
    first = rng.randrange(1, SIZE // 2 - 2)
    return [first, rng.randrange(SIZE // 2, SIZE - 3)]


def damage(data: pd.DataFrame, docs: list[list[int]], doc: int, language: str, trial: int) -> Case:
    """A translation with known faults. The same arguments always give the same faults."""
    rows = docs[doc]
    rng = random.Random(f"{doc}/{language}/{trial}")
    column = data[LANGUAGES[language].in22]
    source = [data["eng_Latn"][r].strip() for r in rows]
    glue = set(joins(doc))
    protected = glue | {g + 1 for g in glue}
    # Two versions in three lose a few sentences. One in three is cut to about half, because
    # that is what real Tamil and Bengali releases look like.
    lost = rng.randint(10, 16) if trial % 3 == 2 else rng.randint(2, 6)
    missing = set(rng.sample([i for i in range(SIZE) if i not in protected], lost))

    pieces: list[str] = []
    i = 0
    while i < SIZE:
        if i in glue:
            pieces.append(f"{column[rows[i]].strip()} {column[rows[i + 1]].strip()}")
            i += 2
            continue
        if i not in missing:
            pieces.append(column[rows[i]].strip())
        i += 1
    if trial % 2 and len(pieces) > 6:   # in every other trial, a block of three sentences has moved
        start = rng.randrange(0, len(pieces) - 3)
        block = pieces[start : start + 3]
        rest = pieces[:start] + pieces[start + 3 :]
        place = rng.randrange(0, len(rest) + 1)
        pieces = rest[:place] + block + rest[place:]

    # One to four sentences from another document of the same half of the test set.
    half = range(DEV) if doc < DEV else range(DEV, DEV + TEST)
    other = rng.choice([k for k in half if k != doc])
    foreign = [column[r].strip() for r in rng.sample(docs[other], rng.randint(1, 4))]
    for sentence in foreign:
        pieces.insert(rng.randrange(len(pieces) + 1), sentence)
    added = {i for i, piece in enumerate(pieces) if piece in foreign}
    return Case(doc, language, source, pieces, missing, glue, added)


def every_text(data: pd.DataFrame, docs: list[list[int]], languages: list[str]) -> list[str]:
    texts = []
    for rows in docs:
        texts += [data["eng_Latn"][r].strip() for r in rows]
    for language in languages:
        column = data[LANGUAGES[language].in22]
        for k, rows in enumerate(docs):
            texts += [column[r].strip() for r in rows]
            texts += [f"{column[rows[g]].strip()} {column[rows[g + 1]].strip()}" for g in joins(k)]
    return texts


if __name__ == "__main__":
    data = table()
    docs = documents(data)
    for k, rows in enumerate(docs):
        print(("dev " if k < DEV else "test"), k, "|", data["eng_Latn"][rows[0]][:80], "|", data["eng_Latn"][rows[1]][:60])
    texts = every_text(data, docs, INDIAN)
    print(len(texts), "texts,", param2.count_unknown(texts), "still to embed")
    if "--pack" in sys.argv:
        for i in range(0, len(texts), 960):
            param2.embed(texts[i : i + 960], "evaluation: IN22 documents")
        texts = list(dict.fromkeys(data["eng_Latn"].tolist() + texts))
        np.savez_compressed(
            VECTORS,
            documents=np.array(docs),
            keys=np.array([np.frombuffer(param2.text_key(t), np.uint8) for t in texts]),
            vectors=param2.squeeze(param2.embed(texts, "evaluation")),
        )
        print(len(texts), "sentences stored in", VECTORS.name)

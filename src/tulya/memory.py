"""How has this been said before? Past official translations for a missing point.

Tulya never writes a translation. For a point that is missing in Tamil it looks for points
with the same meaning in other official notices, and shows how their Tamil versions put it.
Translators call this a translation memory. Ordinary ones match spelling, so they need the
same words. This one matches meaning.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

DATA = Path(__file__).resolve().parents[1] / "data"
CLOSE = 0.55          # how similar a past point must be to be worth showing


class Memory:
    """Points of past notices (one vector each) and their official translations."""

    def __init__(self, vectors: np.ndarray, entries: list[dict]):
        self.vectors = vectors          # centred, length 1
        self.entries = entries          # {"notice", "text", "said": {language: text}}

    def find(self, query: np.ndarray, language: str, skip_notice: str = "", most: int = 2) -> list[dict]:
        """Past points closest to `query` (a centred vector) that exist in `language`."""
        if not len(self.entries):
            return []
        sims = self.vectors @ query
        found, seen = [], set()
        for k in np.argsort(-sims):
            if sims[k] < CLOSE or len(found) == most:
                break
            entry = self.entries[k]
            said = entry["said"].get(language)
            if said and entry["notice"] != skip_notice and said not in seen:
                seen.add(said)
                found.append({"notice": entry["notice"], "text": entry["text"], "said": said, "close": round(float(sims[k]), 2)})
        return found


@lru_cache(maxsize=1)
def shipped() -> Memory:
    """The memory that ships with Tulya, built from the notices in src/data."""
    vectors, entries = DATA / "memory.npz", DATA / "memory.json"
    if not vectors.exists():
        return Memory(np.zeros((0, 1), np.float32), [])
    with np.load(vectors) as stored:
        packed = stored["vectors"].astype(np.float32)
    return Memory(packed, json.loads(entries.read_text(encoding="utf-8")))

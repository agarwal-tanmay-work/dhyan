"""The translated benchmarks we audit, read from Hugging Face and paired row by row with the English.

* sarvam  sarvamai/mmlu-indic: MMLU machine-translated into 10 Indian languages. Its `en` config
          holds the English in the same row order.
* openai  openai/MMMLU: MMLU translated by professional human translators, here Hindi (HI_IN) and
          Bengali (BN_BD). Its rows follow cais/mmlu (`all`, test) one for one.

Files are downloaded once into .cache/bench. Run as a script to print what was read.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import httpx
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tulya.bench import Item, Pair  # noqa: E402

CACHE = ROOT / ".cache" / "bench"
SARVAM = ["hi", "bn", "gu", "kn", "ml", "mr", "or", "pa", "ta", "te"]
OPENAI = {"hi": "HI_IN", "bn": "BN_BD"}
SOURCES = {"sarvam": "sarvamai/mmlu-indic", "openai": "openai/MMMLU", "english": "cais/mmlu"}


def _file(dataset: str, config: str) -> Path:
    """The test split of one config as a local parquet file."""
    path = CACHE / f"{dataset.replace('/', '__')}__{config}.parquet"
    if not path.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        listing = httpx.get("https://datasets-server.huggingface.co/parquet", params={"dataset": dataset}, timeout=60).json()
        urls = [f["url"] for f in listing["parquet_files"] if f["config"] == config and f["split"] == "test"]
        if len(urls) != 1:
            raise LookupError(f"{dataset} {config}: expected one test file, found {len(urls)}")
        path.write_bytes(httpx.get(urls[0], timeout=300, follow_redirects=True).content)
    return path


def _subjects() -> dict[str, str]:
    """English question and options -> MMLU subject, to name the subject of Sarvam's rows."""
    english = pd.read_parquet(_file(SOURCES["english"], "all"))
    return {_key(r.question, r.choices): r.subject for r in english.itertuples()}


def _clean(text) -> str:
    return re.sub(r"\s+", " ", str(text)).strip()


def _key(question: str, options) -> str:
    return _clean(question) + " || " + " | ".join(_clean(o) for o in options)


def aligned_rows(longest: int = 1000) -> list[tuple[int, int]]:
    """(row in Sarvam's files, row in cais/mmlu and OpenAI's files) of every English item found in
    both, with a question of at most `longest` characters."""
    sarvam = pd.read_parquet(_file(SOURCES["sarvam"], "en"))
    cais = pd.read_parquet(_file(SOURCES["english"], "all"))
    where = {_key(r.question, r.choices): k for k, r in enumerate(cais.itertuples())}
    rows = []
    for k, r in enumerate(sarvam.itertuples()):
        other = where.get(_key(r.question, r.choices))
        if other is not None and len(r.question) <= longest:
            rows.append((k, other))
    return rows


def pairs(source: str, language: str) -> list[Pair]:
    """Every item of one translated benchmark with its English original, in row order."""
    if source == "sarvam":
        english = pd.read_parquet(_file(SOURCES["sarvam"], "en"))
        translated = pd.read_parquet(_file(SOURCES["sarvam"], language))
        subject = _subjects()
        rows = zip(english.itertuples(), translated.itertuples(), strict=True)
        return [Pair(f"sarvam-{language}:{k}",
                     Item.of(e.question, list(e.choices), int(e.answer), subject.get(_key(e.question, e.choices), "")),
                     Item.of(t.question, list(t.choices), int(t.answer)), language)
                for k, (e, t) in enumerate(rows)]
    if source == "openai":
        english = pd.read_parquet(_file(SOURCES["english"], "all"))
        translated = pd.read_parquet(_file(SOURCES["openai"], OPENAI[language]))
        rows = zip(english.itertuples(), translated.itertuples(), strict=True)
        return [Pair(f"openai-{language}:{k}",
                     Item.of(e.question, list(e.choices), int(e.answer), e.subject),
                     Item.of(t.Question, [t.A, t.B, t.C, t.D], t.Answer), language)
                for k, (e, t) in enumerate(rows)]
    raise ValueError(f"unknown source {source}")


SETS = [("sarvam", code) for code in SARVAM] + [("openai", code) for code in OPENAI]

if __name__ == "__main__":
    for source, language in SETS:
        found = pairs(source, language)
        same_key = sum(p.english.answer == p.translated.answer for p in found)
        print(f"{source:7} {language}: {len(found)} items, answer key the same in {same_key}")

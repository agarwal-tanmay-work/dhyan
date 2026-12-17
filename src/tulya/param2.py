"""The only file in Dhyan that talks to an AI model.

Every vector in the product comes from `embed()` below, and `embed()` only ever calls
Param 2 Embedding. Nothing else in this repository contacts a model of any kind.

Three things keep the calls few and honest:

* Vectors are kept per sentence, so the same sentence is never sent twice. The sentences of
  the notices in src/data ship with their vectors: they need no key and no network.
* Every call is logged with its reason, number of texts and tokens (`.cache/model_calls.jsonl`).
  The log never holds the key or the text.
* `Usage` tells the caller, and so the person at the screen, what each check cost.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import threading
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from collections.abc import Sequence

import httpx
import numpy as np

from .figures import ascii_digits

ROOT = Path(__file__).resolve().parents[2]
SHIPPED = ROOT / "src" / "data" / "vectors.npz"
DIM = 2048
BATCH = 96
AT_ONCE = 3          # requests in flight together

EVENT_BASE_URL = "https://api-3cf4b59f.bharatgen.com/v1"
EVENT_MODEL = "param2-embedding"


class ModelUnavailable(RuntimeError):
    """Param 2 could not be reached. `reason` is safe to show to a user."""

    def __init__(self, reason: str, code: str, sentences: int = 0):
        super().__init__(reason)
        self.reason = reason
        self.code = code            # no_key | key_refused | budget | busy | offline
        self.sentences = sentences  # how many sentences were waiting for the model


@dataclass
class Usage:
    """What one check asked of the model."""

    calls: int = 0          # requests sent to Param 2
    sent: int = 0           # sentences sent
    tokens: int = 0         # tokens billed, as reported by the API
    known: int = 0          # sentences whose vectors were already stored
    borrowed: int = 0       # edited figures only: the stored vector of the same sentence was used


def load_env(path: Path = ROOT / ".env") -> None:
    """Read KEY=value lines from .env without overriding the real environment."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        key, sep, value = line.partition("=")
        if sep and not key.strip().startswith("#"):
            os.environ.setdefault(key.strip(), value.strip())


load_env()


def settings() -> tuple[str, str, str]:
    return (
        (os.environ.get("PARAM2_BASE_URL") or EVENT_BASE_URL).rstrip("/"),
        os.environ.get("PARAM2_MODEL") or EVENT_MODEL,
        os.environ.get("BHARATGEN_API_KEY") or "",
    )


# ------------------------------------------------------------------ vectors we already have

def text_key(text: str) -> bytes:
    """The same for the same sentence, however its spaces and vowel signs happen to be encoded."""
    plain = re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip()
    return hashlib.sha256(plain.encode("utf-8")).digest()[:12]


def digit_blind_key(text: str) -> bytes:
    """The same for two sentences that differ only in their figures."""
    return text_key(re.sub(r"\d+", "0", ascii_digits(text)))


def unit(vectors: np.ndarray) -> np.ndarray:
    return vectors / np.maximum(np.linalg.norm(vectors, axis=-1, keepdims=True), 1e-9)


def squeeze(vectors: np.ndarray) -> np.ndarray:
    """One byte per number. Measured loss: none (evaluation/README.md)."""
    return np.round(vectors / np.abs(vectors).max(1, keepdims=True) * 127).astype(np.int8)


@lru_cache(maxsize=1)
def _shipped() -> tuple[dict[bytes, int], dict[bytes, int], np.ndarray]:
    if not SHIPPED.exists():
        return {}, {}, np.zeros((0, DIM), np.int8)
    with np.load(SHIPPED) as stored:
        exact, blind, vectors = stored["keys"], stored["blind"], stored["vectors"]
    return ({bytes(k): i for i, k in enumerate(exact)}, {bytes(k): i for i, k in enumerate(blind)}, vectors)


class Cache:
    """Vectors fetched on this machine: a SQLite file, or memory where the disk is read-only."""

    def __init__(self, path: Path | None):
        self._memory: dict[bytes, np.ndarray] = {}
        self._lock = threading.Lock()
        self._db: sqlite3.Connection | None = None
        if path is not None:
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                self._db = sqlite3.connect(path, check_same_thread=False)
                self._db.execute("create table if not exists vectors (key blob primary key, v blob)")
            except (OSError, sqlite3.Error):
                self._db = None

    def get_many(self, keys: Sequence[bytes]) -> dict[bytes, np.ndarray]:
        rows, _, vectors = _shipped()
        found = {k: self._memory[k] for k in keys if k in self._memory}
        missing = [k for k in dict.fromkeys(keys) if k not in found]
        if self._db is not None:
            with self._lock:
                for i in range(0, len(missing), 500):
                    part = missing[i : i + 500]
                    marks = ",".join("?" * len(part))
                    for key, blob in self._db.execute(f"select key, v from vectors where key in ({marks})", part):
                        found[key] = np.frombuffer(blob, np.float32)
        for k in missing:
            if k not in found and k in rows:
                found[k] = vectors[rows[k]].astype(np.float32)
        return found

    def preload(self, path: Path) -> None:
        """Vectors from a file come first. The evaluation ships those of its test sentences."""
        with np.load(path) as stored:
            self._memory.update({bytes(k): v for k, v in zip(stored["keys"], stored["vectors"], strict=True)})

    def put_many(self, items: dict[bytes, np.ndarray]) -> None:
        if self._db is None:
            self._memory.update(items)
            return
        with self._lock:
            self._db.executemany(
                "insert or replace into vectors values (?, ?)",
                [(k, v.astype(np.float32).tobytes()) for k, v in items.items()],
            )
            self._db.commit()


_read_only_host = bool(os.environ.get("VERCEL"))
_cache_dir = ROOT / ".cache"
cache = Cache(None if _read_only_host else _cache_dir / "vectors.sqlite")


# ------------------------------------------------------------------ the model call

def _log(entry: dict) -> None:
    if _read_only_host:
        print(json.dumps({"param2_call": entry}))
        return
    _cache_dir.mkdir(exist_ok=True)
    with open(_cache_dir / "model_calls.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


_counting = threading.Lock()


def _call(texts: list[str], why: str, api_key: str | None, usage: Usage) -> np.ndarray:
    """One HTTP request to Param 2 Embedding. The one and only model call in Dhyan."""
    base, model, env_key = settings()
    key = api_key or env_key
    if not key and base == EVENT_BASE_URL:
        raise ModelUnavailable("No Param 2 key is set.", "no_key")

    last = "no answer"
    for attempt in range(3):
        started = time.time()
        try:
            reply = httpx.post(
                f"{base}/embeddings",
                headers={"User-Agent": "tulya/1.0", **({"Authorization": f"Bearer {key}"} if key else {})},
                json={"model": model, "input": texts},
                timeout=httpx.Timeout(90, connect=8),
            )
        except httpx.HTTPError as error:
            last = type(error).__name__
            time.sleep(1 + attempt)
            continue

        if reply.status_code == 200:
            body = reply.json()
            rows = sorted(body["data"], key=lambda row: row["index"])
            tokens = body.get("usage", {}).get("total_tokens") or 0
            with _counting:
                usage.calls, usage.sent, usage.tokens = usage.calls + 1, usage.sent + len(texts), usage.tokens + tokens
            _log({
                "time": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "why": why, "texts": len(texts),
                "tokens": tokens, "ms": round((time.time() - started) * 1000),
            })
            return np.asarray([row["embedding"] for row in rows], dtype=np.float32)

        if "budget" in reply.text.lower():
            raise ModelUnavailable("The credits of this Param 2 key are used up.", "budget")
        if reply.status_code in (401, 403):
            raise ModelUnavailable("Param 2 refused this key. The event API may have closed.", "key_refused")
        last = f"HTTP {reply.status_code}"
        if reply.status_code not in (408, 409, 429) and reply.status_code < 500:
            break
        time.sleep(2 * 2**attempt)

    raise ModelUnavailable(f"Param 2 did not answer ({last}).", "busy" if "429" in last else "offline")


def embed(texts: Sequence[str], why: str, api_key: str | None = None, usage: Usage | None = None) -> np.ndarray:
    """Vectors for `texts`, one row each, length 1. Sentences seen before cost nothing.

    Both sides of a translation are embedded the same way, with no instruction: Dhyan asks
    "do these two sentences say the same thing?", and neither of them is a query.

    If the model cannot be reached, a sentence that differs from a stored one only in its
    figures borrows the stored vector. Figures are compared by rules, not by the vector.
    """
    usage = usage if usage is not None else Usage()
    if not len(texts):
        return np.zeros((0, DIM), np.float32)
    keys = [text_key(t) for t in texts]
    have = cache.get_many(keys)
    usage.known += len(set(keys) & set(have))
    todo = list({k: t for k, t in zip(keys, texts, strict=True) if k not in have}.items())
    parts = [todo[i : i + BATCH] for i in range(0, len(todo), BATCH)]

    def fetch(part: list[tuple[bytes, str]]) -> dict[bytes, np.ndarray]:
        fresh = dict(zip((k for k, _ in part), _call([t for _, t in part], why, api_key, usage), strict=True))
        cache.put_many(fresh)
        return fresh

    try:
        if len(parts) == 1:
            have.update(fetch(parts[0]))
        elif parts:
            with ThreadPoolExecutor(max_workers=AT_ONCE) as pool:
                for fresh in pool.map(fetch, parts):
                    have.update(fresh)
    except ModelUnavailable as problem:
        have.update(cache.get_many([k for k, _ in todo if k not in have]))   # requests that did finish
        _, blind, vectors = _shipped()
        waiting = [(k, t) for k, t in todo if k not in have]
        borrowed = {k: vectors[blind[b]].astype(np.float32) for k, t in waiting if (b := digit_blind_key(t)) in blind}
        if len(borrowed) < len(waiting):
            problem.sentences = len(waiting) - len(borrowed)
            raise
        have.update(borrowed)
        usage.borrowed += len(borrowed)
    return unit(np.stack([have[k] for k in keys]).astype(np.float32))


def count_unknown(texts: Sequence[str]) -> int:
    """How many of these sentences would need a live call."""
    keys = {text_key(t) for t in texts}
    return len(keys - set(cache.get_many(list(keys))))


def is_known(text: str) -> bool:
    """Is this exact sentence, or the same sentence with other figures, already stored?"""
    _, blind, _ = _shipped()
    return digit_blind_key(text) in blind or not count_unknown([text])

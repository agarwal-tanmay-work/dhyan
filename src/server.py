"""Tulya's web server.

    python src/server.py            then open http://localhost:8000

The shipped notices are served from files, with no model call. Only POST /api/check can call
Param 2, and only for sentences it has not seen before.
"""

from __future__ import annotations

import os
import re
import sys
import time
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints
from typing import Annotated

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from tulya import memory, param2, pib, report, segment  # noqa: E402
from tulya.bench import Item, Pair, audit_pairs  # noqa: E402
from tulya.bench.audit import card  # noqa: E402
from dhyan.listen import Turn as CallTurn, as_dict, listen  # noqa: E402
from dhyan.reply import check_reply  # noqa: E402
from dhyan.routes import ROUTES  # noqa: E402
from dhyan.signals import NAMES as SIGNAL_NAMES, SIGNALS  # noqa: E402

ANCHORS = HERE / "data" / "dhyan" / "anchors.npz"
if ANCHORS.exists():
    param2.cache.preload(ANCHORS)
from tulya.check import Version  # noqa: E402
from tulya.languages import LANGUAGES, detect  # noqa: E402
from tulya.readers import Unreadable, read_file  # noqa: E402

MAX_VERSIONS = 22
MAX_POINTS = 1200                # sentences in one check, all versions together
MAX_LETTERS = 250_000
MAX_FILE = 4_000_000             # bytes
MAX_AUDIT = 50                   # benchmark items in one audit request
BENCH = HERE / "data" / "bench"
CHECKS_PER_TEN_MINUTES = 30      # per visitor

# The site's own key is shared by every visitor, so its use is rationed. A visitor's own key
# is not: it is used for one check and forgotten. A long release in 15 languages costs about
# 50,000 tokens (5 credits) the first time and nothing after.
SHARED_TOKENS_PER_VISITOR = int(os.environ.get("TULYA_TOKENS_PER_VISITOR", "150000"))  # a day
SHARED_TOKENS_PER_DAY = int(os.environ.get("TULYA_TOKENS_PER_DAY", "400000"))          # a day, all visitors

app = FastAPI(title="Tulya", description="Shows what a translated notice leaves out.")


class Text(BaseModel):
    text: str = Field(max_length=MAX_LETTERS)
    language: str = ""           # empty: Tulya recognises it


class CheckRequest(BaseModel):
    original: Text
    versions: list[Text] = Field(min_length=1, max_length=MAX_VERSIONS)
    key: str = Field(default="", max_length=200)   # the visitor's own Param 2 key; used once, never stored


class LinkRequest(BaseModel):
    link: str = Field(max_length=400)


Option = Annotated[str, StringConstraints(max_length=1200)]


class Question(BaseModel):
    question: str = Field(max_length=6000)
    options: list[Option] = Field(min_length=2, max_length=10)


class Original(Question):
    answer: int = Field(ge=0, le=9)


class AuditItem(BaseModel):
    english: Original
    translated: Question
    language: str = Field(default="", max_length=8)


Line = Annotated[str, StringConstraints(max_length=2000)]


class CallLine(BaseModel):
    speaker: str = Field(pattern="^(caller|agent)$")
    text: Line
    language: str = Field(default="", max_length=8)


class ListenRequest(BaseModel):
    turns: list[CallLine] = Field(min_length=1, max_length=60)
    topics: dict[str, list[Line]] = Field(default_factory=dict, max_length=40)
    key: str = Field(default="", max_length=200)


class ReplyRequest(BaseModel):
    english: str = Field(min_length=1, max_length=4000)
    translated: str = Field(min_length=1, max_length=6000)
    language: str = Field(default="", max_length=8)
    key: str = Field(default="", max_length=200)


class AuditRequest(BaseModel):
    items: list[AuditItem] = Field(min_length=1, max_length=MAX_AUDIT)
    key: str = Field(default="", max_length=200)


@app.exception_handler(RequestValidationError)
async def plain_words(_: Request, error: RequestValidationError) -> JSONResponse:
    """Say what was wrong with a request in a sentence, not as a list of field errors."""
    first = (error.errors() or [{}])[0]
    kind, place = first.get("type", ""), first.get("loc", ())
    if kind == "string_too_long" and "key" in place:
        message = "That is too long to be a Param 2 key."
    elif kind == "string_too_long" and "link" in place:
        message = "That link is too long to be a PIB press release link."
    elif kind == "string_too_long":
        message = f"One of the texts is longer than {MAX_LETTERS:,} letters. Please check a shorter part."
    elif kind == "too_long" and "items" in place:
        message = f"Tulya audits up to {MAX_AUDIT} items at once."
    elif kind == "too_long" and "options" in place:
        message = "An item can have at most 10 options."
    elif kind == "too_short" and "options" in place:
        message = "An item needs at least two options."
    elif kind == "too_long":
        message = f"Tulya compares up to {MAX_VERSIONS} translations at once."
    elif kind == "too_short" and "items" in place:
        message = "Send at least one item to audit."
    elif kind == "too_short":
        message = "Tulya needs an original and at least one translation."
    elif kind in ("greater_than_equal", "less_than_equal") and "answer" in place:
        message = "The right answer must be one of the options."
    else:
        message = "Tulya could not read this request."
    return JSONResponse({"detail": message}, 422)


# ------------------------------------------------------------------ who is asking, and how much

_visits: dict[str, deque] = defaultdict(deque)
_spent: dict[str, int] = defaultdict(int)       # tokens of the site's key, today, by visitor ("" = everyone)
_today = time.strftime("%Y-%m-%d")


def _visitor(request: Request) -> str:
    forwarded = request.headers.get("x-real-ip") or request.headers.get("x-forwarded-for") or ""
    return forwarded.split(",")[0].strip() or (request.client.host if request.client else "")


def _slow_down(who: str) -> None:
    """A light guard on every check, stored or not."""
    visits, now = _visits[who], time.time()
    while visits and now - visits[0] > 600:
        visits.popleft()
    if len(visits) >= CHECKS_PER_TEN_MINUTES:
        raise HTTPException(429, "That is a lot of checks in ten minutes. Please wait a little.")
    visits.append(now)


def _share_left(who: str) -> bool:
    """May this visitor's check spend more of the site's key today?"""
    global _today
    if time.strftime("%Y-%m-%d") != _today:
        _today = time.strftime("%Y-%m-%d")
        _spent.clear()
    return _spent[who] < SHARED_TOKENS_PER_VISITOR and _spent[""] < SHARED_TOKENS_PER_DAY


def _language(text: Text) -> str:
    """The language a text is in: as given ("bn", or "bn-TR" for a second Bengali), or recognised."""
    given = text.language.split("-")[0]
    if given in LANGUAGES:
        return given
    return detect(text.text) or "en"


# ------------------------------------------------------------------ the shipped notices

@app.get("/api/notices")
def notices() -> FileResponse:
    return FileResponse(report.memory.DATA / "index.json", media_type="application/json")


@app.get("/api/notices/{prid}")
def notice(prid: str) -> FileResponse:
    path = report.memory.DATA / "notices" / f"{prid}.json"
    if not prid.isdigit() or not path.exists():
        raise HTTPException(404, "Tulya has no notice with this number.")
    return FileResponse(path, media_type="application/json")


# ------------------------------------------------------------------ a visitor's own text

@app.post("/api/check")
def check(body: CheckRequest, request: Request):
    who = _visitor(request)
    _slow_down(who)
    started = time.time()
    original = segment.points_from_text(body.original.text, param2.is_known)
    if len(original) < 2:
        raise HTTPException(422, "The original needs at least two sentences.")

    parts: list[tuple[str, str, list[segment.Point]]] = []
    for text in body.versions:
        points = segment.points_from_text(text.text, param2.is_known)
        if not points:
            raise HTTPException(422, "One of the translations is empty.")
        language = _language(text)
        code, n = (text.language if text.language.startswith(f"{language}-") else language), 2
        while code in {c for c, _, _ in parts}:
            code, n = f"{language}-{n}", n + 1
        parts.append((code, language, points))
    total = len(original) + sum(len(p) for _, _, p in parts)
    if total > MAX_POINTS:
        raise HTTPException(413, f"That is more than {MAX_POINTS} sentences. Please check a shorter text.")

    key = body.key.strip() or None
    # All sentences in one go: fewer, fuller requests to the model.
    texts = [p.text for p in original] + [p.text for _, _, points in parts for p in points]
    shared = key is None and param2.count_unknown(texts) > 0
    if shared and not _share_left(who):
        return JSONResponse({"code": "share", "sentences": param2.count_unknown(texts),
                             "reason": "This site's share of Param 2 credits for today is used up."}, 503)

    usage = param2.Usage()
    try:
        param2.embed(texts, "check: a visitor's notice", key, usage)
        source = Version.of(_language(body.original), original, "check", key)
        versions = {code: Version.of(language, points, "check", key) for code, language, points in parts}
    except param2.ModelUnavailable as problem:
        return JSONResponse({"code": problem.code, "reason": problem.reason, "sentences": problem.sentences}, 503)
    finally:
        if key is None:
            _spent[who] += usage.tokens
            _spent[""] += usage.tokens

    result = report.build(source, versions, memory.shipped())
    result["usage"] = {**usage.__dict__, "seconds": round(time.time() - started, 2)}
    return result


# ------------------------------------------------------------------ Dhyan: listening to a call

def _rationed(who: str, key: str | None, texts: list[str]) -> JSONResponse | None:
    if key is None and param2.count_unknown(texts) > 0 and not _share_left(who):
        return JSONResponse({"code": "share", "sentences": param2.count_unknown(texts),
                             "reason": "This site's share of Param 2 credits for today is used up."}, 503)
    return None


def _spend(who: str, key: str | None, usage: param2.Usage) -> None:
    if key is None:
        _spent[who] += usage.tokens
        _spent[""] += usage.tokens


@app.get("/api/listen/routes")
def listen_routes() -> dict:
    """The signals Dhyan listens for and every route it can choose, for agents that plug in."""
    return {"signals": {k: {"name": SIGNAL_NAMES[k], "examples": v} for k, v in SIGNALS.items()},
            "routes": {k: {"name": r.name, "action": r.action, "to": r.to, "steps": list(r.steps)} for k, r in ROUTES.items()}}


@app.get("/api/listen/evaluation")
def listen_evaluation() -> FileResponse:
    return FileResponse(HERE / "data" / "dhyan" / "evaluation.json", media_type="application/json")


@app.post("/api/listen")
def listen_call(body: ListenRequest, request: Request):
    """What each turn of a call says about the caller, and what the agent should do next."""
    who = _visitor(request)
    key = body.key.strip() or None
    topics = {name: [e for e in examples if e.strip()][:10] for name, examples in body.topics.items() if any(e.strip() for e in examples)}
    texts = [t.text for t in body.turns] + [e for ex in topics.values() for e in ex]
    if param2.count_unknown(texts):          # only work for the model counts against a visitor
        _slow_down(who)
    if (refused := _rationed(who, key, texts)):
        return refused
    usage, started = param2.Usage(), time.time()
    try:
        heard = listen([CallTurn(t.speaker, t.text, t.language) for t in body.turns], topics or None, api_key=key, usage=usage)
    except param2.ModelUnavailable as problem:
        return JSONResponse({"code": problem.code, "reason": problem.reason, "sentences": problem.sentences}, 503)
    finally:
        _spend(who, key, usage)
    last = next((h for h in reversed(heard) if h.speaker == "caller"), None)
    return {"turns": [as_dict(h) for h in heard], "now": as_dict(last) if last else None,
            "usage": {**usage.__dict__, "seconds": round(time.time() - started, 2)}}


@app.post("/api/reply")
def reply_check(body: ReplyRequest, request: Request):
    """Before the agent speaks: does the translated reply keep every point and figure of the English one?"""
    who = _visitor(request)
    key = body.key.strip() or None
    if param2.count_unknown([body.english, body.translated]):
        _slow_down(who)
    if (refused := _rationed(who, key, [body.english, body.translated])):
        return refused
    usage = param2.Usage()
    try:
        found = check_reply(body.english, body.translated, body.language if body.language in LANGUAGES else "", api_key=key, usage=usage)
    except param2.ModelUnavailable as problem:
        return JSONResponse({"code": problem.code, "reason": problem.reason, "sentences": problem.sentences}, 503)
    finally:
        _spend(who, key, usage)
    return {**found, "usage": usage.__dict__}


# ------------------------------------------------------------------ translated benchmarks

@app.get("/api/bench")
def bench_index() -> FileResponse:
    return FileResponse(BENCH / "index.json", media_type="application/json")


@app.get("/api/bench/{name}")
def bench_set(name: str) -> FileResponse:
    path = BENCH / "evaluation.json" if name == "evaluation" else BENCH / "sets" / f"{name}.json"
    if not re.fullmatch(r"[a-z]+-[a-z]{2,3}|evaluation", name) or not path.exists():
        raise HTTPException(404, "Tulya has not audited a benchmark of this name.")
    return FileResponse(path, media_type="application/json")


@app.post("/api/audit")
def audit(body: AuditRequest, request: Request):
    """Audit translated multiple-choice items against their English originals."""
    who = _visitor(request)
    _slow_down(who)
    pairs = []
    for k, item in enumerate(body.items, start=1):
        english, translated = item.english, item.translated
        if english.answer >= len(english.options):
            raise HTTPException(422, f"Item {k}: the right answer must be one of its options.")
        if not english.question.strip() or not translated.question.strip():
            raise HTTPException(422, f"Item {k}: the question is empty.")
        language = item.language if item.language in LANGUAGES else (detect(translated.question) or "hi")
        pairs.append(Pair(f"item-{language}:{k}", Item.of(english.question, english.options, english.answer),
                          Item.of(translated.question, translated.options, english.answer), language))

    key = body.key.strip() or None
    texts = [t for p in pairs for t in (p.english.question, *p.english.options, p.translated.question, *p.translated.options)]
    if key is None and param2.count_unknown(texts) > 0 and not _share_left(who):
        return JSONResponse({"code": "share", "sentences": param2.count_unknown(texts),
                             "reason": "This site's share of Param 2 credits for today is used up."}, 503)
    usage, started = param2.Usage(), time.time()
    try:
        verdicts = audit_pairs(pairs, use_model=True, why="audit: a visitor's item", api_key=key, usage=usage)
    except param2.ModelUnavailable as problem:
        return JSONResponse({"code": problem.code, "reason": problem.reason, "sentences": problem.sentences}, 503)
    finally:
        if key is None:
            _spent[who] += usage.tokens
            _spent[""] += usage.tokens
    return {"items": [card(p, v) for p, v in zip(pairs, verdicts, strict=True)],
            "usage": {**usage.__dict__, "seconds": round(time.time() - started, 2)}}


@app.post("/api/pib")
def from_pib(body: LinkRequest):
    """All language versions of a press release, as plain text, one point per line."""
    prid = pib.release_id(body.link)
    if not prid:
        raise HTTPException(422, "This is not a PIB press release link. It should contain PRID= and a number.")

    def text_of(release: pib.Release) -> str:
        return segment.text_of(segment.points(release.blocks, release.title, release.subheads))

    try:
        release = pib.read(prid)
        english = release.versions.get("en")
        original = pib.read(english) if english and english != prid else release
        others = {code: other for code, other in original.versions.items() if code != "en"}
        with ThreadPoolExecutor(max_workers=8) as pool:
            read = dict(zip(others, pool.map(lambda other: release if other == prid else pib.read(other), others.values()), strict=True))
        versions = [{"language": code, "text": text_of(read[code])} for code in others]
    except pib.Missing:
        raise HTTPException(404, "PIB has no press release with this number.") from None
    except (LookupError, AttributeError):
        raise HTTPException(502, "PIB did not answer. Please try again, or paste the text.") from None
    if not versions:
        raise HTTPException(404, "This release exists in one language only, so there is nothing to compare.")
    return {"title": original.title, "original": {"language": "en", "text": text_of(original)}, "versions": versions}


@app.post("/api/read")
async def read(file: UploadFile = File()):
    data = await file.read(MAX_FILE + 1)
    if len(data) > MAX_FILE:
        raise HTTPException(413, "This file is larger than 4 MB.")
    try:
        text = read_file(file.filename or "", data)
    except Unreadable as problem:
        raise HTTPException(422, str(problem)) from None
    return {"text": text, "language": detect(text) or ""}


@app.get("/api/languages")
def languages() -> list[dict]:
    return [{"code": x.code, "name": x.name, "native": x.native, "rtl": x.rtl} for x in LANGUAGES.values()]


app.mount("/", StaticFiles(directory=HERE / "web", html=True), name="web")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]) if len(sys.argv) > 1 else 8000)

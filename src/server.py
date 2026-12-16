"""Tulya's web server.

    python src/server.py            then open http://localhost:8000

The shipped notices are served from files, with no model call. Only POST /api/check can call
Param 2, and only for sentences it has not seen before.
"""

from __future__ import annotations

import sys
import time
from collections import defaultdict, deque
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from tulya import memory, param2, pib, report, segment  # noqa: E402
from tulya.check import Version  # noqa: E402
from tulya.languages import LANGUAGES, detect  # noqa: E402
from tulya.readers import Unreadable, read_file  # noqa: E402

MAX_VERSIONS = 22
MAX_POINTS = 1200                # sentences in one check, all versions together
MAX_LETTERS = 250_000
MAX_FILE = 4_000_000             # bytes
CHECKS_PER_TEN_MINUTES = 30      # per visitor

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


_visits: dict[str, deque] = defaultdict(deque)


def _slow_down(request: Request) -> None:
    """A light guard, so one visitor cannot use up the event key."""
    who = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0]
    visits, now = _visits[who], time.time()
    while visits and now - visits[0] > 600:
        visits.popleft()
    if len(visits) >= CHECKS_PER_TEN_MINUTES:
        raise HTTPException(429, "That is a lot of checks in ten minutes. Please wait a little.")
    visits.append(now)


def _language(text: Text) -> str:
    if text.language in LANGUAGES:
        return text.language
    return detect(text.text) or "en"


@app.get("/api/notices")
def notices() -> FileResponse:
    return FileResponse(report.memory.DATA / "index.json", media_type="application/json")


@app.get("/api/notices/{prid}")
def notice(prid: str) -> FileResponse:
    path = report.memory.DATA / "notices" / f"{prid}.json"
    if not prid.isdigit() or not path.exists():
        raise HTTPException(404, "Tulya has no notice with this number.")
    return FileResponse(path, media_type="application/json")


@app.post("/api/check")
def check(body: CheckRequest, request: Request):
    _slow_down(request)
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
        code, n = language, 2
        while code in {c for c, _, _ in parts}:
            code, n = f"{language}-{n}", n + 1
        parts.append((code, language, points))
    if len(original) + sum(len(p) for _, _, p in parts) > MAX_POINTS:
        raise HTTPException(413, f"That is more than {MAX_POINTS} sentences. Please check a shorter text.")

    usage, key = param2.Usage(), body.key.strip() or None
    # All sentences in one go: fewer, fuller requests to the model.
    param2_texts = [p.text for p in original] + [p.text for _, _, points in parts for p in points]
    try:
        param2.embed(param2_texts, "check: a visitor's notice", key, usage)
        source = Version.of(_language(body.original), original, "check", key)
        versions = {code: Version.of(language, points, "check", key) for code, language, points in parts}
    except param2.ModelUnavailable as problem:
        return JSONResponse({"code": problem.code, "reason": problem.reason, "sentences": problem.sentences}, 503)

    result = report.build(source, versions, memory.shipped())
    result["usage"] = {**usage.__dict__, "seconds": round(time.time() - started, 2)}
    return result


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
        original = pib.read(english) if english else release
        versions = []
        for code, other in original.versions.items():
            if code != "en":
                versions.append({"language": code.split("-")[0], "text": text_of(release if other == prid else pib.read(other))})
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

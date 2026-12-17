"""Read press releases of the Press Information Bureau (pib.gov.in), Government of India.

PIB publishes the same release in up to 15 languages and links the versions to each other
("Read this release in: ..."), so we know which page is the Tamil version of which page.
"""

from __future__ import annotations

import re
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

import httpx
from bs4 import BeautifulSoup

PAGE = "https://www.pib.gov.in/PressReleasePage.aspx?PRID={}"
PUBLIC_LINK = "https://pib.gov.in/PressReleasePage.aspx?PRID={}"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"}

# How PIB labels each language, and Dhyan's code for it. "Bengali-TR" is a second Bengali
# version written for Tripura, so it is kept apart from the Kolkata version.
LABELS = {
    "English": "en", "हिन्दी": "hi", "Hindi": "hi", "Urdu": "ur", "Marathi": "mr", "Bengali": "bn",
    "Bengali-TR": "bn-TR", "Assamese": "as", "Punjabi": "pa", "Gujarati": "gu", "Odia": "or", "Tamil": "ta",
    "Telugu": "te", "Kannada": "kn", "Malayalam": "ml", "Manipuri": "mni", "Nepali": "ne", "Konkani": "kok",
    "Sanskrit": "sa", "Maithili": "mai", "Dogri": "doi", "Bodo": "brx", "Santali": "sat", "Kashmiri": "ks",
    "Sindhi": "sd",
}


class Missing(LookupError):
    """PIB answered, but has no release with this number."""


@dataclass
class Release:
    id: str
    title: str
    subheads: list[str]
    blocks: list[str]
    ministry: str
    date: str
    versions: dict[str, str] = field(default_factory=dict)   # language code -> release id

    @property
    def link(self) -> str:
        return PUBLIC_LINK.format(self.id)

    to_dict = asdict


def release_id(text: str) -> str | None:
    """The PRID in a pasted PIB link, or a bare number."""
    found = re.search(r"pib\.gov\.in/\S*?PRID=(\d{5,9})(?!\d)", text, re.I) or re.fullmatch(r"\s*(\d{6,9})\s*", text)
    return found.group(1) if found else None


def fetch(prid: str, cache: Path | None = None) -> str:
    """HTML of one release. Kept on disk so a page is asked for once.

    Raises Missing when PIB answers without a release, LookupError when it does not answer.
    """
    stored = cache / f"{prid}.html" if cache else None
    if stored and stored.exists():
        return stored.read_text(encoding="utf-8")
    empty = 0
    for attempt in range(4):
        try:
            page = httpx.get(PAGE.format(prid), headers=HEADERS, follow_redirects=True, timeout=45)
            if page.status_code == 200 and "pibReleaseBody" in page.text:
                if stored:
                    stored.parent.mkdir(parents=True, exist_ok=True)
                    stored.write_text(page.text, encoding="utf-8")
                return page.text
            if page.status_code in (200, 404):
                empty += 1
                if empty == 2:          # asked twice, answered twice without a release
                    raise Missing(f"PIB has no release {prid}")
        except httpx.HTTPError:
            pass
        time.sleep(1.5 * (attempt + 1))
    raise LookupError(f"PIB release {prid} could not be read")


def _clean(text: str) -> str:
    return re.sub(r"[ \t\u00a0\u200b\ufeff\u00ad]+", " ", text).strip()


def blocks(body) -> list[str]:
    """Paragraphs, list items and table rows, in reading order, each once."""
    for tag in body.select("script, style, iframe, blockquote.twitter-tweet"):
        tag.decompose()
    for tag in body.find_all("br"):
        tag.replace_with("\n")
    kinds = ["p", "li", "h1", "h2", "h3", "h4", "h5", "tr", "div"]
    found = []
    for tag in body.find_all(kinds):
        if tag.name != "tr" and tag.find_parent("tr"):
            continue
        if tag.name in ("div", "li") and tag.find(kinds):
            continue
        if tag.name == "tr":
            text = " · ".join(filter(None, (_clean(cell.get_text(" ")) for cell in tag.find_all(["td", "th"]))))
            found.append(text.replace("\n", " "))
        else:
            found += [_clean(line) for line in tag.get_text("").split("\n")]
    if not found:
        found = [_clean(line) for line in body.get_text("\n").split("\n")]
    return [line for line in found if line]


def parse(html: str, prid: str) -> Release:
    page = BeautifulSoup(html, "lxml")

    def text(selector: str) -> str:
        tag = page.select_one(selector)
        return _clean(tag.get_text(" ")) if tag else ""

    sub = page.select_one("#ltrSubtitle")
    versions = {}
    for link in page.select(".ReleaseLang a[href*=PRID]"):
        code = LABELS.get(link.get_text(strip=True))
        if code:
            versions[code] = re.search(r"PRID=(\d+)", link["href"]).group(1)
    return Release(
        id=prid,
        title=re.sub(r"\s+", " ", text("#Titleh2")),
        subheads=[_clean(x) for x in sub.get_text("\n").split("\n") if _clean(x)] if sub else [],
        blocks=blocks(page.select_one("#pibReleaseBody")),
        ministry=text("#MinistryName"),
        date=" ".join(re.findall(r"\d{1,2} [A-Z]{3} \d{4}", text("#PrDateTime"))[:1]),
        versions=versions,
    )


def read(prid: str, cache: Path | None = None) -> Release:
    release = parse(fetch(prid, cache), prid)
    if not release.title and not release.blocks:
        raise Missing(f"PIB has no release {prid}")
    return release


def listing(month: int, year: int, ministry: int, day: int = 0) -> list[tuple[str, str]]:
    """(release id, title) of the English releases of one ministry in one month."""
    url = "https://www.pib.gov.in/allRel.aspx?reg=3&lang=1"
    prefix = "ctl00$ContentPlaceHolder1$"
    today = time.localtime()
    form = {
        "ctl00$Bar1$ddlregion": "3", "ctl00$Bar1$ddlLang": "1", prefix + "ddlMinistry": "0",
        prefix + "ddlday": str(today.tm_mday), prefix + "ddlMonth": str(today.tm_mon), prefix + "ddlYear": str(today.tm_year),
    }
    with httpx.Client(headers=HEADERS, follow_redirects=True, timeout=60) as client:
        page = BeautifulSoup(client.get(url).text, "lxml")
        for name, value in (("ddlYear", year), ("ddlMonth", month), ("ddlday", day), ("ddlMinistry", ministry)):
            form[prefix + name] = str(value)
            hidden = {i["name"]: i.get("value", "") for i in page.select("input[type=hidden]") if i.get("name")}
            reply = client.post(url, data={**hidden, "__EVENTTARGET": prefix + name, "__EVENTARGUMENT": "", **form})
            page = BeautifulSoup(reply.text, "lxml")
    found = {}
    for link in page.select("a[href*=PRID]"):
        found[re.search(r"PRID=(\d+)", link["href"]).group(1)] = link.get("title") or link.get_text(strip=True)
    return list(found.items())

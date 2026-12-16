"""Build the data that ships with Tulya: real notices, compared in every language.

    python src/build_notices.py ids.txt [--offline]

Reads each release and all its language versions from pib.gov.in, embeds every point with
Param 2 (stored, so a second run is free), compares every version with the English one and
writes the results to src/data. The app then serves them without any model call.
--offline leaves out whatever would still need the model.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))

from tulya import param2, pib, report, segment  # noqa: E402
from tulya.check import Version  # noqa: E402
from tulya.memory import Memory  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "src" / "data"
PAGES = ROOT / ".cache" / "pib"


def write(path: Path, content) -> None:
    path.write_text(json.dumps(content, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def points_of(release: pib.Release) -> list[segment.Point] | None:
    """The points of a release. With --offline: without headings that have no vector yet, and
    None if a sentence has none, so that no version is ever judged on half its text."""
    points = segment.points(release.blocks, release.title, release.subheads)
    if "--offline" in sys.argv:
        points = [p for p in points if not (p.heading and param2.count_unknown([p.text]))]
        if param2.count_unknown([p.text for p in points]):
            return None
    return points


def ship_vectors(versions: list[Version]) -> None:
    """Store the vector of every sentence, so the shipped notices can be edited and checked
    again without a key or a network. One byte per number."""
    rows = {point.text: vector for v in versions for point, vector in zip(v.points, v.vectors)}
    sample = json.loads((ROOT / "src" / "web" / "sample22.json").read_text(encoding="utf-8"))
    lines = [line for v in [sample["original"], *sample["versions"]] for line in v["text"].split("\n")]
    rows |= dict(zip(lines, param2.embed(lines, "build: 22-language example")))
    texts = list(rows)
    np.savez_compressed(
        param2.SHIPPED,
        keys=np.array([np.frombuffer(param2.text_key(t), np.uint8) for t in texts]),
        blind=np.array([np.frombuffer(param2.digit_blind_key(t), np.uint8) for t in texts]),
        vectors=param2.squeeze(np.stack([rows[t] for t in texts])),
    )
    print(len(texts), "sentences shipped with their vectors")


def remember(checked: dict[str, tuple[Version, dict[str, Version], dict]]) -> Memory:
    """The translation memory: every clearly translated point of every notice."""
    entries, vectors = [], []
    for prid, (source, versions, found) in checked.items():
        clean = report.meaning(source)
        said: list[dict[str, str]] = [{} for _ in source.points]
        for code, result in found["versions"].items():
            for match in result["matches"]:
                if len(match["s"]) == 1 and match["score"] >= 0.6:
                    said[match["s"][0]][code] = " ".join(versions[code].points[j].text for j in match["t"])
        for i, point in enumerate(source.points):
            if said[i] and not point.heading:
                entries.append({"notice": prid, "text": point.text, "said": said[i]})
                vectors.append(clean[i])
    np.savez_compressed(DATA / "memory.npz", vectors=np.stack(vectors).astype(np.float16))
    write(DATA / "memory.json", entries)
    return Memory(np.stack(vectors), entries)


def main(ids: list[str]) -> None:
    (DATA / "notices").mkdir(parents=True, exist_ok=True)
    for old in (DATA / "notices").glob("*.json"):
        old.unlink()

    releases, checked = {}, {}
    empty = Memory(np.zeros((0, report.SMALL), np.float32), [])
    for prid in ids:
        original = pib.read(prid, PAGES)
        others = {code: pib.read(other, PAGES) for code, other in original.versions.items() if code != "en"}
        points = {code: points_of(release) for code, release in [("en", original), *others.items()]}
        skipped = [code for code, found in points.items() if found is None]
        if "en" in skipped or len(skipped) > 2:
            print(prid, "left out: not embedded yet")
            continue
        for code in skipped:
            print(prid, code, "left out: a sentence has no vector yet")
            del others[code]
        releases[prid] = original, others
        source = Version.of("en", points["en"], "build: notices")
        versions = {code: Version.of(code, points[code], "build: notices") for code in others}
        checked[prid] = (source, versions, report.build(source, versions, empty, prid))

    past = remember(checked)
    ship_vectors([v for source, versions, _ in checked.values() for v in (source, *versions.values())])

    index, slips = [], []
    for prid, (source, versions, _) in checked.items():
        original, others = releases[prid]
        about = {"id": prid, "title": original.title, "ministry": original.ministry, "date": original.date}
        found = report.build(source, versions, past, prid)
        for code, result in found["versions"].items():
            result["link"] = others[code].link
            result["points_back"] = f"PRID={prid}" in " ".join(others[code].blocks)
            for clash in result["figures"]:
                slips.append({
                    "notice": prid, "language": code, "source": clash["source"], "target": clash["target"],
                    "agree": clash["agree"], "text": " ".join(source.points[i].text for i in clash["s"]),
                    "said": " ".join(versions[code].points[j].text for j in clash["t"]),
                })
        write(DATA / "notices" / f"{prid}.json", {**about, "link": original.link, **found})
        index.append({
            **about,
            "counted": len(next(iter(found["versions"].values()))["counted"]),
            "versions": {
                code: {"carried": v["carried"], "to_check": v["to_check"], "figures": len(v["figures"])}
                for code, v in found["versions"].items()
            },
        })
    index.sort(key=lambda notice: -int(notice["id"]))
    write(DATA / "index.json", {"notices": index, "slips": slips})
    print(len(index), "notices,", sum(len(n["versions"]) for n in index), "translations,", len(past.entries), "points in memory")


if __name__ == "__main__":
    main(Path(sys.argv[1]).read_text().split())

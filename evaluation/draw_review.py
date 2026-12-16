"""Test 2, step 1. Draw real translations at random, to be read in full by a person.

Twelve versions: five Tamil, four Bengali (either desk), two Marathi, and one of a language
that Tulya calls complete. Only versions with at most 30 points, so each can be read with care.
Versions that were looked at while Tulya was being built are left out of the draw.

The draw was made once, on 17 December 2026. Rebuilding the notices changes the pool, so
running this again may draw others: the twelve that were read are listed in review.json.
"""

import json
import random
import sys
from pathlib import Path

NOTICES = Path(__file__).resolve().parents[1] / "src" / "data" / "notices"
pages = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(NOTICES.glob("*.json"))}
rng = random.Random(17122026)
READ_DURING_DEVELOPMENT = {
    "2216718 ta", "2310811 ta", "2334978 ta", "2334978 bn", "2334978 mr", "2334978 hi", "2334978 mni",
    "2241788 ta", "2268342 ta", "2341179 ta", "2341181 ta", "2347448 ta", "2250032 bn-TR", "2310811 bn-TR", "2292437 bn",
    "2260617 bn", "2316941 mr", "2323264 mr", "2347422 as",
}


def pool(codes: set[str], gaps: bool) -> list[tuple[str, str]]:
    found = []
    for prid, page in pages.items():
        for code, v in sorted(page["versions"].items()):
            left_out = sum(v["source_status"][i] == "missing" for i in v["counted"])
            if f"{prid} {code}" in READ_DURING_DEVELOPMENT:
                continue
            if code in codes and len(v["counted"]) <= 30 and (left_out > 0) == gaps:
                found.append((prid, code))
    return found


drawn = (
    rng.sample(pool({"ta"}, True), 5) + rng.sample(pool({"bn", "bn-TR"}, True), 4)
    + rng.sample(pool({"mr"}, True), 2) + rng.sample(pool({"hi", "kn", "te", "gu", "pa", "ml", "or", "as", "ur"}, False), 1)
)

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for prid, code in drawn[int(sys.argv[1]) : int(sys.argv[2])] if len(sys.argv) > 2 else []:
        page, v = pages[prid], pages[prid]["versions"][code]
        print(f"\n##### {prid} {code}")
        for j, p in enumerate(v["points"]):
            print(f"({j}) {p['text']}")
        print("---")
        for i, p in enumerate(page["points"]):
            if i in v["counted"]:
                to = next((m["t"] for m in v["matches"] if i in m["s"]), "")
                print(f"[{i}] {v['source_status'][i].upper() if v['source_status'][i] != 'there' else 'there'} {to} {p['text']}")
    if len(sys.argv) <= 2:
        print(drawn)

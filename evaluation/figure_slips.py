"""Test 3. Wrong figures, planted in real translations.

We take sentence pairs from the real notices whose figures agree, change one figure in the
translation the way a typist would, and see whether Tulya notices. The model plays no part:
figures are compared by rules.
"""

import json
import random
import re
import unicodedata
from collections import Counter, defaultdict

from draw_review import pages
from in22_documents import ROOT

from tulya.figures import compare_figures, figures, spare_figures


def digit_like(new: str, old: str) -> str:
    """The digit `new`, in the script that `old` is written in."""
    return chr(ord(old) - unicodedata.decimal(old) + int(new))


def slip(text: str, kind: str, rng: random.Random) -> str | None:
    """Change one figure of at least three digits. None if the text has no fitting figure."""
    spots = [m for m in re.finditer(r"\d[\d,.]*\d", text) if sum(c.isdigit() for c in m.group()) >= 3]
    spots = [m for m in spots if not re.fullmatch(r"(19|20)\d\d", "".join(str(unicodedata.decimal(c)) if c.isdigit() else c for c in m.group()))]
    rng.shuffle(spots)
    for m in spots:
        old = m.group()
        places = [i for i, c in enumerate(old) if c.isdigit()]
        if kind == "one digit wrong":
            i = rng.choice(places[1:])
            new = old[:i] + digit_like(str((unicodedata.decimal(old[i]) + rng.randint(1, 9)) % 10), old[i]) + old[i + 1 :]
        elif kind == "two digits swapped":
            pairs = [(a, b) for a, b in zip(places, places[1:]) if old[a] != old[b]]
            if not pairs:
                continue
            a, b = rng.choice(pairs)
            new = old[:a] + old[b] + old[a + 1 : b] + old[a] + old[b + 1 :]
        elif kind == "point moved or lost":
            if "." not in old or old.count(".") > 1:
                continue
            digits = old.replace(".", "")
            at = old.index(".") + rng.choice([1, 2])
            new = digits if at >= len(digits) else digits[:at] + "." + digits[at:]
        else:                                                    # the figure is left out
            new = ""
        return text[: m.start()] + new + text[m.end() :]
    return None


KINDS = ["one digit wrong", "two digits swapped", "point moved or lost", "figure left out"]
rng = random.Random(5)
caught, tried, clean, quiet = Counter(), Counter(), 0, 0
by_language = defaultdict(Counter)
for prid, page in pages.items():
    for code, v in page["versions"].items():
        text_of = lambda points, numbers: " ".join(points[i]["text"] for i in numbers)
        pairs = [(text_of(page["points"], m["s"]), text_of(v["points"], m["t"])) for m in v["matches"]]
        alone = [p["text"] for p, state in zip(v["points"], v["target_status"]) if state == "missing"]
        for match, (source, target), spare in zip(v["matches"], pairs, spare_figures(pairs, alone)):
            one = len(match["s"]) == len(match["t"]) == 1
            if match["score"] < 0.5 or not figures(target) or any(compare_figures(source, target, spare, one)):
                continue                                          # unsure, or already reported as a real mistake
            for kind in KINDS:
                bad = slip(target, kind, rng)
                if bad is None or not figures(bad):
                    continue
                tried[kind] += 1
                hit = bool(any(compare_figures(source, bad, spare, one)))
                caught[kind] += hit
                by_language[code]["tried"] += 1
                by_language[code]["caught"] += hit

for kind in KINDS:
    print(f"{kind:22} {caught[kind]:5} of {tried[kind]:5} = {caught[kind] / tried[kind]:.1%}")
print(f"{'all':22} {sum(caught.values()):5} of {sum(tried.values()):5} = {sum(caught.values()) / sum(tried.values()):.1%}")
print({c: f"{n['caught'] / n['tried']:.0%}" for c, n in by_language.items()})
(ROOT / "evaluation" / "results" / "figure_slips.json").write_text(json.dumps(
    {kind: {"tried": tried[kind], "caught": caught[kind]} for kind in KINDS}, indent=1), encoding="utf-8")

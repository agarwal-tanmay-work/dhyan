"""Test 2, step 2. Score Dhyan against the reading of twelve real translations.

review.json says, for each of their 212 points, whether a reader of that version would learn
it. It was filled in by reading the versions in full. The reader was an AI coding assistant, not
a native speaker, and could see Dhyan's answers (README.md says more). The draw (draw_review.py)
was made once. Its twelve versions are the ones listed in review.json.
"""

import json
from collections import Counter

from draw_review import pages
from in22_documents import ROOT

truth = json.loads((ROOT / "evaluation" / "review.json").read_text(encoding="utf-8"))
drawn = {(x["notice"], x["version"]) for x in truth}
assert all(pages[x["notice"]]["points"][x["point"]]["text"] == x["text"] for x in truth), "the points have moved"

tally, mistakes = Counter(), []
for x in truth:
    said = pages[x["notice"]]["versions"][x["version"]]["source_status"][x["point"]]
    said = "there" if said == "repeat" else said
    tally[said, x["there"]] += 1
    if (said == "missing") == x["there"]:
        mistakes.append(f"  {x['notice']} {x['version']} [{x['point']}] said {said}, really {'there' if x['there'] else 'left out'}: {x['text'][:90]}")

alarms = tally["missing", True] + tally["missing", False]
gaps = sum(n for (_, there), n in tally.items() if not there)
result = {
    "versions": len(drawn), "points": len(truth),
    "alarms": alarms, "alarms_right": tally["missing", False],
    "gaps": gaps, "gaps_found": tally["missing", False], "gaps_marked_to_check": tally["check", False],
    "there": tally["there", True] + tally["there", False], "there_right": tally["there", True],
    "to_check": tally["check", True] + tally["check", False],
}
print(json.dumps(result, indent=1))
print(*mistakes, sep="\n")
(ROOT / "evaluation" / "results" / "review.json").write_text(json.dumps(result, indent=1), encoding="utf-8")

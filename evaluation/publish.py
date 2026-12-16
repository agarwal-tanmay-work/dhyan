"""Collect the results that the app shows on its "How well it works" page."""

import json

from in22_documents import ROOT

results = ROOT / "evaluation" / "results"
read = lambda name: json.loads((results / f"{name}.json").read_text(encoding="utf-8"))
seeded = read("seeded_gaps")
(ROOT / "src" / "web" / "results.json").write_text(json.dumps({
    "seeded": {"overall": seeded["overall"], "by_language": seeded["by_language"]},
    "review": read("review"), "slips": read("figure_slips"),
}, separators=(",", ":")), encoding="utf-8")
print("written")

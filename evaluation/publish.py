"""Collect the results: for the app's "How well it works" page, and as lists a person can check."""

import csv
import json

from draw_review import pages
from in22_documents import ROOT

from tulya.languages import LANGUAGES

results = ROOT / "evaluation" / "results"
read = lambda name: json.loads((results / f"{name}.json").read_text(encoding="utf-8"))
seeded, matching = read("seeded_gaps"), read("model_findings")["matching"]
(ROOT / "src" / "web" / "results.json").write_text(json.dumps({
    "seeded": {"overall": seeded["overall"], "by_language": seeded["by_language"]},
    "review": read("review"), "slips": read("figure_slips"),
    # Wrong translations picked, as a share: Param 2 as it comes, and with the two corrections.
    "model": {
        "pairs": 253, "all": [1 - matching["all 253 pairs"][i] for i in (0, 2)],
        **{code: [1 - matching[f"English and {LANGUAGES[code].name}"][i] for i in (0, 2)] for code in ("mni", "sat", "ks")},
    },
}, separators=(",", ":")), encoding="utf-8")

# Every figure that differs between an official original and an official translation.
index = json.loads((ROOT / "src" / "data" / "index.json").read_text(encoding="utf-8"))
name = lambda code: LANGUAGES[code.split("-")[0]].name + (" (Tripura)" if code.endswith("TR") else "")
with open(results / "wrong_figures.csv", "w", encoding="utf-8-sig", newline="") as file:
    out = csv.writer(file)
    out.writerow(["date", "notice", "language", "English figure", "figure in the translation", "other versions that agree with English",
                  "English sentence", "translated sentence", "English page", "translated page"])
    for slip in sorted(index["slips"], key=lambda s: s["notice"], reverse=True):
        page = pages[slip["notice"]]
        out.writerow([page["date"], page["title"], name(slip["language"]), slip["source"], slip["target"],
                      f"{len(slip['agree'])}: {', '.join(map(name, slip['agree']))}", slip["text"], slip["said"], page["link"],
                      page["versions"][slip["language"]]["link"]])

# Every point that an official translation leaves out.
with open(results / "left_out.csv", "w", encoding="utf-8-sig", newline="") as file:
    out = csv.writer(file)
    out.writerow(["notice", "language", "point left out", "translated page"])
    rows = 0
    for prid, page in pages.items():
        for code, v in page["versions"].items():
            for i in v["counted"]:
                if v["source_status"][i] == "missing":
                    out.writerow([page["title"], name(code), page["points"][i]["text"], v["link"]])
                    rows += 1
print(len(index["slips"]), "wrong figures;", rows, "points left out")

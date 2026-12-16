"""One passage in English and all 22 scheduled languages, with a few sentences removed.

Writes src/web/sample22.json, an example on the "Check a translation" page. The sentences
come from IN22-Gen (AI4Bharat, CC BY 4.0).
"""

import json
import random

from in22_documents import INDIAN, ROOT, table

from tulya import param2
from tulya.languages import LANGUAGES

ROWS = [217, 232, 233, 374, 267, 315, 265, 604, 748, 740]
WHOLE = {"hi", "ur", "te", "gu", "mai", "kok"}            # versions left as they are

data = table()
rng = random.Random(22)
versions, removed = [], {}
for code in INDIAN:
    gone = set() if code in WHOLE else set(rng.sample(range(len(ROWS)), rng.choice([1, 1, 2, 2, 3])))
    column = data[LANGUAGES[code].in22]
    removed[code] = sorted(gone)
    versions.append({"language": code, "text": "\n".join(column[r].strip() for i, r in enumerate(ROWS) if i not in gone)})

sample = {
    "title": "Ten sentences in all 22 languages",
    "original": {"language": "en", "text": "\n".join(data["eng_Latn"][r].strip() for r in ROWS)},
    "versions": versions, "removed": removed,
}
assert not param2.count_unknown([line for v in [sample["original"], *versions] for line in v["text"].split("\n")])
(ROOT / "src" / "web" / "sample22.json").write_text(json.dumps(sample, ensure_ascii=False, indent=1), encoding="utf-8")
print(removed)

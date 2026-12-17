"""Average sentence vector of each language, from the development documents only.

Writes src/data/usual.npz. Dhyan mixes it in when a text is too short to have an average of
its own (see align.centre).
"""

import numpy as np

from in22_documents import DEV, ROOT, documents, table

from tulya import param2
from tulya.languages import LANGUAGES

data = table()
rows = [r for doc in documents(data)[:DEV] for r in doc]
usual = {
    code: param2.embed([data[lang.in22][r].strip() for r in rows], "evaluation").mean(0).astype(np.float16)
    for code, lang in LANGUAGES.items()
}
usual["all"] = np.mean(list(usual.values()), axis=0).astype(np.float16)
(ROOT / "src" / "data").mkdir(exist_ok=True)
np.savez_compressed(ROOT / "src" / "data" / "usual.npz", **usual)
print(len(usual), "averages from", len(rows), "sentences each")

"""Check a translation from the command line.

    python -m tulya original.txt tamil.txt [hindi.txt ...]
    python -m tulya --strict original.txt tamil.txt      exit with an error if anything is missing

With --strict it works as a gate before publishing, the way a spell-check or a test does.
"""

from __future__ import annotations

import sys
from pathlib import Path

from . import memory, param2, report, segment
from .check import Version
from .languages import LANGUAGES, detect
from .readers import Unreadable, read_file


def main(arguments: list[str]) -> int:
    strict = "--strict" in arguments
    files = [Path(a) for a in arguments if not a.startswith("--")]
    if len(files) < 2:
        print(__doc__)
        return 2
    usage, texts = param2.Usage(), []
    try:
        for file in files:
            text = read_file(file.name, file.read_bytes())
            points = segment.points_from_text(text, param2.is_known)
            texts.append((file, Version.of(detect(text) or "en", points, "check: command line", usage=usage)))
    except (OSError, Unreadable) as problem:
        print(f"{file}: {problem}")
        return 2
    except param2.ModelUnavailable as problem:
        print(f"{problem.reason} {problem.sentences} sentences still need it.")
        return 2

    source = texts[0][1]
    found = report.build(source, {str(file): version for file, version in texts[1:]}, memory.shipped())
    problems = 0
    for name, version in found["versions"].items():
        language = LANGUAGES[version["language"]].name
        missing = [i for i, state in enumerate(version["source_status"]) if state == "missing"]
        missing.sort(key=lambda i: not found["points"][i].get("figures"))      # amounts and dates first
        problems += len(missing) + len(version["figures"])
        print(f"\n{name} ({language}): {version['carried']} of {len(version['counted'])} points are there")
        for i in missing:
            print(f"  ‸ left out  {found['points'][i]['text']}")
        for i in (i for i, state in enumerate(version["source_status"]) if state == "check"):
            print(f"  ? check     {found['points'][i]['text']}")
        for clash in version["figures"]:
            print(f"  ≠ figure    original {clash['source']}, here {clash['target']}: {found['points'][clash['s'][0]]['text']}")
    print(f"\nParam 2 calls: {usage.calls} ({usage.sent} new sentences, {usage.tokens} tokens; {usage.known} already known)")
    return 1 if strict and problems else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))

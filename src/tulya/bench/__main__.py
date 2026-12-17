"""Audit a translated benchmark from the command line.

    cd src
    python -m tulya.bench items.jsonl                 rules only: free, no key
    python -m tulya.bench items.jsonl --model         also the Param 2 checks (needs a key)
    python -m tulya.bench items.jsonl --strict        exit with status 1 if any item is broken

One JSON object per line:

    {"question": "...", "options": ["...", "..."], "answer": 1,
     "translated_question": "...", "translated_options": ["...", "..."], "language": "hi", "id": "row-17"}

`answer` may be an index or a letter. One verdict per line goes to standard output, as JSON; a
count of each verdict goes to standard error.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from .. import param2
from .audit import audit_pairs, card
from .items import Item, Pair


def read(path: Path) -> list[Pair]:
    pairs = []
    for n, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), start=1):
        if not line.strip():
            continue
        row = json.loads(line)
        english = Item.of(row["question"], row["options"], row["answer"])
        translated = Item.of(row["translated_question"], row["translated_options"], english.answer)
        pairs.append(Pair(str(row.get("id", f"line-{n}")), english, translated, row.get("language", "hi")))
    return pairs


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m tulya.bench", description="Audit a translated multiple-choice benchmark.")
    parser.add_argument("file", type=Path, help="one JSON item per line")
    parser.add_argument("--model", action="store_true", help="also ask Param 2 Embedding (needs BHARATGEN_API_KEY)")
    parser.add_argument("--strict", action="store_true", help="exit with status 1 if any item is broken")
    args = parser.parse_args()
    try:
        pairs = read(args.file)
    except (OSError, ValueError, KeyError) as problem:
        print(f"Could not read {args.file}: {problem}", file=sys.stderr)
        return 2
    usage = param2.Usage()
    try:
        verdicts = audit_pairs(pairs, use_model=args.model, why="cli: a translated benchmark", usage=usage)
    except param2.ModelUnavailable as problem:
        print(f"{problem.reason} Run without --model for the rule checks alone.", file=sys.stderr)
        return 2
    for pair, verdict in zip(pairs, verdicts, strict=True):
        print(json.dumps(card(pair, verdict), ensure_ascii=False))
    levels = Counter(v.level for v in verdicts)
    print(f"{len(verdicts)} items: " + ", ".join(f"{levels[k]} {k}" for k in ("broken", "weakened", "check", "clean")), file=sys.stderr)
    if args.model:
        print(f"Param 2: {usage.calls} requests, {usage.tokens} tokens, {usage.known} texts already known.", file=sys.stderr)
    return 1 if args.strict and levels["broken"] else 0


if __name__ == "__main__":
    sys.exit(main())

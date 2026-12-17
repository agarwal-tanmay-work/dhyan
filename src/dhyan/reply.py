"""Before the agent speaks: does its translated reply still say everything its English reply says?

An AI agent often thinks in English and answers a Tamil caller through machine translation. If the
translation drops "within 7 days" or turns ₹500 into ₹5,000, the caller is misinformed by a
reply that looked fine. This check reuses Tulya's comparison of versions: every point of the
English reply must have a counterpart in the translation, and every figure must agree.
"""

from __future__ import annotations

from tulya import param2, segment
from tulya.check import Version, compare
from tulya.languages import detect


def check_reply(english: str, translated: str, language: str = "", *, api_key: str | None = None,
                usage: param2.Usage | None = None) -> dict:
    """{"safe": bool, "missing": [English points], "figures": [{"english", "translated"}], "points": n}."""
    language = language or detect(translated) or "hi"
    source_points = segment.points_from_text(english)
    target_points = segment.points_from_text(translated)
    if not source_points or not target_points:
        return {"safe": False, "missing": [p.text for p in source_points], "figures": [], "points": len(source_points), "language": language}
    source = Version.of("en", source_points, "dhyan: an agent's reply", api_key, usage)
    target = Version.of(language, target_points, "dhyan: an agent's reply", api_key, usage)
    found = compare(source, target)
    missing = [source_points[i].text for i, s in enumerate(found["source_status"]) if s == "missing"]
    loose = [source_points[i].text for i, s in enumerate(found["source_status"]) if s == "check"]
    figures = [{"english": c["source"], "translated": c["target"]} for c in found["figures"]]
    return {"safe": not missing and not figures, "missing": missing, "loose": loose, "figures": figures,
            "points": len(source_points), "language": language}

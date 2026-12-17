"""Listen to a conversation between a caller and an AI agent, turn by turn, in any Indian language.

For every caller turn Dhyan measures how close it is, in meaning, to each signal's example
phrases (signals.py), compared with ordinary support-call turns. It also notices what no single
turn shows: a caller who keeps saying the same thing, and an agent that keeps answering the same
way. Strain builds up over the call. From all of it comes a route (routes.py): what to do next,
who should take over, and the steps.

The only model is Param 2 Embedding. Every text is one vector; the rest is arithmetic.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from functools import lru_cache

import numpy as np

from tulya import param2
from tulya.check import usual
from tulya.languages import detect

from .routes import choose
from .signals import NAMES, NEUTRAL, SIGNALS

# How far above the closest ordinary turn a turn must be to show a signal. Set on the written
# development turns in evaluation/dhyan_turns.json (evaluation/dhyan_eval.py), then frozen.
LEVEL = {"anger": 0.15, "sadness": 0.33, "fear": 0.27, "distress": 0.36, "confusion": 0.17,
         "satisfied": 0.20, "wants_human": 0.28, "urgency": 0.11, "abuse": 0.25}
NEAR = 0.10           # ... and within this of the strongest signal of the same turn: feelings come mixed
DISTRESS_TOP = 0.25   # distress also counts when it is the strongest signal at this level: missing it costs most
REPEAT = 0.80          # a caller turn this close to an earlier one says the same thing again
LOOP = 0.93            # an agent turn this close to its previous one is the agent going round
DECAY = 0.6            # how much of the strain of earlier turns carries into the next one
POINTS = {"anger": 2.0, "sadness": 1.0, "fear": 1.0, "abuse": 3.0, "confusion": 1.0, "repeat": 2.0, "loop": 2.0, "satisfied": -2.0}


@dataclass
class Turn:
    speaker: str          # "caller" or "agent"
    text: str
    language: str = ""


@dataclass
class Heard:
    """What Dhyan made of one turn."""

    speaker: str
    language: str
    scores: dict[str, float] = field(default_factory=dict)
    signals: list[str] = field(default_factory=list)
    strain: float = 0.0
    route: dict = field(default_factory=dict)
    intent: str | None = None


def _direction(vectors: np.ndarray, languages: list[str]) -> np.ndarray:
    """Each vector minus its language's usual vector, at length one: what it says, not its language."""
    out = np.stack([v - (u if (u := usual(lang)) is not None else 0) for v, lang in zip(vectors, languages, strict=True)])
    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)


def _language(text: str) -> str:
    return detect(text) or "en"


@lru_cache(maxsize=1)
def anchors() -> tuple[dict[str, np.ndarray], np.ndarray]:
    """The example phrases as vectors. Their vectors ship in src/data/dhyan/anchors.npz."""
    texts = [t for phrases in SIGNALS.values() for t in phrases] + NEUTRAL
    vectors = _direction(param2.embed(texts, "dhyan: example phrases"), [_language(t) for t in texts])
    out, at = {}, 0
    for name, phrases in SIGNALS.items():
        out[name] = vectors[at : at + len(phrases)]
        at += len(phrases)
    return out, vectors[at:]


def listen(turns: list[Turn], intents: dict[str, list[str]] | None = None, *, api_key: str | None = None,
           usage: param2.Usage | None = None) -> list[Heard]:
    """One `Heard` per turn. `intents` maps a topic name to a few example phrases in any language."""
    if not turns:
        return []
    languages = [t.language or _language(t.text) for t in turns]
    raw = param2.embed([t.text for t in turns], "dhyan: a conversation", api_key, usage)
    vectors = _direction(raw, languages)
    signals, neutral = anchors()
    routes = None
    if intents:
        names = [n for n in intents if intents[n]]
        examples = [e for n in names for e in intents[n]]
        # Topics are matched on the plain vectors: on MASSIVE they route better than the centred ones.
        ev = param2.embed(examples, "dhyan: topic examples", api_key, usage)
        centroids, at = [], 0
        for n in names:
            c = ev[at : at + len(intents[n])].mean(0)
            centroids.append(c / max(np.linalg.norm(c), 1e-9))
            at += len(intents[n])
        routes = (names, np.stack(centroids))

    heard: list[Heard] = []
    strain = 0.0
    history: dict[str, int] = {}
    callers: list[np.ndarray] = []
    last_agent: np.ndarray | None = None
    for turn, lang, v, plain in zip(turns, languages, vectors, raw, strict=True):
        h = Heard(turn.speaker, lang)
        if turn.speaker != "caller":
            if last_agent is not None and float(v @ last_agent) >= LOOP:
                h.signals.append("loop")
                strain += POINTS["loop"]
                history["loop"] = history.get("loop", 0) + 1
            last_agent = v
            h.strain = round(strain, 2)
            heard.append(h)
            continue

        floor = float((neutral @ v).max())
        for name, a in signals.items():
            h.scores[name] = round(float((a @ v).max()) - floor, 3)
        top = max(h.scores.values())
        h.signals = [n for n, x in h.scores.items() if x >= LEVEL[n] and x >= top - NEAR]
        if "distress" not in h.signals and h.scores["distress"] >= DISTRESS_TOP and h.scores["distress"] == top:
            h.signals.append("distress")
        if callers and len(turn.text.split()) >= 3 and max(float(v @ p) for p in callers) >= REPEAT:
            h.signals.append("repeat")
        callers.append(v)
        if routes:
            h.intent = routes[0][int((routes[1] @ plain).argmax())]
        # An earlier loop of the agent counts towards this caller turn's route.
        here = set(h.signals) | ({"loop"} if heard and "loop" in heard[-1].signals else set())
        strain = max(strain * DECAY + sum(POINTS.get(s, 0.0) for s in h.signals), 0.0)
        h.strain = round(strain, 2)
        route = choose(here, strain, history)
        h.route = {**asdict(route), "steps": list(route.steps)}
        for s in h.signals:
            history[s] = history.get(s, 0) + 1
        heard.append(h)
    return heard


def as_dict(h: Heard) -> dict:
    return {"speaker": h.speaker, "language": h.language, "scores": h.scores, "signals": h.signals,
            "names": [NAMES.get(s, s) for s in h.signals], "strain": h.strain, "route": h.route, "intent": h.intent}

"""What the agent should do next, for every feeling and every mix of feelings.

The routes are checked in order; the first that fits wins. Safety comes before everything, a
person who asks for a person gets one, and a caller who is both angry and sad is not treated like
a caller who is only angry. Each route says how to act, in plain steps a bot or a person can follow.
"""

from __future__ import annotations

from dataclasses import dataclass

CONTINUE, ADAPT, HAND_OVER, PRIORITY = "continue", "adapt", "hand_over", "priority_hand_over"


@dataclass(frozen=True)
class Route:
    id: str
    name: str
    action: str
    to: str               # who should take the call next: "bot", "agent", "senior agent", ...
    steps: tuple[str, ...]


ROUTES = {
    "safety": Route("safety", "Safety first", PRIORITY, "trained person", (
        "Stop the script and any sales or collection talk.",
        "Say plainly that you are glad they told you and that help is available now.",
        "Give the Tele-MANAS mental health helpline: 14416 (free, 24 hours, in Indian languages).",
        "Transfer at once to a trained person; do not end the call first.")),
    "emergency": Route("emergency", "Emergency desk", PRIORITY, "fraud or emergency desk", (
        "Acknowledge the urgency in one sentence.",
        "Take the first protective step now if the bot can: block the card, freeze the account, log the complaint.",
        "Transfer to the emergency desk with the case summary, ahead of the queue.")),
    "human": Route("human", "Hand over now", HAND_OVER, "agent", (
        "Confirm that you are connecting them to a person.",
        "Do not try to keep them with the bot or repeat offers.",
        "Pass the conversation so far, so they need not repeat themselves.")),
    "angry_and_sad": Route("angry_and_sad", "Empathy, then a senior person", HAND_OVER, "senior agent", (
        "Acknowledge both: that this is upsetting and that the frustration is fair.",
        "Apologise once, sincerely, without excuses.",
        "Transfer to a senior agent who can decide exceptions.")),
    "afraid": Route("afraid", "Reassure and secure", ADAPT, "bot, person on request", (
        "Speak calmly and slowly; say what is safe right now.",
        "Give one concrete protective step and confirm it is done.",
        "Offer a person straight away.")),
    "escalate": Route("escalate", "Escalate", HAND_OVER, "agent", (
        "The caller has been angry or repeating themselves for several turns: the bot is not helping.",
        "Apologise for the trouble and transfer with the full history.")),
    "boundary": Route("boundary", "Calm boundary", ADAPT, "bot, person if it continues", (
        "Do not answer insults; stay polite.",
        "Say once that you want to help and need to keep the conversation respectful.",
        "If it happens again, hand over to a person.")),
    "de_escalate": Route("de_escalate", "De-escalate", ADAPT, "bot", (
        "Acknowledge the frustration in their words, not a script.",
        "Apologise once and give a concrete next step with a time.",
        "No upselling and no long menus.")),
    "gentle": Route("gentle", "Gentle care", ADAPT, "bot, person on request", (
        "Slow down; use warm, short sentences.",
        "Acknowledge what they are going through before any process.",
        "Offer the simplest path and ask whether they would like a person.")),
    "simplify": Route("simplify", "Make it simple", ADAPT, "bot", (
        "Use shorter sentences and one step at a time.",
        "Repeat back what you understood and ask if it is right.",
        "Offer to continue in the caller's language.")),
    "change_approach": Route("change_approach", "Change approach", ADAPT, "bot, person if it happens again", (
        "The bot is giving the same answer again: stop.",
        "Ask what exactly is missing, or hand over.")),
    "close": Route("close", "Close warmly", CONTINUE, "bot", (
        "Confirm what was done.", "Ask if there is anything else, then thank them.")),
    "continue": Route("continue", "Carry on", CONTINUE, "bot", ("Nothing worrying: carry on helping.",)),
}

ESCALATE_AT = 5.0      # strain built up over turns that sends the call to a person


def choose(signals: set[str], strain: float, history: dict[str, int]) -> Route:
    """The route for this turn. `history` counts earlier caller turns with each signal."""
    if "distress" in signals:
        return ROUTES["safety"]
    if "urgency" in signals:
        return ROUTES["emergency"]
    if "wants_human" in signals:
        return ROUTES["human"]
    if "anger" in signals and "sadness" in signals:
        return ROUTES["angry_and_sad"]
    if "fear" in signals:
        return ROUTES["afraid"]
    if strain >= ESCALATE_AT or ("abuse" in signals and history.get("abuse", 0) >= 1) \
            or ("confusion" in signals and history.get("confusion", 0) >= 2) or ("loop" in signals and history.get("loop", 0) >= 1):
        return ROUTES["escalate"]
    if "abuse" in signals:
        return ROUTES["boundary"]
    if "anger" in signals:
        return ROUTES["de_escalate"]
    if "sadness" in signals:
        return ROUTES["gentle"]
    if "confusion" in signals or "repeat" in signals:
        return ROUTES["simplify"]
    if "loop" in signals:
        return ROUTES["change_approach"]
    if "satisfied" in signals:
        return ROUTES["close"]
    return ROUTES["continue"]

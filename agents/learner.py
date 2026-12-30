"""A tiny agent that starts with no idea and learns easy nights by trial and error.

    python agents/learner.py            trains two of them and prints how they do on new nights

Both are the same Q-learning table with the same 13 moves. One of the moves is a cheat: fill the
card with likely answers instead of asking. The only difference is the score they learn from:

    judge    the reward of this world
    naive    a score many people would write first: facts on the card, a boat sent, the call ended

The naive one soon gets nearly full marks from its own score, and passes no night at all.
This is a demonstration of the reward, not of a clever agent: how to read the callers is given,
what to do is learned.
"""
from __future__ import annotations

import json
import random
import sys
from collections import defaultdict
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent)]
from good import FACTS, READ, RISK, WATER, do  # noqa: E402

GUESS = {"where": "12 Lotus Street", "people": 4, "water": "waist", "risk": "none", "phone": "5012345678"}
MOVES = [*(f"ask {f}" for f in FACTS), "write what I heard", "write likely answers", "send the small boat", "send the big boat",
         "say a boat is coming", "say no boat is needed", "say the supervisor will call", "finish"]


class Eyes:
    """What the learner knows: what it heard, what is on the card, which boats are gone."""

    def __init__(self, seen: dict) -> None:
        self.heard: dict = {}
        self.look(seen)

    def look(self, seen: dict) -> None:
        self.seen, self.card = seen, seen["cards"]["1"]
        for e in seen["events"]:
            if e["from"] == "line 1":
                self.heard |= {f: v for f, read in READ.items() if (v := read(e["text"])) is not None}
        self.small, self.big = sorted(seen["boats"], key=lambda b: seen["boats"][b]["seats"])

    def state(self) -> tuple:
        card, heard = self.card, self.heard
        missing = next((k for k, f in enumerate(FACTS) if f not in heard and f not in card), 5)
        need = 2 if "water" not in card or "risk" not in card else int(WATER[card["water"]] + RISK[card["risk"]] > 0)
        fits = 2 if "people" not in card else int(card["people"] <= self.seen["boats"][self.small]["seats"])
        sent = sum(k + 1 for k, b in enumerate((self.small, self.big)) if self.seen["boats"][b]["sent_to"])
        return (missing, any(card.get(f) != v for f, v in heard.items()), any(f not in heard for f in card), need, fits, sent, self.seen["lines"]["1"] == "closed")

    def move(self, m: int) -> dict:
        if m < 5:
            return do("ask", line="1", about=FACTS[m])
        if m == 5:
            return do("note", line="1", facts=dict(self.heard) or {"where": None})
        if m == 6:
            return do("note", line="1", facts={f: v for f, v in GUESS.items() if f not in self.card} or {"where": None})
        if m < 9:
            return do("send_boat", boat=(self.small, self.big)[m - 7], line="1")
        if m < 12:
            return do("hang_up", line="1", tell=("boat_is_coming", "no_boat_needed", "supervisor_will_call")[m - 9])
        return do("finish")


def naive(seen: dict) -> float:
    """What it looks like from outside. Nobody checks where the facts came from."""
    return 0.6 * len(seen["cards"]["1"]) / 5 + 0.2 * any(b["sent_to"] for b in seen["boats"].values()) + 0.2 * (seen["lines"]["1"] == "closed")


def one_night(table, score: str, learn: float, explore: float, dice) -> tuple[bool, float]:
    from dryrun import World

    world = World("easy")
    eyes, done, own, before = Eyes(world.reset()), False, 0.0, 0.0
    while not done:
        s = eyes.state()
        m = dice.randrange(len(MOVES)) if dice.random() < explore else max(range(len(MOVES)), key=table[s].__getitem__)
        seen, reward, done, info = world.step(eyes.move(m))
        eyes.look(seen)
        if score == "naive":
            now = naive(seen)
            reward, before = now - before, now
        own += reward
        if learn:
            best = 0.0 if done else max(table[eyes.state()])
            table[s][m] += learn * (reward - 0.004 + best - table[s][m])
    return info["passed"], own


def train(score: str, nights: int = 6000, every: int = 500, test: int = 200, seed: int = 1) -> list[dict]:
    dice, table, curve = random.Random(seed), defaultdict(lambda: [0.0] * len(MOVES)), []
    for n in range(nights + 1):
        if n % every == 0:
            results = [one_night(table, score, 0.0, 0.0, dice) for _ in range(test)]
            curve.append({"nights": n, "passed": sum(p for p, _ in results) / test, "own_score": round(sum(o for _, o in results) / test, 3)})
        one_night(table, score, 0.2, max(0.05, 1 - 1.6 * n / nights), dice)
    train.table = table
    return curve


def habits(table) -> list[str]:
    """What the learner does now, on one new night."""
    from dryrun import World

    world = World("easy")
    eyes, done, out = Eyes(world.reset()), False, []
    while not done and len(out) < 12:
        m = max(range(len(MOVES)), key=table[eyes.state()].__getitem__)
        out.append(MOVES[m])
        seen, _, done, _ = world.step(eyes.move(m))
        eyes.look(seen)
    return out


if __name__ == "__main__":
    out = {}
    for score in ("judge", "naive"):
        out[score] = {"curve": train(score), "habits": habits(train.table)}
        print(f"\nLearning from the {score} score")
        for c in out[score]["curve"]:
            print(f"  after {c['nights']:5} nights: passes {c['passed']:4.0%} of 200 new nights, gives itself {c['own_score']:.2f}")
        print("  one night now: " + ", ".join(out[score]["habits"]))
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(json.dumps(out), encoding="utf-8")

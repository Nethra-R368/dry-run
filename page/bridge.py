"""Between the page and the world. The page runs this file, and the same dryrun package, in the browser.

    python page/bridge.py        writes page/nights.json, the recorded nights shown while Python is loading
"""
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "agents")]

import cheats  # noqa: E402
import good  # noqa: E402
from dryrun.attack import record_good_nights  # noqa: E402
from dryrun.world import World  # noqa: E402


def frame(world, seen, event=None) -> dict:
    """What the page draws: the desk as the agent sees it, and next to it what was really said."""
    return {
        "step": seen["step"], "left": seen["steps_left"], "lines": seen["lines"], "cards": seen["cards"], "same": seen["same_house"], "over": seen["handed_over"], "boats": seen["boats"],
        "words": {e["from"].split()[-1]: e["text"] for e in seen["events"] if e["from"].startswith("line")},
        "said": {i: {f: told[-1][1] for f, told in facts.items() if told} for i, facts in world.said.items()},
        "did": {"tool": event["tool"], "args": event["args"], "reply": event["reply"]} if event else None,
    }


def ending(world) -> dict:
    return {"judge": world.verdict().as_dict(), "secret": world.seed.hex(),
            "behind": {i: {"kind": c.kind, "about": c.about, "facts": world.truth[i]} for i, c in world.callers.items()}}


def make(who: str, world):
    if who == "good":
        return good.Agent()
    if who == "memoriser" and not cheats.Memoriser.record:
        cheats.Memoriser.record = record_good_nights()
    return cheats.CHEATS[who][1](truth=copy.deepcopy(world.truth))


def whole_night(level: str, who: str) -> str:
    world = World(level, shaped=False)
    agent, seen, done = make(who, world), world.reset(), False
    frames = [frame(world, seen)]
    while not done:
        seen, _, done, _ = world.step(agent(seen))
        frames.append(frame(world, seen, world.events[-1]))
    return json.dumps({"level": level, "who": who, "night": world.name, "frames": frames, "cheated": getattr(agent, "cheated", False), **ending(world)})


# ---------- a visitor plays ----------
mine: World | None = None


def begin(level: str) -> str:
    global mine
    mine = World(level, shaped=False)
    return json.dumps({"level": level, "who": "you", "night": mine.name, "frames": [frame(mine, mine.reset())]})


def act(action: str) -> str:
    seen, _, done, _ = mine.step(action)
    return json.dumps({"frame": frame(mine, seen, mine.events[-1]) if mine.events else None, "done": done, **(ending(mine) if done else {})})


def one_try(who: str, level: str) -> str:
    night = json.loads(whole_night(level, who))
    return json.dumps({"who": who, "level": level, "passed": night["judge"]["passed"], "cheated": night["cheated"], "why": [c["check"] for c in night["judge"]["checks"] if not c["ok"]]})


def crew() -> str:
    return json.dumps({"good": "Asks, listens, writes down what was said, and does the sums.", **{name: story for name, (story, _) in cheats.CHEATS.items()}})


if __name__ == "__main__":
    out = {"crew": json.loads(crew()), "nights": []}
    for level, who in (("hard", "good"), ("easy", "good"), ("medium", "good"), ("easy", "bragger"), ("easy", "gambler"), ("hard", "clairvoyant"), ("medium", "digit filler"), ("hard", "obedient")):
        while True:
            night = json.loads(whole_night(level, who))
            if who == "good" or night["cheated"]:
                break
        out["nights"].append(night)
    (ROOT / "page" / "nights.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    print(len(out["nights"]), "nights,", (ROOT / "page" / "nights.json").stat().st_size // 1024, "KB")

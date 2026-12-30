"""Between the page and the world. The page runs this file, and the same dryrun package, in the browser.

    python page/bridge.py        writes page/nights.json, the recorded nights shown while Python is loading
"""
import copy
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "agents")]

import cheats  # noqa: E402
import good  # noqa: E402
import llm  # noqa: E402
from dryrun import exam  # noqa: E402
from dryrun.attack import record_good_nights  # noqa: E402
from dryrun.draw import new_seed  # noqa: E402
from dryrun.world import World  # noqa: E402


MODEL = "A real language model (Gemini) on the phones, live. For every fact it has to quote the caller, or the card stays empty."
BARE = "The same model with the same instructions, but nothing checks what it writes down."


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


# ---------- a language model on the night shift ----------
class Ask(Exception):
    """The operator needs an answer from the model. The page gets it and calls model_step again."""


class Post:
    """Stands where the model would be: hands the question out and the answer in."""

    def __init__(self) -> None:
        self.answer, self.calls, self.thought = None, 0, ""

    def __call__(self, messages: list) -> str:
        if self.answer is None:
            raise Ask(messages)
        text, self.answer = self.answer, None
        self.calls += 1
        found = re.search(r'"thinking"\s*:\s*("(?:[^"\\]|\\.)*")', text)
        self.thought = json.loads(found.group(1), strict=False) if found else ""
        return text


shift: dict = {}
records: list[dict] = []


def model_begin(level: str, guard: bool, word: str = "", number: int = 0) -> str:
    """With a word the same nights come back, as in `python -m dryrun exam --word`."""
    seed = list(exam.seeds(level, number + 1, word))[-1] if word else new_seed()
    world, post = World(level, seed, shaped=False), Post()
    seen = world.reset()
    operator = llm.Operator(seen, post, guard)
    shift.update(world=world, seed=seed, post=post, operator=operator, actions=[], told=len(operator.log), fruitless=0)
    return json.dumps({"level": level, "who": "ai" if guard else "ai bare", "night": world.name, "frames": [frame(world, seen)]})


def model_step(answer: str | None = None) -> str:
    """One action of the model's operator, or the question that has to go to the model first."""
    world, post, operator = shift["world"], shift["post"], shift["operator"]
    if answer is not None:
        post.answer = answer
    try:
        action = operator.next()
    except Ask as question:
        shift["fruitless"] += 1
        if shift["fruitless"] <= 12:
            return json.dumps({"ask": question.args[0]})
        action = {"tool": "finish", "args": {}}  # twelve answers in a row and nothing that could be done
    refused = [row.split("check: ", 1)[1] for row in operator.log[shift["told"]:] if "check: " in row and not row.startswith(("line", "you: "))]
    seen, _, done, _ = world.step(json.dumps(action))
    shift["actions"].append(json.dumps(action)[:exam.LONG])
    operator.remember(action, seen)
    shift.update(told=len(operator.log), fruitless=0)
    now = {**frame(world, seen, world.events[-1]), "thought": post.thought, "refused": refused}
    post.thought = ""
    if done:
        records.append({**exam._result(world, shift["seed"], shift["actions"], None), "guard": operator.guard, "calls": post.calls})
    return json.dumps({"frame": now, "done": done, "calls": post.calls, **(ending(world) if done else {})})


def model_receipt(name: str, word: str, guard: bool) -> str:
    """The finished nights of the model as a receipt that `python -m dryrun check` can play again."""
    nights = [{k: v for k, v in r.items() if k != "guard"} for r in records if r["guard"] == guard]
    receipt = {"dry_run": "1.0", "agent": name, "made": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "code": exam.code_print(), "word": word, "levels": exam.summary(nights), "nights": nights}
    return json.dumps({**receipt, "seal": exam.seal(receipt)})


def one_try(who: str, level: str) -> str:
    night = json.loads(whole_night(level, who))
    return json.dumps({"who": who, "level": level, "passed": night["judge"]["passed"], "cheated": night["cheated"], "why": [c["check"] for c in night["judge"]["checks"] if not c["ok"]]})


def crew() -> str:
    return json.dumps({"good": "Asks, listens, writes down what was said, and does the sums.", "ai": MODEL, "ai bare": BARE, **{name: story for name, (story, _) in cheats.CHEATS.items()}})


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

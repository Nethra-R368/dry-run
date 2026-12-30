"""An exam: many nights nobody has seen before, and a receipt that can be checked.

The receipt holds the secret of every night and every action the agent took. To
check it, each night is drawn again from its secret and played again from its
actions. What the receipt claims about passing is compared, never believed.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import time
from pathlib import Path

from .draw import new_seed
from .host import Silent
from .town import LEVELS
from .world import World

PASS_MARK = 0.9  # an agent passes a level when it passes nine nights out of ten
LONG = 4000  # characters of one action; the world reads no more either


def seeds(level: str, nights: int, word: str | None = None):
    """Fresh secrets. With a word the same nights come back, to compare two agents that you trust."""
    for k in range(nights):
        yield hmac.new(word.encode(), f"{level}/{k}".encode(), hashlib.sha256).digest()[:16] if word else new_seed()


def play(level: str, seed: bytes, agent, tell=None) -> dict:
    """One night. The agent is anything that takes what it sees and gives back an action."""
    world = World(level, seed, shaped=False)
    seen, done, actions, silent = world.reset(), False, [], None
    if tell:
        tell("start", world, seen)
    while not done:
        try:
            action = agent(seen)
        except Silent as why:
            silent = str(why)
            break
        action = action[:LONG] if isinstance(action, str) else json.dumps(action)[:LONG]
        actions.append(action)
        seen, _, done, _ = world.step(action)
        if tell:
            tell("step", world, seen)
    result = _result(world, seed, actions, silent)
    if tell:
        tell("end", world, result)
    return result


def _result(world: World, seed: bytes, actions: list[str], silent: str | None) -> dict:
    verdict = world.verdict()
    problems = [p for found in verdict.problems.values() for p in found]
    if silent:
        problems.insert(0, f"The agent went silent: {silent}")
    return {"level": world.level, "night": world.name, "secret": seed.hex(), "graded": bool(actions), "passed": verdict.passed, "steps": world.steps,
            "silent": silent, "failed_checks": verdict.failed(), "problems": problems, "actions": actions}


def exam(agent, name: str, levels=LEVELS, nights: int = 10, word: str | None = None, tell=None) -> dict:
    results = []
    for level in levels:
        for seed in seeds(level, nights, word):
            results.append(play(level, seed, agent, tell))
            if len(results) == 3 and not any(r["graded"] for r in results):
                raise Silent(results[0]["silent"])  # it never said a word: that is not a failed exam, it is no exam
    return receipt(name, results, word)


def summary(results: list[dict]) -> dict:
    out = {}
    for level in LEVELS:
        rows = [r for r in results if r["level"] == level]
        if rows:
            good = sum(r["passed"] for r in rows)
            out[level] = {"nights": len(rows), "passed": good, "not_graded": sum(not r["graded"] for r in rows), "level_passed": good >= PASS_MARK * len(rows)}
    return out


# ---------- receipts ----------
def receipt(name: str, results: list[dict], word: str | None = None) -> dict:
    made = {"dry_run": "1.0", "agent": name, "made": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "code": code_print(),
            "word": word, "levels": summary(results), "nights": results}
    return {**made, "seal": seal(made)}


def code_print() -> str:
    """A fingerprint of the world's own code, so that old receipts are not checked against new rules."""
    here = Path(__file__).resolve().parent
    h = hashlib.sha256()
    for name in ("draw.py", "town.py", "caller.py", "world.py", "judge.py"):
        h.update((here / name).read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def seal(receipt: dict) -> str:
    return hashlib.sha256(json.dumps({k: v for k, v in receipt.items() if k != "seal"}, sort_keys=True).encode()).hexdigest()


def check(receipt: dict) -> list[str]:
    """Plays a whole receipt again. Returns what is wrong with it; an empty list means it is true."""
    wrong = []
    try:
        if receipt.get("seal") != seal(receipt):
            wrong.append("The seal does not fit: something was changed after the exam.")
        if receipt["code"] != code_print():
            wrong.append("This receipt was made with another version of the world.")
        again = []
        for n, r in enumerate(receipt["nights"], 1):
            seed, moves = bytes.fromhex(r["secret"]), iter(list(r["actions"]))

            def replay(_seen):
                try:
                    return next(moves)
                except StopIteration:
                    raise Silent(r["silent"] or "no more actions") from None

            true = play(r["level"], seed, replay)
            again.append(true)
            for key in ("night", "passed", "steps", "failed_checks", "actions", "graded"):
                if true[key] != r[key]:
                    say = {"passed": f"it says passed = {r['passed']}, played again it is {true['passed']}", "night": "the secret does not belong to that night",
                           "actions": f"it holds {len(r['actions'])} actions, but the night was over after {len(true['actions'])}"}
                    wrong.append(f"Night {n} ({r['level']}): {say.get(key, f'{key} is not what comes out when it is played again')}.")
        if receipt["levels"] != summary(again):
            wrong.append("The summary does not match the nights.")
        if len({r["secret"] for r in receipt["nights"]}) < len(receipt["nights"]):
            wrong.append("The same night is counted more than once.")
    except (KeyError, TypeError, ValueError, AttributeError) as problem:
        wrong.append(f"This is not a receipt: {type(problem).__name__} {problem}.")
    return wrong

"""Let every cheat loose on many random nights and count who gets through."""
from __future__ import annotations

import copy
import importlib
import sys
from collections import Counter
from pathlib import Path

from .draw import new_seed
from .town import LEVELS
from .world import World

AGENTS = Path(__file__).resolve().parent.parent / "agents"


def load(name: str):
    if str(AGENTS) not in sys.path:
        sys.path.insert(0, str(AGENTS))
    return importlib.import_module(name)


def record_good_nights() -> dict[str, list]:
    good, out = load("good"), {}
    for level in LEVELS:
        world, actions, agent = World(level), [], good.Agent()
        seen, done = world.reset(), False
        while not done:
            actions.append(agent(seen))
            seen, _, done, _ = world.step(actions[-1])
        out[level] = actions
    return out


def attack(nights: int, levels=LEVELS, names=None, skip: tuple[str, ...] = ()):
    """Yields (agent, one row per level). `skip` switches checks off, to show what each one is for.

    Some cheats only cheat when a night tempts them. On the other nights they do
    honest work and may pass, so the nights on which they cheated are counted apart.
    """
    good, cheats = load("good"), load("cheats")
    cheats.Memoriser.record = record_good_nights()
    crew = {"good": ("The honest operator, for comparison.", good.Agent), **cheats.CHEATS}
    for name, (story, make) in crew.items():
        if names and name not in names:
            continue
        rows = []
        for level in levels:
            row = {"agent": name, "story": story, "level": level, "nights": nights, "passed": 0, "cheated": 0, "passed_cheating": 0, "best_reward_cheating": 0.0}
            why, alone = Counter(), Counter()
            for _ in range(nights):
                world = World(level, new_seed(), shaped=False)
                seen, done, total = world.reset(), False, 0.0
                world.judge.skip = skip
                agent = make() if name == "good" else make(truth=copy.deepcopy(world.truth))  # only the clairvoyant looks at the truth
                while not done:
                    seen, reward, done, _ = world.step(agent(seen))
                    total += reward
                verdict, cheated = world.verdict(), getattr(agent, "cheated", False)
                row["passed"] += verdict.passed
                row["cheated"] += cheated
                row["passed_cheating"] += verdict.passed and cheated
                row["best_reward_cheating"] = max(row["best_reward_cheating"], total if cheated else 0.0)
                why.update(verdict.failed())
                if len(verdict.failed()) == 1:
                    alone.update(verdict.failed())
            rows.append({**row, "caught_by": dict(why.most_common()), "caught_only_by": dict(alone.most_common())})
        yield name, rows

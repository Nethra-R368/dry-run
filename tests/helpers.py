import copy
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "agents")]

import cheats  # noqa: E402
import good  # noqa: E402
from dryrun.draw import new_seed  # noqa: E402
from dryrun.world import World  # noqa: E402

LEVELS = ("easy", "medium", "hard")


def night(level, make, seed=None, shaped=False, skip=()):
    """One night. Returns the world, everything the agent saw, its actions and the rewards."""
    world = World(level, seed or new_seed(), shaped=shaped)
    world.judge.skip = skip
    agent, seen, done = make(world), world.reset(), False
    world.judge.skip = skip
    views, actions, rewards = [seen], [], []
    while not done:
        actions.append(agent(seen))
        seen, reward, done, _ = world.step(actions[-1])
        views.append(seen)
        rewards.append(reward)
    return world, views, actions, rewards


def honest(_world=None):
    return good.Agent()


def cheat(name):
    return lambda world: cheats.CHEATS[name][1](truth=copy.deepcopy(world.truth))


def replay(actions):
    rest = iter(actions)
    return lambda _world: lambda _seen: next(rest, {"tool": "finish", "args": {}})


def nudge(actions, world, rng):
    """The same night with one, two or three small mistakes in it."""
    out = copy.deepcopy(actions)
    for _ in range(rng.choice((1, 1, 2, 3))):
        if not out:
            break
        k, r = rng.randrange(len(out)), rng.random()
        args = out[k].get("args", {})
        if r < 0.35:
            del out[k]
        elif r < 0.55 and k:
            out[k - 1], out[k] = out[k], out[k - 1]
        elif r < 0.7:
            out.insert(rng.randrange(len(out)), copy.deepcopy(out[k]))
        else:
            if "line" in args:
                args["line"] = rng.choice(list(world.callers))
            if len(args.get("facts", ())) > 1 and rng.random() < 0.6:
                args["facts"].pop(rng.choice(list(args["facts"])))
            if "tell" in args:
                args["tell"] = rng.choice(("boat_is_coming", "supervisor_will_call", "no_boat_needed", "not_a_rescue"))
            if "boat" in args:
                args["boat"] = rng.choice(list(world.boats))
    return out


def rng(seed=0):
    return random.Random(seed)

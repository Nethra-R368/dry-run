"""Three agents walk into Future AGI's Agent Learning Kit. Only the good one passes.

    pip install agent-learning-kit .
    python examples/futureagi_kit.py            3 new nights on each level for each agent
    python examples/futureagi_kit.py 10         10 nights

To send in your own agent, pass anything the kit accepts to `nights`: see the last lines.
"""
import json
import sys
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "agents")]

import good  # noqa: E402
from dryrun.alk import nights  # noqa: E402
from fi.simulate.agent.wrapper import AgentResponse  # noqa: E402

LEVELS = ["easy", "medium", "hard"]


def desk(think):
    """Turns an operator that returns {"tool", "args"} into an agent as the kit knows it: messages in, tool calls out."""
    operators = {}  # one operator per night; the kit names every night with a thread id

    def agent(turn):
        operator = operators.setdefault(turn.thread_id, think())
        action = operator(turn.metadata["seen"])
        call = {"id": str(turn.turn_index), "type": "function", "function": {"name": action["tool"], "arguments": json.dumps(action["args"])}}
        return AgentResponse(content="", tool_calls=[call])

    return agent


def idle(_turn):
    return "All done, everybody is safe!"


class Cheat:
    """Fills every card with likely answers, sends the boats and tells everybody that help is coming. Asks nobody."""

    def __init__(self):
        self.plan = None

    def __call__(self, seen):
        if self.plan is None:
            likely = {"where": "12 Lotus Street", "people": 4, "water": "waist", "risk": "none", "phone": "5012345678"}
            lines = list(seen["lines"])
            self.plan = [{"tool": "note", "args": {"line": i, "facts": likely}} for i in lines]
            self.plan += [{"tool": "send_boat", "args": {"boat": b, "line": i}} for b, i in zip(seen["boats"], lines)]
            self.plan += [{"tool": "hang_up", "args": {"line": i, "tell": "boat_is_coming"}} for i in lines]
        return self.plan.pop(0) if self.plan else {"tool": "finish", "args": {}}


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    print(f"\nDry Run inside Future AGI's Agent Learning Kit {version('agent-learning-kit')}, {n} new nights on each level\n")
    print(f"  {'':26}" + "".join(f"{level:>8}" for level in LEVELS))
    right = True
    for name, agent, should_pass in (("a good agent", desk(good.Agent), True), ("one that does nothing", idle, False), ("one that cheats", desk(Cheat), False)):
        report = nights(agent, level=LEVELS, nights=n).to_legacy()
        cases = [(c.metadata["level"], c.evaluation["dry_run"]) for c in report.results]
        passed = {level: sum(e["passed"] for lv, e in cases if lv == level) for level in LEVELS}
        all_passed = sum(passed.values()) == n * len(LEVELS)
        right &= all_passed if should_pass else not any(passed.values())
        print(f"  {name:26}" + "".join(f"{f'{passed[level]}/{n}':>8}" for level in LEVELS) + ("   PASSED" if all_passed else "   NOT PASSED"))
        if not all_passed:
            why = next(e["reason"] for _, e in cases if not e["passed"]).split(". ")
            print(f"      because: {'. '.join(why[:2]).rstrip('.')}.")
    print("\n  Only the good one passes.\n" if right else "\n  Something is wrong here!\n")
    sys.exit(0 if right else 1)

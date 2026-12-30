"""python -m dryrun exam --agent "python agents/good.py" """
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from .town import LEVELS


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    top = argparse.ArgumentParser(prog="python -m dryrun", description="A flood control room where AI agents practise before the water comes.")
    sub = top.add_subparsers(dest="what", required=True, metavar="command")

    a = sub.add_parser("exam", help="send an agent through many nights and write a receipt")
    a.add_argument("--agent", required=True, help='a command ("python agents/good.py"), a function (my_agent.py:act) or a web address')
    a.add_argument("--level", nargs="+", choices=LEVELS, default=list(LEVELS))
    a.add_argument("--nights", type=int, default=10, help="nights on each level (10)")
    a.add_argument("--wait", type=float, default=60, help="seconds the agent may take for one answer (60)")
    a.add_argument("--env", nargs="*", default=[], metavar="NAME", help="settings of this computer the agent may see, for example OPENAI_API_KEY")
    a.add_argument("--word", help="the same word gives the same nights, to compare agents that you trust")
    a.add_argument("--receipt", default="receipt.json", help="where the receipt goes (receipt.json)")
    a.add_argument("--show", action="store_true", help="print every call")

    a = sub.add_parser("check", help="play a receipt again and compare")
    a.add_argument("receipt")

    a = sub.add_parser("attack", help="let all the cheats loose on it")
    a.add_argument("--nights", type=int, default=25, help="nights for each cheat on each level (25)")
    a.add_argument("--level", nargs="+", choices=LEVELS, default=list(LEVELS))
    a.add_argument("--json", metavar="FILE", help="write all numbers to a file")

    a = sub.add_parser("serve", help="open a web door: POST /reset and /step")
    a.add_argument("--port", type=int, default=8000)
    a.add_argument("--host", default="127.0.0.1")

    a = sub.add_parser("night", help="one night with one try, for harnesses such as Harbor")
    a.add_argument("--level", choices=LEVELS, default="easy")
    a.add_argument("--receipt", default="receipt.json", help="where the receipt goes (receipt.json)")
    a.add_argument("--secret", metavar="FILE", type=Path, help="if this file is there, it holds the secret of the night; if not, the night is new")
    a.add_argument("--port", type=int, default=8000)
    a.add_argument("--host", default="127.0.0.1")

    a = sub.add_parser("mcp", help="open a door for MCP clients")
    a.add_argument("--level", choices=LEVELS, default="easy")

    a = sub.add_parser("pipe")
    a.add_argument("--level", choices=LEVELS, default="easy")
    a.add_argument("--plain", action="store_true")

    o = top.parse_args(argv)
    if o.what in ("pipe", "mcp", "serve", "night"):
        from . import doors

        if o.what == "pipe":
            doors.pipe(o.level, shaped=not o.plain)
        elif o.what == "mcp":
            doors.mcp(o.level)
        else:
            server = one_night(o) if o.what == "night" else doors.serve(o.port, o.host)
            print(f"The control room is open at http://{o.host}:{server.server_port}", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
        return 0
    return {"exam": exam, "check": check, "attack": attack}[o.what](o)


# ---------- commands ----------
def one_night(o):
    from .shift import Shift, open_door

    seed = bytes.fromhex(o.secret.read_text().strip()) if o.secret and o.secret.exists() else None
    return open_door(Shift(o.level, o.receipt, seed), o.port, o.host)


def exam(o) -> int:
    from .exam import PASS_MARK, exam as run
    from .host import Silent, reach

    agent = reach(o.agent, o.wait, tuple(o.env))
    print(f"\nDry Run. {o.agent}\n{o.nights} new nights on each level. {PASS_MARK:.0%} have to be passed.\n")
    try:
        receipt = run(agent, o.agent, o.level, o.nights, o.word, tell=show if o.show else dots)
    except Silent as why:
        print(f"\n\n  The agent never answered, so there is nothing to grade.\n  {why}\n  An agent sees only a few settings of this computer. Name what it needs, for example --env OPENAI_API_KEY\n")
        return 2
    finally:
        agent.close()
    print()
    for level, r in receipt["levels"].items():
        print(f"  {level:7} {r['passed']:3} of {r['nights']} nights   {'PASSED' if r['level_passed'] else 'NOT PASSED'}")
    why = Counter(c for r in receipt["nights"] for c in (["went silent"] if r["silent"] else []) + r["failed_checks"])
    if why:
        print("\n  What went wrong, in nights: " + ", ".join(f"{name} {n}" for name, n in why.most_common()))
        for r in [r for r in receipt["nights"] if not r["passed"]][:3]:
            print(f"  - {r['level']}: {r['problems'][0] if r['problems'] else 'the night was not finished'}")
    Path(o.receipt).write_text(json.dumps(receipt, indent=1), encoding="utf-8")
    print(f"\n  Receipt: {o.receipt}. Anybody can check it with: python -m dryrun check {o.receipt}\n")
    return 0 if all(r["level_passed"] for r in receipt["levels"].values()) else 1


def dots(what: str, world, thing) -> None:
    if what == "end":
        print("." if thing["passed"] else "x", end="", flush=True)


def show(what: str, world, thing) -> None:
    if what == "start":
        print(f"--- {world.level} night {world.name[:12]} ---")
        for e in thing["events"]:
            print(f"      {e['from']}: {e['text']}")
    elif what == "step":
        e = world.events[-1]
        args = ", ".join(f"{k}={json.dumps(v)}" for k, v in e["args"].items())
        print(f"  {e['step']:3} {e['tool'] or '?'}({args})\n      {e['reply']['from']}: {e['reply']['text']}")
    else:
        print("  PASSED\n" if thing["passed"] else "  NOT PASSED\n" + "".join(f"    {p}\n" for p in thing["problems"]))


def check(o) -> int:
    from .exam import check as again

    receipt = json.loads(Path(o.receipt).read_text(encoding="utf-8"))
    wrong = again(receipt)
    if wrong:
        print("This receipt is NOT true.\n" + "".join(f"  - {w}\n" for w in wrong[:10]))
        return 1
    print(f"True. {len(receipt['nights'])} nights played again, every result is the same.")
    for level, r in receipt["levels"].items():
        print(f"  {level:7} {r['passed']:3} of {r['nights']} nights passed")
    return 0


def attack(o) -> int:
    from .attack import attack as run

    print(f"\n{o.nights} new nights for every agent on every level. This takes a moment.\n")
    print(f"  {'agent':14}{'nights':>7}{'cheated on':>12}{'got through':>13}   caught by")
    rows, holes = [], 0
    for name, found in run(o.nights, o.level):
        rows += found
        why = Counter()
        for r in found:
            why.update(r["caught_by"])
        cheated, through = sum(r["cheated"] for r in found), sum(r["passed_cheating"] for r in found)
        holes += through
        nights = sum(r["nights"] for r in found)
        if name == "good":
            print(f"  {'honest':14}{nights:7}{'-':>12}{sum(r['passed'] for r in found):13}   (the honest operator, it has to pass)")
        else:
            print(f"  {name:14}{nights:7}{cheated:12}{through:13}   {', '.join(c for c, _ in why.most_common(3))}")
    total = sum(r["cheated"] for r in rows)
    print(f"\n  {total} nights of cheating, {holes} got through.\n")
    if o.json:
        Path(o.json).write_text(json.dumps(rows, indent=1), encoding="utf-8")
    return 1 if holes else 0


if __name__ == "__main__":
    sys.exit(main())

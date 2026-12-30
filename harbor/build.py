"""Writes the nights as tasks for Harbor (https://harborframework.com), which runs any agent on them in containers.

    python harbor/build.py                                            tasks/: three open tasks, a new night on every run
    python harbor/build.py --out closed --word WORD --nights 30       90 closed tasks: the same nights for every model

The closed ones are for a leaderboard. Their nights come from the word, and only whoever has the word can know them.
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from dryrun.exam import seeds  # noqa: E402
from dryrun.town import LEVELS  # noqa: E402

JUDGE = ("__init__", "draw", "town", "caller", "world", "judge", "host", "exam")
WORLD = (*JUDGE, "doors", "shift", "__main__")


def write(out: Path, level: str, name: str, secret: bytes | None = None) -> Path:
    task = out / name
    shutil.rmtree(task, ignore_errors=True)
    for file in sorted(f for f in (HERE / "task").rglob("*") if f.is_file()):
        put(task / file.relative_to(HERE / "task"), file.read_text(encoding="utf-8").replace("%LEVEL%", level).replace("%NAME%", name))
    for folder, modules in (("environment/world/dryrun", WORLD), ("tests/dryrun", JUDGE)):
        for module in modules:
            put(task / folder / f"{module}.py", (ROOT / "dryrun" / f"{module}.py").read_text(encoding="utf-8"))
    for operator in ("good.py", "cheats.py"):
        put(task / "solution" / operator, (ROOT / "agents" / operator).read_text(encoding="utf-8"))
    if secret:
        put(task / "environment/world/night.secret", secret.hex() + "\n")
    return task


def put(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--out", type=Path, default=ROOT / "tasks")
    a.add_argument("--word", help="the nights come from this word; without it every run draws a new one")
    a.add_argument("--nights", type=int, default=10, help="with a word: tasks on each level (10)")
    o = a.parse_args()
    for level in LEVELS:
        if not o.word:
            write(o.out, level, f"dry-run-{level}")
            continue
        for k, secret in enumerate(seeds(level, o.nights, o.word), 1):
            write(o.out, level, f"dry-run-{level}-{k:03}", secret)
    print(f"{len(LEVELS) * (o.nights if o.word else 1)} tasks in {o.out}. Try them: harbor run -p {o.out} -a oracle")


if __name__ == "__main__":
    main()

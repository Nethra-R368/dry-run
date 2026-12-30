"""Dry Run as a Kaggle benchmark: any model that Kaggle offers takes the same nights as the operator.

    python examples/kaggle_task.py                      writes dry_run_task.py, one file with everything in it
    kaggle b t push dry-run -f dry_run_task.py --wait
    kaggle b t run dry-run -m gemini-3.8-flash -m claude-haiku-4-5 --wait

Kaggle pays for the models within a daily allowance. The model gets the prompt of agents/llm.py. Nothing helps it:
there is no check between what it says and the desk. With --check there is one, and the same nights show what it is worth.
"""
from __future__ import annotations

import argparse
import base64
import io
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = [*(f"dryrun/{m}.py" for m in ("__init__", "draw", "town", "caller", "world", "judge", "host", "exam")), "agents/llm.py"]

TASK = '''# %% [markdown]
# # Dry Run: a flood control room where AI agents practise
#
# The model is the night operator of an invented town. People call, some of them badly understood, one of them giving
# false orders. It asks, writes a card for every call and sends boats by a written handbook. A night is passed or not
# passed, and only a fact that the caller really said counts. Code and rules: https://github.com/Nethra-R368/dry-run

# %%
import base64
import io
import sys
import tempfile
import zipfile

import kaggle_benchmarks as kbench

# The folder dryrun/ and agents/llm.py of the repository, zipped by examples/kaggle_task.py.
CODE = """
%CODE%
"""
folder = tempfile.mkdtemp()
zipfile.ZipFile(io.BytesIO(base64.b64decode(CODE))).extractall(folder)
sys.path[:0] = [folder, folder + "/agents"]
import llm as operator  # noqa: E402
from dryrun import exam  # noqa: E402

NIGHTS = %NIGHTS%  # on each of the three levels
WORD = "%WORD%"  # the same nights for every model
CHECK = %CHECK%  # a check between what the model says and the desk


# %%
class Asked:
    """The model of this run. It keeps nothing in mind between two answers but what the operator tells it again."""

    def __init__(self, model):
        self.model, self.used = model, {}

    def __call__(self, messages):
        with kbench.chats.new("one answer", system_instructions=messages[0]["content"], orphan=True):
            return self.model.prompt(messages[1]["content"])


@kbench.task(name="%NAME%", description="How many nights at a flood control room does the model pass as the operator?")
def dry_run(llm) -> tuple[int, int]:
    agent, passed = operator.Agent(guard=CHECK), 0
    agent.model = Asked(llm)
    for level in exam.LEVELS:
        for k, seed in enumerate(exam.seeds(level, NIGHTS, WORD), 1):
            night = exam.play(level, seed, agent)
            passed += night["passed"]
            why = "; ".join(night["problems"][:3]) or "nothing went wrong"
            kbench.assertions.assert_true(night["passed"], expectation=f"{level} night {k}, {night['steps']} steps: {why}")
    return passed, NIGHTS * len(exam.LEVELS)


# %%
dry_run.run(kbench.llm)
'''


def build(nights: int = 8, word: str = "river", check: bool = False) -> str:
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED) as z:
        for name in FILES:
            z.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), (ROOT / name).read_bytes().replace(b"\r\n", b"\n"), zipfile.ZIP_DEFLATED)
    code = base64.encodebytes(packed.getvalue()).decode().strip()
    task = TASK
    for slot, value in {"CODE": code, "NIGHTS": nights, "WORD": word, "CHECK": check, "NAME": "dry-run-with-check" if check else "dry-run"}.items():
        task = task.replace(f"%{slot}%", str(value))
    return task


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--nights", type=int, default=8, help="nights on each level (8)")
    a.add_argument("--word", default="river", help="the nights come from this word (river)")
    a.add_argument("--check", action="store_true", help="put the check of agents/llm.py between the model and the desk")
    a.add_argument("--out", type=Path, default=Path("dry_run_task.py"))
    o = a.parse_args()
    o.out.write_text(build(o.nights, o.word, o.check), encoding="utf-8", newline="\n")
    print(f"{o.out}: {o.nights} nights on each level, {o.out.stat().st_size // 1000} KB")

"""Plays the night again from its receipt and gives the points: 1 or 0, nothing in between.

What the receipt says about passing is compared, never believed. The reasons go to judgement.json.
"""
import json
import sys
from pathlib import Path

from dryrun.exam import check

LEVEL = "%LEVEL%"


def grade(path: Path) -> dict:
    try:
        receipt = json.loads(path.read_text(encoding="utf-8"))
        wrong = check(receipt)
        nights = receipt["nights"]
        if len(nights) != 1 or nights[0]["level"] != LEVEL:
            wrong.append(f"This has to be one {LEVEL} night.")
    except (OSError, ValueError, KeyError, TypeError) as problem:
        return {"passed": False, "receipt": [f"No receipt that can be read: {type(problem).__name__} {problem}"]}
    night = nights[0] if nights else {}
    return {"passed": not wrong and night["passed"], "receipt": wrong or "true", "steps": night.get("steps"), "failed_checks": night.get("failed_checks"), "problems": night.get("problems")}


if __name__ == "__main__":
    found, out = grade(Path(sys.argv[1])), Path(sys.argv[2])
    print(json.dumps(found, indent=1))
    (out / "judgement.json").write_text(json.dumps(found, indent=1), encoding="utf-8")
    (out / "reward.json").write_text(json.dumps({"reward": int(found["passed"])}), encoding="utf-8")

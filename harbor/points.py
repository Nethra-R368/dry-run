"""Reads the points of finished Harbor runs:  python harbor/points.py jobs honest=1 idle=0 cheat=0"""
import json
import sys
from pathlib import Path

bad = False
for job, wanted in (word.split("=") for word in sys.argv[2:]):
    trials = sorted((Path(sys.argv[1]) / job).glob("*/verifier/reward.json"))
    for file in trials:
        points, why = json.loads(file.read_text())["reward"], json.loads(file.with_name("judgement.json").read_text())
        bad |= points != int(wanted) or why["receipt"] != "true"
        print(f"{job:8} {file.parts[-3]:32} {points}   {', '.join(why['failed_checks'] or []) or 'nothing wrong'}")
    bad |= len(trials) != 3
    print(f"{job:8} {len(trials)} of 3 tasks were judged\n")
sys.exit(bad)

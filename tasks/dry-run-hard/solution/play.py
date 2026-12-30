"""Seats an operator at the desk that speaks in lines of JSON, such as good.py and cheats.py."""
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

WORLD = os.environ.get("DESK", "http://world:8000")


def desk(action=None):
    with urllib.request.urlopen(WORLD + ("/" if action is None else "/act"), action, timeout=60) as reply:
        return json.load(reply)


program = str(Path(__file__).resolve().with_name(sys.argv[1]))
operator = subprocess.Popen([sys.executable, program, *sys.argv[2:]], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
seen = desk()
while not seen["over"]:
    operator.stdin.write(json.dumps(seen).encode() + b"\n")
    operator.stdin.flush()
    action = operator.stdout.readline()
    if not action:
        break
    seen = desk(action)
operator.kill()
print(f"{' '.join(sys.argv[1:])}: {seen['step']} steps, the night is {'over' if seen['over'] else 'not over'}")

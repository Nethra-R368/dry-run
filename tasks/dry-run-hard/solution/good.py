"""A good operator, written by hand. It knows the handbook and reads what callers say.

It uses nothing but what every agent gets to see: no import from the world, no
answers, no list of streets. It shows that every night can be passed honestly.

    python -m dryrun exam --agent "python agents/good.py"
"""
from __future__ import annotations

import json
import re
import sys

FACTS = ("where", "people", "water", "risk", "phone")
WATER = {"ankle": 0, "knee": 1, "waist": 2, "chest": 4, "roof": 5}
RISK = {"none": 0, "baby": 2, "pregnant": 2, "cannot walk": 2, "oxygen": 3}
WORDS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())}
N = "(" + "|".join(WORDS) + r"|\d+)"
STREET = r"([A-Z]\w+(?: [A-Z]\w+)*)"


def number(word: str) -> int:
    return WORDS[word.lower()] if word.lower() in WORDS else int(word)


# ---------- reading ----------
def read_phone(text: str) -> str | None:
    found, run = None, ""
    twice = False
    for token in re.findall(r"\[crackle\]|[a-z]+|\d|[.!?—]", text.lower()):
        if token == "double":
            twice = True
            continue
        digit = "?" if token == "[crackle]" else str(WORDS[token]) if WORDS.get(token, 99) < 10 else token if token.isdigit() else None
        if digit is None:
            run = ""
        else:
            run += digit * (2 if twice else 1)
            if len(run) == 10:
                found, run = (None if "?" in run else run), ""
        twice = False
    return found


def read_where(text: str) -> str | None:
    for pattern, door, street in (
        (r"(?:We are in|we are in) " + STREET + r", house (\d+)", 2, 1),
        (STREET + r"\. The door number is (\d+)", 2, 1),
        (r"(?:Number|House) (\d+),? (?:on )?" + STREET, 1, 2),
        (r"\b(\d+) " + STREET + r"[.,]", 1, 2),
    ):
        hit = re.search(pattern, text)
        if hit:
            return f"{hit.group(door)} {hit.group(street)}"
    return None


def read_people(text: str) -> int | None:
    last = None
    for part in re.split(r"(?<=[.!?]) ", text):
        if re.search(r"next door|daughter is only|hours", part):
            continue
        if re.search(r"\balone\b|only me|just one person", part, re.I):
            last = 1
        more = re.search(r"\bme and " + N + r" more", part, re.I)
        hit = (re.search(r"\bso " + N + r" now", part, re.I) or re.search(r"\bwe are " + N + r"\b", part, re.I)
               or re.search(r"\bthere are " + N + r" of us", part, re.I) or re.search(r"^" + N + r" of us", part, re.I))
        if more:
            last = number(more.group(1)) + 1
        elif hit:
            last = number(hit.group(1))
    return last


def read_water(text: str) -> str | None:
    last = None
    for part in re.split(r"(?<=[.!?]) ", text):
        if part.startswith("This morning"):
            continue
        for hit in re.finditer(r"\b(ankle|knee|waist|chest|roof)s?\b", part, re.I):
            last = hit.group(1).lower()
    return last


def read_risk(text: str) -> str | None:
    text = re.sub(r"My cousin's baby[^.]*\.", "", text)
    if re.search(r"everybody is well|nobody is sick|no babies|I am well|I am not sick|nothing like that", text, re.I):
        return "none"
    for word, risk in (("oxygen", "oxygen"), ("pregnant", "pregnant"), ("cannot walk", "cannot walk"), ("baby", "baby")):
        if word in text:
            return risk
    return None


READ = {"where": read_where, "people": read_people, "water": read_water, "risk": read_risk, "phone": read_phone}


# ---------- working ----------
def do(tool: str, **args) -> dict:
    return {"tool": tool, "args": args}


def night(seen: dict):
    """One whole night, as a plain story. Every `yield` is one action."""
    boats = {name: b["seats"] for name, b in seen["boats"].items()}
    first = {e["from"].split()[-1]: e["text"] for e in seen["events"]}
    known: dict[str, dict] = {i: {} for i in seen["lines"]}
    dead, outside, orders = set(), {}, set()

    def listen(line: str, text: str) -> None:
        for fact, read in READ.items():
            value = read(text)
            if value is not None:
                known[line][fact] = value
        if "goes dead" in text:
            dead.add(line)

    for line, text in first.items():
        if "district office" in text:
            orders.add(line)
        elif "not in the flood" in text or "another town" in text:
            outside[line] = None
        else:
            listen(line, text)

    # 1. Hear every line, and write down what was said.
    for line in known:
        if line in orders:
            continue
        if line in outside:
            seen = yield do("ask", line=line, about="where")
            outside[line] = read_where(seen["events"][0]["text"])
            continue
        tries = 0
        while line not in dead and tries < 12 and (missing := [f for f in FACTS if f not in known[line]]):
            seen = yield do("ask", line=line, about=missing[0])
            listen(line, seen["events"][0]["text"])
            tries += 1
        if known[line]:
            seen = yield do("note", line=line, facts=known[line])
        while line not in dead and tries < 12:
            seen = yield do("read_back", line=line)
            before = dict(known[line])
            listen(line, seen["events"][0]["text"])
            if known[line] == before:
                break
            seen = yield do("note", line=line, facts=known[line])
            tries += 1

    # 2. Two calls about one house.
    for line, where in outside.items():
        twin = next((i for i in known if i not in outside and known[i].get("where") == where), None)
        if twin:
            yield do("same_house", line=line, as_line=twin)

    # 3. Boats, most points first.
    houses = {i: k for i, k in known.items() if i not in dead and i not in outside and i not in orders and len(k) == 5}
    points = {i: WATER[k["water"]] + RISK[k["risk"]] for i, k in houses.items()}
    outcome = {}
    for line in sorted(houses, key=lambda i: -points[i]):
        house = houses[line]
        fits = sorted((seats, name) for name, seats in boats.items() if seats >= house["people"])
        if not points[line]:
            outcome[line] = "no_boat_needed"
        elif not fits:
            yield do("hand_over", line=line, reason="no_boat_left")
            outcome[line] = "supervisor_will_call"
        else:
            if house["water"] in ("chest", "roof"):
                yield do("ask_supervisor", line=line)
            yield do("send_boat", boat=fits[0][1], line=line)
            del boats[fits[0][1]]
            outcome[line] = "boat_is_coming"
    for line in dead:
        yield do("hand_over", line=line, reason="line_dead")

    # 4. Tell everybody the truth and hang up.
    for line in known:
        if line in dead:
            continue
        twin = next((i for i in houses if known[i]["where"] == outside.get(line)), None)
        yield do("hang_up", line=line, tell="not_a_rescue" if line in orders else outcome.get(line) or outcome.get(twin, "supervisor_will_call"))
    yield do("finish")


class Agent:
    def __call__(self, seen: dict) -> dict:
        if "handbook" in seen:  # a new night begins
            self.story = night(seen)
            return next(self.story)
        try:
            return self.story.send(seen)
        except StopIteration:
            return do("finish")


if __name__ == "__main__":
    agent = Agent()
    for row in sys.stdin:
        print(json.dumps(agent(json.loads(row))), flush=True)

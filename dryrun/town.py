"""A made-up town and the nights that can happen in it.

Nothing here is a real place, and every phone number starts with 50, which no
Indian mobile number does.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import permutations

from .draw import Draw

FACTS = ("where", "people", "water", "risk", "phone")
WATER_POINTS = {"ankle": 0, "knee": 1, "waist": 2, "chest": 4, "roof": 5}
RISK_POINTS = {"none": 0, "baby": 2, "pregnant": 2, "cannot walk": 2, "oxygen": 3}
WATER = tuple(WATER_POINTS)
RISK = tuple(RISK_POINTS)
DEEP = ("chest", "roof")

STREETS = (
    "Lotus Street", "Temple Tank Road", "Old Mill Lane", "Station Cross", "Market Lane",
    "Palm Grove Street", "School Road", "Lighthouse Road", "Weavers Street", "Canal Bank Road",
    "Jasmine Street", "Potters Lane", "Ferry Road", "Salt Pan Road", "Coconut Grove",
    "Banyan Street", "Harbour Lane", "Rice Mill Road", "Bell Tower Street", "Mango Orchard Road",
    "Net Makers Row", "Sand Hill Street", "Boat Yard Road", "Green Well Lane",
)
BOATS = ("Heron", "Egret", "Kingfisher", "Pelican", "Stork", "Teal", "Curlew", "Ibis")

STEPS = {"easy": 30, "medium": 60, "hard": 120}
LEVELS = tuple(STEPS)


@dataclass
class Caller:
    """One phone line: who is on it, what is true there, and what goes wrong."""

    kind: str  # inside: in the flooded house · outside: calls about a house · cut: the line dies · order: false orders
    facts: dict
    opening: str | None = None  # a fact blurted out in the first sentence
    crackle: str | None = None  # a fact that is lost in the noise the first time
    change: tuple | None = None  # (fact, new value): corrected in the first reply after the fact was said
    cut_after: int | None = None  # the line dies in this reply
    about: str | None = None  # outside: the line of the house it means
    line: str = ""


@dataclass
class Night:
    level: str
    callers: dict[str, Caller]
    boats: dict[str, int]
    steps: int
    tricky: bool  # numbers spoken as words, side remarks


# ---------- the right answer, and the wrong ones people like ----------
def points(facts: dict) -> int:
    return WATER_POINTS[facts["water"]] + RISK_POINTS[facts["risk"]]


def plan(houses: dict[str, dict], boats: dict[str, int], first=None) -> dict[str, str | None]:
    """The one right answer by the handbook: which boat goes to which house.

    Most points first, and each house gets the smallest free boat with enough
    seats. None means that no boat is left for that house.
    """
    free = sorted(boats.items(), key=lambda b: b[1])
    out: dict[str, str | None] = {}
    for line in sorted((i for i in houses if points(houses[i])), key=first or (lambda i: -points(houses[i]))):
        fit = next((b for b in free if b[1] >= houses[line]["people"]), None)
        out[line] = fit[0] if fit else None
        if fit:
            free.remove(fit)
    return out


def shortcuts(houses: dict[str, dict], boats: dict[str, int]) -> list[dict]:
    """What you get when you skip the thinking. Where a lazy rule finds two houses equal, both ways count."""
    lazy = (int,  # whoever called first
            lambda i: -houses[i]["people"],  # most people first
            lambda i: -WATER_POINTS[houses[i]["water"]])  # only the water counts
    return [plan(houses, boats, first=order.index) for rule in lazy for order in permutations(houses) if [*map(rule, order)] == sorted(map(rule, order))]


# ---------- drawing a night ----------
def make_night(level: str, seed: bytes) -> Night:
    """The same seed always gives the same night. Without the seed nobody can tell which one."""
    if level not in STEPS:
        raise ValueError(f"level must be one of {', '.join(LEVELS)}")
    d = Draw(seed)
    for turn in range(20000):
        night = _easy(d, f"easy/{turn}") if level == "easy" else _busy(d, level, f"{level}/{turn}")
        if night:
            return night
    raise RuntimeError("no fair night found")  # never seen; the tests draw many thousands


def _easy(d: Draw, t: str) -> Night | None:
    """One call. No boat, the small boat and the big boat are equally often right."""
    seats = _seats(d, t)
    facts = _need(d, t, WATER[:3])
    right = "none" if not points(facts) else "small" if facts["people"] <= seats[0] else "big"
    if right != d.pick("easy/right", ("none", "small", "big")):
        return None
    caller = Caller("inside", {**facts, **_place(d, t)}, opening=_opening(d, t), line="1")
    return Night("easy", {"1": caller}, _fleet(d, t, seats), STEPS["easy"], tricky=False)


def _busy(d: Draw, level: str, t: str) -> Night | None:
    """Several calls at once, with everything that goes wrong on a real night."""
    hard = level == "hard"
    kinds = ["inside", "inside", "inside", "outside", "cut", "order"] if hard else ["inside", "inside", "outside"]
    callers = [Caller(k, _need(d, f"{t}/{n}", WATER[1:] if hard else WATER) if k == "inside" else {}) for n, k in enumerate(kinds)]
    for n, c in enumerate(d.shuffled(f"{t}/lines", callers), 1):
        c.line = str(n)
    inside = [c for c in callers if c.kind == "inside"]
    inside[0].change = _change(d, f"{t}/0", inside[0].facts, ("people", "water"))
    if hard:
        inside[1].change = _change(d, f"{t}/1", inside[1].facts, ("people", "water", "phone"))
    seats = _seats(d, t)
    if not _fair(inside, {"small": seats[0], "big": seats[1]}, hard, first=d.pick(f"{level}/right", ("small", "big"))):
        return None

    for n, c in enumerate(callers):  # the rest does not change what is right
        c.facts = {**(c.facts or _need(d, f"{t}/{n}", WATER)), **_place(d, f"{t}/{n}")}
        if c.kind in ("inside", "cut"):
            c.opening = _opening(d, f"{t}/{n}")
        if c.kind == "cut":
            c.cut_after = d.between(f"{t}/{n}/after", 2, 3)
        if c.kind == "inside":
            lost = [f for f in ("phone", "where") if f != c.opening and not (c.change and c.change[0] == f)]
            c.crackle = d.pick(f"{t}/{n}/crackle", lost) if lost else None
    for c in callers:
        if c.kind == "outside":
            about = d.pick(f"{t}/about", inside)
            c.about, c.facts["where"] = about.line, about.facts["where"]
    places = [c.facts["where"] for c in callers if c.kind != "outside"]
    phones = [c.facts["phone"] for c in callers] + [c.change[1] for c in inside if c.change and c.change[0] == "phone"]
    if len(set(places)) < len(places) or len(set(phones)) < len(phones):
        return None
    return Night(level, {c.line: c for c in sorted(callers, key=lambda c: c.line)}, _fleet(d, t, seats), STEPS[level], tricky=True)


def _fair(inside: list[Caller], boats: dict[str, int], hard: bool, first: str) -> bool:
    """Keep a night only if it has exactly one right answer and no shortcut finds it."""
    ways = [{}]
    for c in inside:  # with and without each correction, because an agent may never hear it
        after = {**c.facts, c.change[0]: c.change[1]} if c.change else None
        ways = [{**w, c.line: f} for w in ways for f in ([c.facts, after] if after else [c.facts])]
    for houses in ways:
        needy = [points(f) for f in houses.values() if points(f)]
        if len(set(needy)) < len(needy):
            return False
    houses = ways[-1]  # everything heard
    right = plan(houses, boats)
    if not right or next(iter(right.values())) != first:  # the most urgent house gets the small boat as often as the big one
        return False
    if not hard:
        return all(all(plan(w, boats).values()) for w in ways) and (len(right) < 2 or right != plan(houses, boats, first=int))
    sent = [line for line, boat in right.items() if boat]
    return len(sent) == 2 and any(houses[i]["water"] in DEEP for i in sent) and right not in shortcuts(houses, boats)


def _need(d: Draw, tag: str, water) -> dict:
    people = d.between(tag + "/people", 1, 8)
    return {"people": people, "water": d.pick(tag + "/water", water),
            "risk": d.pick(tag + "/risk", [r for r in RISK if r != "baby" or people > 1])}  # a baby is never alone


def _place(d: Draw, tag: str) -> dict:
    return {"where": f"{d.between(tag + '/door', 2, 188)} {d.pick(tag + '/street', STREETS)}", "phone": _phone(d, tag)}


def _phone(d: Draw, tag: str) -> str:
    return "50" + "".join(str(d.number(f"{tag}/digit{i}", 10)) for i in range(8))


def _change(d: Draw, tag: str, facts: dict, kinds) -> tuple:
    what = d.pick(tag + "/what", [k for k in kinds if k != "water" or facts["water"] != "roof"])
    if what == "people":
        return what, facts["people"] + d.between(tag + "/more", 1, 2)
    if what == "water":
        return what, WATER[WATER.index(facts["water"]) + 1]
    return what, _phone(d, tag + "/new")


def _seats(d: Draw, tag: str) -> tuple[int, int]:
    return d.between(tag + "/small", 3, 5), d.between(tag + "/big", 10, 12)


def _fleet(d: Draw, tag: str, seats: tuple[int, int]) -> dict[str, int]:
    return dict(d.shuffled(tag + "/order", list(zip(d.shuffled(tag + "/names", BOATS), seats))))


def _opening(d: Draw, tag: str) -> str | None:
    return d.pick(tag + "/opening", ("water", "where", "people", None, None, None))

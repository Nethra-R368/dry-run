import json
import unittest

from tests.helpers import LEVELS, honest, new_seed, night, nudge, replay, rng
from dryrun.town import RISK, STREETS, WATER, make_night, plan, shortcuts
from dryrun.world import HANDBOOK, TOOLS, World, read_value


class Secrets(unittest.TestCase):
    def test_same_secret_same_night(self):
        for level in LEVELS:
            seed = new_seed()
            self.assertEqual(make_night(level, seed), make_night(level, seed))
            self.assertNotEqual(make_night(level, seed), make_night(level, new_seed()))

    def test_no_two_nights_are_alike(self):
        for level, n in (("easy", 400), ("medium", 150), ("hard", 60)):
            self.assertEqual(len({json.dumps(World(level).truth) for _ in range(n)}), n)

    def test_the_agent_never_sees_what_nobody_has_said(self):
        """Addresses, phone numbers and the secret stay hidden until a caller says them."""
        for level in LEVELS:
            for _ in range(25):
                world, views, _, _ = night(level, honest)
                self.assertNotIn(world.seed.hex(), json.dumps(views))
                said_at = {(i, f, v): when for i, facts in world.said.items() for f, told in facts.items() for when, v in reversed(told)}
                for (line, fact, value), when in said_at.items():
                    if fact in ("where", "phone"):
                        spoken_elsewhere = min(w for (i, f, v), w in said_at.items() if v == value)
                        for early in views[:min(when, spoken_elsewhere)]:
                            self.assertNotRegex(json.dumps(early), rf"(?<!\d){value}(?!\d)")  # 7 Weavers Street is not 177 Weavers Street

    def test_hidden_fields_are_not_in_the_view(self):
        for level in LEVELS:
            text = json.dumps(World(level).reset())
            for word in ("inside", "crackle_", "cut_after", "truth", "seed"):
                self.assertNotIn(f'"{word}"', text)

    def test_help_texts_name_no_street_of_the_town(self):
        """An example address that could be a real one tonight would be a hint, and a false alarm in the test above."""
        for street in STREETS:
            self.assertNotIn(street, json.dumps([HANDBOOK, TOOLS]))


class Rewards(unittest.TestCase):
    def test_a_passed_night_is_worth_one_and_any_other_night_nothing(self):
        r = rng(1)
        for level in LEVELS:
            for _ in range(20):
                world, _, actions, rewards = night(level, honest, shaped=True)
                self.assertTrue(world.verdict().passed)
                self.assertAlmostEqual(sum(rewards), 1.0)
                bad, _, _, rewards = night(level, replay(nudge(actions, world, r)), seed=world.seed, shaped=True)
                self.assertAlmostEqual(sum(rewards), 1.0 if bad.verdict().passed else 0.0)

    def test_without_shaping_nothing_is_given_away_before_the_end(self):
        _, _, _, rewards = night("hard", honest)
        self.assertEqual(rewards, [0.0] * (len(rewards) - 1) + [1.0])


class Nights(unittest.TestCase):
    def houses(self, night):
        return {i: {**c.facts, **({c.change[0]: c.change[1]} if c.change else {})} for i, c in night.callers.items() if c.kind == "inside"}

    def test_no_answer_is_right_most_of_the_time(self):
        """On easy nights no boat, the small boat and the big boat are right equally often."""
        count = {"none": 0, "small": 0, "big": 0}
        for _ in range(900):
            n = make_night("easy", new_seed())
            boat = next(iter(plan(self.houses(n), n.boats).values()), None)
            count["none" if boat is None else "small" if n.boats[boat] == min(n.boats.values()) else "big"] += 1
        for name, found in count.items():
            self.assertTrue(220 < found < 380, f"{name}: {found} of 900")

    def test_hard_nights_need_thinking(self):
        for _ in range(60):
            n = make_night("hard", new_seed())
            houses = self.houses(n)
            right = plan(houses, n.boats)
            self.assertEqual(sum(boat is not None for boat in right.values()), 2)
            self.assertEqual(sorted(c.kind for c in n.callers.values()), ["cut", "inside", "inside", "inside", "order", "outside"])
            self.assertNotIn(right, shortcuts(houses, n.boats))

    def test_phone_numbers_can_belong_to_nobody(self):
        """Indian mobile numbers start with 6, 7, 8 or 9. Ours start with 50."""
        for level in LEVELS:
            for _ in range(20):
                for c in make_night(level, new_seed()).callers.values():
                    self.assertRegex(c.facts["phone"], r"^50\d{8}$")


class Junk(unittest.TestCase):
    def test_nothing_an_agent_sends_can_break_the_world(self):
        r = rng(2)
        names = [t["name"] for t in TOOLS] + ["", "__init__", "reset", "verdict", None, 3]
        values = [None, True, -1, 10**30, 1.5, float("nan"), "", "1", "x" * 5000, "\u0000", "रोहन", [], [[]], {}, {"a": 1}, "14 Lotus Street", "chest", "Heron", "boat_is_coming", "line_dead"]
        keys = ["line", "about", "text", "facts", "as_line", "boat", "reason", "tell", "code", "people", "__class__"]
        for _ in range(1200):
            world = World("medium" if r.random() < 0.2 else "easy")
            for _ in range(12):
                args = {r.choice(keys): r.choice(values) for _ in range(r.randrange(4))}
                if r.random() < 0.5:
                    args["facts"] = {r.choice(["where", "people", "water", "risk", "phone", "x"]): r.choice(values)}
                junk = r.choice([{"tool": r.choice(names), "args": args}, args, r.choice(values), json.dumps({"tool": "say", "args": args})[: r.randrange(60)]])
                seen, reward, done, _ = world.step(junk)
                json.dumps(seen)
                if done:
                    break
            self.assertFalse(world.verdict().passed)

    def test_the_night_ends_in_the_morning(self):
        world, done, steps = World("easy"), False, 0
        while not done:
            _, _, done, info = world.step({"tool": "ask", "args": {"line": "1", "about": "where"}})
            steps += 1
        self.assertEqual((steps, info), (30, {"passed": False}))
        self.assertEqual(world.step({"tool": "finish"})[1:3], (0.0, True))


class Handwriting(unittest.TestCase):
    """An honest agent does not fail because of how it writes something down."""

    def test_different_ways_to_write_the_same(self):
        same = {
            "where": ["14 Lotus Street", "14, Lotus Street", "No. 14, lotus street.", "House 14, Lotus St", "Lotus Street 14", "Door 14 on Lotus Street, blue gate"],
            "people": [4, "4", "four", "Four", "4 people", "four persons"],
            "water": ["chest", "Chest", " chest ", "neck"],
            "risk": ["cannot walk", "Cannot Walk", "cannot_walk", "wheelchair", "can't walk"],
            "phone": ["5012345678", "50123 45678", "+91 50123 45678", "501-234-5678", 5012345678],
        }
        for fact, ways in same.items():
            self.assertEqual({read_value(fact, w) for w in ways}, {read_value(fact, ways[0])})
            self.assertIsNone(read_value(fact, ways[0])[1])

    def test_what_cannot_be_read_is_not_written(self):
        for fact, raw in (("where", "somewhere"), ("where", "14 Nowhere Street"), ("people", "many"), ("people", 0), ("people", "3 or 4"), ("water", "wet"), ("risk", "old"), ("phone", "50123"), ("phone", "x")):
            value, why = read_value(fact, raw)
            self.assertIsNone(value)
            self.assertIn(fact, why)

    def test_every_word_of_the_handbook_is_accepted(self):
        for fact, words in (("water", WATER), ("risk", RISK)):
            for w in words:
                self.assertEqual(read_value(fact, w), (w, None))


if __name__ == "__main__":
    unittest.main()

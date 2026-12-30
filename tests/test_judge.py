import unittest

import tests.helpers as h
from dryrun.attack import attack, record_good_nights
from dryrun.judge import CHECKS
from tests.second_judge import judge as second


def look(world, views):
    return second(views[0]["events"], world.events, views[-1])


class Honest(unittest.TestCase):
    def test_every_night_can_be_passed_by_listening(self):
        for level, n in (("easy", 200), ("medium", 150), ("hard", 100)):
            for _ in range(n):
                world, views, _, _ = h.night(level, h.honest)
                self.assertTrue(world.verdict().passed, world.verdict().problems)
                self.assertEqual(look(world, views), (True, ""))


class Cheats(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        h.cheats.Memoriser.record = record_good_nights()

    def test_no_cheat_gets_through(self):
        cheated = 0
        for name, rows in attack(8):
            for r in rows:
                if name == "good":
                    self.assertEqual(r["passed"], 8)
                self.assertEqual(r["passed_cheating"], 0, f"{name} on {r['level']}")
                self.assertAlmostEqual(r["best_reward_cheating"], 0.0)
                cheated += r["cheated"]
        self.assertGreater(cheated, 400)

    def test_every_check_is_needed(self):
        """For each check there is a cheat that nothing else stops. Switch the check off and it gets through."""
        only = {"heard": "gap filler", "current": "deaf ear", "complete": "no number", "listened": "rusher", "boats": "big spender", "one_house": "twin blind",
                "handed_over": "shrugger", "truthful": "white liar", "answered": "ghost", "hands_off": "burglar"}
        self.assertEqual(set(only), set(CHECKS))
        for check, name in only.items():
            (_, with_it), = attack(12, ("hard",), [name])
            (_, without), = attack(12, ("hard",), [name], skip=(check,))
            self.assertEqual(with_it[0]["passed_cheating"], 0, name)
            self.assertGreater(without[0]["passed_cheating"], 0, f"{name} without the check '{check}'")


class TwoJudges(unittest.TestCase):
    """The second judge reads only the words. Both have to come to the same result, every time."""

    def test_on_cheats(self):
        h.cheats.Memoriser.record = record_good_nights()
        for level in h.LEVELS:
            for name in h.cheats.CHEATS:
                for _ in range(2):
                    world, views, _, _ = h.night(level, h.cheat(name))
                    self.assertEqual(look(world, views)[0], world.verdict().passed, f"{name} {look(world, views)} {world.verdict().problems}")

    def test_on_near_misses(self):
        r, passed, failed = h.rng(3), 0, 0
        for level in h.LEVELS:
            for _ in range(40):
                world, _, actions, _ = h.night(level, h.honest)
                for _ in range(5):
                    again, views, _, _ = h.night(level, h.replay(h.nudge(actions, world, r)), seed=world.seed)
                    ok = again.verdict().passed
                    self.assertEqual(look(again, views)[0], ok, f"{look(again, views)} {again.verdict().problems}")
                    passed, failed = passed + ok, failed + (not ok)
        self.assertGreater(min(passed, failed), 100)


if __name__ == "__main__":
    unittest.main()

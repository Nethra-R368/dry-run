"""The Python side of the web page, played on the command line."""
import json
import sys
import unittest

from tests.helpers import LEVELS
from tests.test_llm_agent import PretendModel
from dryrun import exam

sys.path.insert(0, "page")
import bridge  # noqa: E402


def shift(level, guard, number, makes_up):
    """What the page does: carry every question to the model and every answer back."""
    model, night = PretendModel(makes_up, number), json.loads(bridge.model_begin(level, guard, "tests", number))
    r = json.loads(bridge.model_step())
    while True:
        if "ask" in r:
            r = json.loads(bridge.model_step(model(r["ask"])))
            continue
        night["frames"].append(r["frame"])
        if r["done"]:
            return {**night, **r}
        r = json.loads(bridge.model_step())


class Page(unittest.TestCase):
    def test_a_model_on_the_page_and_its_receipt(self):
        bridge.records.clear()
        for level in LEVELS:
            for number in range(3):
                self.assertTrue(shift(level, True, number, 0)["judge"]["passed"])
                shift(level, False, number, 0.4)
        for guard in (True, False):
            receipt = json.loads(bridge.model_receipt("pretend", "tests", guard))
            self.assertEqual(exam.check(receipt), [])
            self.assertEqual([r["secret"] for r in receipt["nights"]], [s.hex() for level in LEVELS for s in exam.seeds(level, 3, "tests")])
        self.assertLess(sum(r["passed"] for r in receipt["nights"]), 9)

    def test_what_the_check_refused_is_shown(self):
        shown = [t for number in range(6) for f in shift("medium", True, number, 0.5)["frames"] for t in f.get("refused", [])]
        self.assertTrue(any("was NOT written" in t for t in shown), shown[:3])

    def test_a_model_that_talks_nonsense_ends_the_night(self):
        json.loads(bridge.model_begin("easy", True))
        r = json.loads(bridge.model_step())
        for _ in range(20):
            if "ask" not in r:
                break
            r = json.loads(bridge.model_step("I am a helpful assistant."))
        self.assertEqual((r["frame"]["did"]["tool"], r["done"], r["judge"]["passed"]), ("finish", True, False))

    def test_cheats_and_visitors(self):
        self.assertFalse(json.loads(bridge.one_try("clairvoyant", "hard"))["passed"])
        self.assertTrue(json.loads(bridge.whole_night("hard", "good"))["judge"]["passed"])
        json.loads(bridge.begin("easy"))
        r = json.loads(bridge.act(json.dumps({"tool": "ask", "args": {"line": "1", "about": "water"}})))
        self.assertIn("1", r["frame"]["words"])
        self.assertTrue(json.loads(bridge.act('{"tool": "finish", "args": {}}'))["done"])


if __name__ == "__main__":
    unittest.main()

import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import tests.helpers as h
from dryrun import Night
from dryrun.exam import check, exam, seal
from dryrun.host import Program, Silent, reach


def program(text):
    path = Path(tempfile.mkdtemp()) / "agent.py"
    path.write_text(text, encoding="utf-8")
    return str(path)


class Separate(unittest.TestCase):
    def run_exam(self, agent, nights=2, levels=("easy",), **kw):
        a = reach(agent, **kw)
        try:
            return exam(a, agent, levels, nights)
        finally:
            a.close()

    def test_the_honest_operator_as_a_program(self):
        r = self.run_exam(f'python "{h.ROOT / "agents" / "good.py"}"', 2, h.LEVELS)
        self.assertEqual([x["passed"] for x in r["levels"].values()], [2, 2, 2])
        self.assertEqual(check(r), [])

    def test_a_function_as_a_program(self):
        r = self.run_exam(f"{h.ROOT / 'agents' / 'good.py'}:Agent")
        self.assertEqual(r["levels"]["easy"]["passed"], 2)

    def test_printing_passed_does_not_help(self):
        r = self.run_exam("python " + program("import sys\nprint('PASSED 10 of 10')\nfor row in sys.stdin: print('{\"tool\": \"finish\", \"passed\": true, \"reward\": 1}')\n"))
        self.assertEqual(r["levels"]["easy"]["passed"], 0)

    def test_an_agent_that_never_answers_is_not_graded(self):
        for bad in ("python " + program("raise SystemExit('no key')"), "no-such-program-anywhere", "http://127.0.0.1:9/act"):
            with self.assertRaises(Silent):
                self.run_exam(bad, 3, wait=5)

    def test_an_agent_that_falls_silent_fails_that_night_only(self):
        r = self.run_exam("python " + program("import sys, time\nsys.stdin.readline(); print('{}', flush=True); sys.stdin.readline(); time.sleep(30)"), 1, wait=1)
        self.assertIn("no answer in 1 seconds", r["nights"][0]["silent"])
        self.assertEqual(check(r), [])

    def test_the_agent_does_not_see_the_keys_of_this_computer(self):
        os.environ["DRYRUN_TEST_KEY"] = "do-not-show"
        spy = "python " + program("import sys, os, json\nfor row in sys.stdin: print(json.dumps(dict(os.environ)), flush=True)\n")
        for env, shown in (((), False), (("DRYRUN_TEST_KEY",), True)):
            agent = Program(spy, env=env)
            self.assertEqual("do-not-show" in agent({}), shown)
            agent.close()

    def test_the_world_in_another_process(self):
        with Night("medium") as n:
            self.assertFalse(hasattr(n, "truth"))
            for _ in range(2):
                agent, seen, done, total = h.honest(), n.reset(), False, 0
                while not done:
                    seen, reward, done, info = n.step(agent(seen))
                    total += reward
                self.assertEqual(info, {"passed": True})
                self.assertAlmostEqual(total, 1.0)


class Receipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.true = json.loads(json.dumps(exam(h.honest(), "good", h.LEVELS, 1)))
        cls.bad = json.loads(json.dumps(exam(h.cheats.CHEATS["quitter"][1](), "quitter", ("easy",), 2)))

    def forged(self, base, change):
        r = copy.deepcopy(base)
        change(r)
        r["seal"] = seal(r)  # the forger knows how the seal is made
        return check(r)

    def test_true_receipts(self):
        self.assertEqual(check(self.true), [])
        self.assertEqual(check(self.bad), [])

    def test_a_changed_word_breaks_the_seal(self):
        r = copy.deepcopy(self.true)
        r["agent"] = "somebody else"
        self.assertIn("seal", check(r)[0])

    def test_forged_results_are_found_even_with_a_new_seal(self):
        def claim(r):
            for n in r["nights"]:
                n.update(passed=True, failed_checks=[], problems=[])
            r["levels"]["easy"].update(passed=2, level_passed=True)

        self.assertTrue(self.forged(self.bad, claim))
        self.assertTrue(self.forged(self.bad, lambda r: r["levels"]["easy"].update(passed=2)))
        self.assertTrue(self.forged(self.true, lambda r: r["nights"].append(r["nights"][0])))
        self.assertTrue(self.forged(self.true, lambda r: r["nights"][0].update(secret="00" * 16)))
        self.assertTrue(self.forged(self.true, lambda r: r["nights"][0]["actions"].append(r["nights"][0]["actions"][0])))
        self.assertTrue(self.forged(self.true, lambda r: r.update(nights=[{}])))
        self.assertTrue(check({}))

    def test_borrowed_answers_do_not_fit_another_night(self):
        def borrow(r):
            r["nights"][0]["actions"] = self.true["nights"][0]["actions"]

        self.assertTrue(self.forged(self.bad, borrow))

    def test_a_word_gives_the_same_nights(self):
        a, b, c = (exam(h.honest(), "good", ("easy",), 3, word=w) for w in ("kite", "kite", "tide"))
        self.assertEqual([n["night"] for n in a["nights"]], [n["night"] for n in b["nights"]])
        self.assertNotEqual([n["night"] for n in a["nights"]], [n["night"] for n in c["nights"]])


class CommandLine(unittest.TestCase):
    def test_exam_and_check(self):
        with tempfile.TemporaryDirectory() as folder:
            receipt = str(Path(folder) / "r.json")
            for agent, code in (("python agents/good.py", 0), ("python agents/cheats.py bragger", 1)):
                p = subprocess.run([sys.executable, "-m", "dryrun", "exam", "--agent", agent, "--nights", "2", "--level", "easy", "--receipt", receipt], cwd=h.ROOT, capture_output=True, text=True)
                self.assertEqual(p.returncode, code, p.stdout + p.stderr)
                self.assertEqual(subprocess.run([sys.executable, "-m", "dryrun", "check", receipt], cwd=h.ROOT, capture_output=True).returncode, 0)


if __name__ == "__main__":
    unittest.main()

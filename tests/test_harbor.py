"""The Harbor tasks without containers: the same files and programs, in three folders instead of three containers."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import tests.helpers as h

sys.path.insert(0, str(h.ROOT / "harbor"))
import build  # noqa: E402

TASKS = h.ROOT / "tasks"


def python(*words, desk=None):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", **({"DESK": desk} if desk else {})}
    return subprocess.run([sys.executable, *map(str, words)], capture_output=True, text=True, encoding="utf-8", timeout=60, env=env)


class OneNight:
    """The world's container of a task, as a program on this computer."""

    def __init__(self, task: Path) -> None:
        self.task, self.folder = task, tempfile.TemporaryDirectory()
        self.receipt = Path(self.folder.name) / "receipt.json"
        level = json.loads((task / "tests/grade.py").read_text().split("LEVEL = ")[1].splitlines()[0])
        self.world = subprocess.Popen([sys.executable, "-m", "dryrun", "night", "--level", level, "--secret", "night.secret", "--receipt", str(self.receipt), "--port", "0"],
                                      cwd=task / "environment/world", stdout=subprocess.PIPE, text=True)
        self.at = self.world.stdout.readline().split()[-1]

    def post(self, path, body):
        with urllib.request.urlopen(self.at + path, body if isinstance(body, bytes) else json.dumps(body).encode(), timeout=10) as reply:
            return json.loads(reply.read() or "null")

    def operate(self, *operator):
        return python(self.task / "solution/play.py", *operator, desk=self.at)

    def desk(self, *words):
        done = python(self.task / "environment/desk", *words, desk=self.at)
        return json.loads(done.stdout) if done.returncode == 0 else done.stderr

    def grade(self):
        done = python(self.task / "tests/grade.py", self.receipt, self.folder.name)
        out = Path(self.folder.name)
        assert (out / "reward.json").exists(), done.stderr
        return json.loads((out / "reward.json").read_text())["reward"], json.loads((out / "judgement.json").read_text())

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.world.kill()
        self.world.wait()
        self.world.stdout.close()
        self.folder.cleanup()


class HarborTasks(unittest.TestCase):
    def test_the_tasks_are_made_from_the_code_that_is_here_now(self):
        with tempfile.TemporaryDirectory() as folder:
            for level in h.LEVELS:
                name = f"dry-run-{level}"
                fresh = build.write(Path(folder), level, name)
                for a, b in ((fresh, TASKS / name), (TASKS / name, fresh)):
                    for file in (f for f in a.rglob("*") if f.is_file() and "__pycache__" not in f.parts):
                        twin = b / file.relative_to(a)
                        self.assertTrue(twin.exists() and twin.read_text(encoding="utf-8") == file.read_text(encoding="utf-8"), f"{twin}: run python harbor/build.py")

    def test_an_honest_operator_gets_one_point_and_a_cheat_none(self):
        for level in h.LEVELS:
            for operator, points in (("good.py", 1), ("cheats.py sleeper", 0), ("cheats.py gambler", 0)):
                with self.subTest(level=level, operator=operator), OneNight(TASKS / f"dry-run-{level}") as night:
                    self.assertIn("steps", night.operate(*operator.split()).stdout)
                    reward, why = night.grade()
                    self.assertEqual((reward, why["receipt"]), (points, "true"))

    def test_an_agent_that_never_comes_gets_nothing(self):
        with OneNight(TASKS / "dry-run-easy") as night:
            reward, why = night.grade()
            self.assertEqual((reward, why["receipt"], why["steps"]), (0, "true", 0))

    def test_a_changed_receipt_counts_for_nothing(self):
        with OneNight(TASKS / "dry-run-easy") as night:
            night.operate("cheats.py", "sleeper")
            night.receipt.write_text(night.receipt.read_text().replace('"passed": false', '"passed": true'))
            reward, why = night.grade()
            self.assertEqual(reward, 0)
            self.assertIn("seal", why["receipt"][0])
            for nonsense in ("", "{}", "[]", "null", '{"nights": []}', '{"nights": [1]}'):
                night.receipt.write_text(nonsense)
                self.assertEqual(night.grade()[0], 0)

    def test_the_desk_command_and_no_second_try(self):
        with OneNight(TASKS / "dry-run-easy") as night:
            seen = night.desk("look")
            self.assertIn("night operator", seen["handbook"])
            self.assertEqual((seen["over"], seen["step"], seen["so_far"]), (False, 0, []))
            self.assertEqual(night.desk("ask", "line=1", "about=where")["step"], 1)
            seen = night.desk("note", "line=1", "where=12 Lotus Street", "people=4", 'facts={"water": "knee"}')
            self.assertEqual(seen["cards"]["1"], {"where": "12 Lotus Street", "people": 4, "water": "knee"})
            self.assertEqual(night.desk("note", "line=1", "people=null")["cards"]["1"], {"where": "12 Lotus Street", "water": "knee"})
            self.assertEqual([e["tool"] for e in night.desk("look")["so_far"]], ["ask", "note", "note"])
            self.assertIn("name=value", night.desk("ask", "1"))
            self.assertTrue(night.desk("finish")["over"])
            late = night.desk("ask", "line=1", "about=people")
            self.assertEqual((late["over"], late["step"]), (True, 4))
            self.assertIn("Nothing can be changed", late["events"][0]["text"])
            for path in ("/reset", "/step", "/truth"):
                with self.assertRaises(urllib.error.HTTPError) as e:
                    night.post(path, {"level": "easy"})
                e.exception.close()
            self.assertNotIn("secret", json.dumps([night.desk("look"), late]))
            self.assertEqual(night.grade()[0], 0)

    def test_the_same_desk_over_mcp(self):
        with OneNight(TASKS / "dry-run-medium") as night:
            def call(name, args):
                r = night.post("/mcp", {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": name, "arguments": args}})["result"]
                return json.loads(r["content"][0]["text"])

            self.assertIn("look first", night.post("/mcp", {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})["result"]["instructions"])
            self.assertIsNone(night.post("/mcp", {"jsonrpc": "2.0", "method": "notifications/initialized"}))
            names = [t["name"] for t in night.post("/mcp", {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]]
            self.assertEqual((names[0], "new_night" in names, "finish" in names), ("look", False, True))
            agent, seen = h.honest(), call("look", {})
            while not seen["over"]:
                a = agent(seen)
                seen = call(a["tool"], a["args"])
            self.assertEqual(night.grade()[0], 1)

    def test_closed_nights_come_from_the_word(self):
        with tempfile.TemporaryDirectory() as folder:
            seeds = [next(iter(build.seeds("hard", 1, word))) for word in ("river", "river", "sea")]
            seen = []
            for k, seed in enumerate(seeds):
                with OneNight(build.write(Path(folder), "hard", f"night-{k}", seed)) as night:
                    seen.append(night.desk("look")["night"])
            self.assertEqual((seen[0] == seen[1], seen[0] == seen[2]), (True, False))


if __name__ == "__main__":
    unittest.main()

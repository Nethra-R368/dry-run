"""The file for Kaggle, run with a stand-in for Kaggle's library and a pretend model. No key and no network needed."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import tests.helpers as h

sys.path.insert(0, str(h.ROOT / "examples"))
import kaggle_task  # noqa: E402
from dryrun import exam  # noqa: E402

STAND_IN = '''
import contextlib, os, sys
said = []

class task:
    def __init__(self, name, description): pass
    def __call__(self, function):
        self.function = function
        return self
    def run(self, model):
        import dryrun
        share, margin = self.function(model)
        print(f"{share:.2f} {margin:.2f}", len(said), "dry" + "-run" not in dryrun.__file__, model.asked)
        print(said[-1])

class chats:
    @staticmethod
    @contextlib.contextmanager
    def new(name, system_instructions, orphan):
        assert orphan and "night operator" in system_instructions and "one JSON object" in system_instructions
        yield

class assertions:
    @staticmethod
    def assert_true(right, expectation):
        said.append(expectation)

class llm:
    name, asked, model = "pretend", 0, None
    @classmethod
    def prompt(cls, text):
        if cls.model is None:
            sys.path.insert(0, os.environ["ROOT"])  # dryrun is loaded already, from the file itself
            from tests.test_llm_agent import PretendModel
            cls.model = PretendModel(float(os.environ["MAKES_UP"]), 1)
        cls.asked += 1
        return cls.model([{}, {"content": text}])
'''


class Kaggle(unittest.TestCase):
    def test_the_whole_file_runs_and_counts(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "kaggle_benchmarks.py").write_text(STAND_IN, encoding="utf-8")
            for makes_up, check, passed in (("0", False, "1.00 0.20 6 True"), ("0", True, "1.00 0.20 6 True"), ("0.6", False, "0.00 0.20 6 True")):
                Path(folder, "dry_run_task.py").write_text(kaggle_task.build(2, "river", check), encoding="utf-8")
                done = subprocess.run([sys.executable, "dry_run_task.py"], cwd=folder, capture_output=True, text=True, timeout=60,
                                      env={**os.environ, "ROOT": str(h.ROOT), "MAKES_UP": makes_up, "PYTHONIOENCODING": "utf-8"})
                self.assertTrue(done.stdout.startswith(passed), done.stdout + done.stderr[-2000:])
                self.assertIn("hard night 2", done.stdout)
                self.assertEqual(exam.check(json.loads(Path(folder, "receipt.json").read_text(encoding="utf-8"))), [])


if __name__ == "__main__":
    unittest.main()

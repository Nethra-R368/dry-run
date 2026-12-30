"""Inside Future AGI's Agent Learning Kit. Skipped where the kit is not installed."""
import importlib.util
import subprocess
import sys
import unittest

from tests.helpers import ROOT


@unittest.skipUnless(importlib.util.find_spec("fi") and importlib.util.find_spec("fi.alk"), "pip install agent-learning-kit")
class Kit(unittest.TestCase):
    def test_only_the_good_agent_passes(self):
        run = subprocess.run([sys.executable, str(ROOT / "examples" / "futureagi_kit.py"), "2"], capture_output=True, text=True, timeout=300)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr[-800:])
        self.assertIn("Only the good one passes.", run.stdout)


if __name__ == "__main__":
    unittest.main()

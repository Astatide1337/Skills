import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills/verify-work/scripts/break_rules.py"
CODE = "CAP = 10\n\n\ndef price(hours):\n    if hours < 0:\n        raise ValueError\n    return min(hours * 3, CAP)\n"
TESTS = """import unittest
from price import price


class T(unittest.TestCase):
    def test_price(self):
        for hours, cost in {cases}:
            self.assertEqual(price(hours), cost)

    def test_negative(self):
        self.assertRaises(ValueError, price, -1)
"""


class BreakRulesTests(unittest.TestCase):
    def check(self, tests: str, file: str = "price.py"):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "price.py").write_text(CODE)
            (root / "unused.py").write_text("X = 1\n")
            (root / "test_price.py").write_text(tests)
            before = {path.name: path.read_bytes() for path in root.iterdir()}
            result = subprocess.run(
                [sys.executable, SCRIPT, file, "--", sys.executable, "-m", "unittest"],
                cwd=root, capture_output=True, text=True, check=False, timeout=60,
            )
            self.assertEqual({path.name: path.read_bytes() for path in root.iterdir()}, before)
        return result.returncode, result.stdout

    def test_names_the_limit_that_no_test_reaches(self):
        code, output = self.check(TESTS.format(cases="[(0, 0), (1, 3), (3, 9)]"))
        self.assertEqual(code, 1)
        self.assertIn("price.py:7: min(hours * 3, CAP)  ->  (hours * 3)", output)

    def test_accepts_tests_that_notice_every_break(self):
        code, output = self.check(TESTS.format(cases="[(0, 0), (1, 3), (5, 10)]"))
        self.assertEqual((code, output.count("not noticed")), (0, 0), output)

    def test_refuses_failing_tests_and_files_the_tests_never_load(self):
        good = TESTS.format(cases="[(1, 3)]")
        self.assertEqual(self.check(good.replace("(1, 3)", "(1, 4)"))[0], 2)
        self.assertEqual(self.check(good, "unused.py")[0], 2)


if __name__ == "__main__":
    unittest.main()

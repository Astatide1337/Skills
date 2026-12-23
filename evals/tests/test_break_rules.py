import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills/follow-instructions/scripts/break_rules.py"
UNITTEST = (sys.executable, "-m", "unittest")
PRICE = "CAP = 10\n\n\ndef f(hours):\n    if hours < 0:\n        raise ValueError\n    return min(hours * 3, CAP)\n"


def suite(cases: str, extra: str = "") -> str:
    return (
        "import unittest\nfrom m import f\n\n\nclass T(unittest.TestCase):\n"
        f"    def test_f(self):\n        for given, result in {cases}:\n"
        f"            self.assertEqual(f(given), result)\n{extra}"
    )


NEGATIVE = "\n    def test_negative(self):\n        self.assertRaises(ValueError, f, -1)\n"


class BreakRulesTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "project"
        self.root.mkdir()

    def check(self, code: str, tests: str, *options: str, file="m.py", command=UNITTEST):
        (self.root / "m.py").write_text(code, encoding="utf-8")
        (self.root / "test_m.py").write_text(tests)
        result = subprocess.run(
            [sys.executable, SCRIPT, file, *options, "--", *command],
            cwd=self.root, capture_output=True, text=True, check=False, timeout=60,
        )
        self.assertEqual((self.root / "m.py").read_text(encoding="utf-8"), code)
        return result.returncode, result.stdout + result.stderr

    def test_names_the_limit_that_no_test_reaches(self):
        code, output = self.check(PRICE, suite("[(0, 0), (1, 3), (3, 9)]", NEGATIVE))
        self.assertEqual(code, 1)
        self.assertIn("m.py:7: min(hours * 3, CAP)  ->  (hours * 3)", output)

    def test_accepts_tests_that_notice_every_break(self):
        for options in ([], ["--jobs", "4"]):
            with self.subTest(options=options):
                code, output = self.check(PRICE, suite("[(0, 0), (1, 3), (5, 10)]", NEGATIVE), *options)
                self.assertEqual((code, output.count("not noticed")), (0, 0), output)

    def test_refuses_what_it_cannot_judge(self):
        good = suite("[(1, 3)]", NEGATIVE)
        (self.root / "unused.py").write_text("X = 1\n")
        self.assertEqual(self.check(PRICE, suite("[(1, 4)]"))[0], 2)
        self.assertEqual(self.check(PRICE, good, file="unused.py")[0], 2)
        self.assertEqual(self.check(PRICE, good, command=("no-such-program",))[0], 2)

    def test_a_link_to_a_file_elsewhere_is_refused_and_left_alone(self):
        shared = self.root.parent / "shared.py"
        shared.write_text(PRICE)
        (self.root / "linked.py").symlink_to(shared)
        self.assertEqual(self.check(PRICE, suite("[(1, 3)]"), file="linked.py")[0], 2)
        self.assertEqual(shared.read_text(), PRICE)

    def test_tests_that_cannot_run_side_by_side_are_not_counted_as_noticing(self):
        lock = self.root.parent / "lock"
        alone = (f"\n    def setUp(self):\n        import os, time\n        os.mkdir({str(lock)!r})\n"
                 f"        self.addCleanup(os.rmdir, {str(lock)!r})\n        time.sleep(0.2)\n")
        self.assertEqual(self.check("def f(x):\n    return x + 1\n", suite("[(1, 2)]", alone), "--jobs", "4")[0], 2)
        self.assertEqual(self.check("def f(x):\n    return x + 1\n", suite("[(1, 2)]", alone))[0], 0)

    def test_comparisons_keep_their_meaning(self):
        _, output = self.check("def f(x):\n    return (x or 0) > 10\n",
                               suite("[(50, True), (None, False), (5, False)]"))
        self.assertIn("(x or 0) > 10  ->  ((x or 0) >= (10))", output)

    def test_ranges_and_filters_are_broken_too(self):
        code, output = self.check("def f(xs):\n    return [x for x in xs if 1 <= x <= 9]\n", suite("[([5], [5])]"))
        self.assertEqual(code, 1)
        for broken in ("->  True", "->  ((1) <= (x))", "->  ((x) <= (9))", "->  ((1) < (x) <= (9))"):
            self.assertIn(broken, output)

    def test_a_break_that_is_not_python_is_not_counted(self):
        self.assertIn("0 of 0", self.check("def f(x):\n    return round(*x)\n", suite("[([1.2], 1)]"))[1])

    def test_stopping_it_leaves_nothing_behind(self):
        mark = self.root.parent / "copies"
        mark.mkdir()
        (self.root / "m.py").write_text("def f(n):\n    i = 0\n    while i < n:\n        i += 1\n    return i\n")
        (self.root / "test_m.py").write_text(suite("[(3, 3)]"))
        running = subprocess.Popen([sys.executable, SCRIPT, "m.py", "--", *UNITTEST], cwd=self.root,
                                   env={"TMPDIR": str(mark), "PATH": "/usr/bin:/bin"}, stdout=subprocess.DEVNULL)
        time.sleep(4)  # by now a break that loops forever is running
        self.assertIsNone(running.poll())
        running.send_signal(signal.SIGTERM)
        running.wait(10)
        self.assertEqual(list(mark.iterdir()), [])
        left = subprocess.run(["pgrep", "-f", str(mark)], capture_output=True, text=True, check=False)
        cwds = [p for p in Path("/proc").glob("[0-9]*/cwd") if self.points_into(p, mark)]
        self.assertEqual((left.stdout, cwds), ("", []))

    @staticmethod
    def points_into(link: Path, folder: Path) -> bool:
        try:
            return str(link.readlink()).startswith(str(folder))
        except OSError:
            return False


if __name__ == "__main__":
    unittest.main()

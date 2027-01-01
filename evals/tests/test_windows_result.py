from contextlib import redirect_stdout
import io
from pathlib import Path
import runpy
import unittest


class WindowsResult(unittest.TestCase):
    def test_both_guest_and_script_must_pass(self):
        runner = Path(__file__).resolve().parents[2] / "scripts/lestatide/agent-windows"
        result = runpy.run_path(str(runner))["result"]
        with redirect_stdout(io.StringIO()):
            self.assertEqual(result(["firmware", "TEST-PASS ", "ok", "AGENT-EXIT=0"]), 0)
            self.assertEqual(result(["TEST-PASS "]), 1)
            self.assertEqual(result(["TEST-PASS ", "AGENT-EXIT=7"]), 1)
            self.assertEqual(result(["TEST-FAIL ", "AGENT-EXIT=0"]), 1)
            self.assertEqual(result(["TEST-PASS", "AGENT-EXIT=0", "Shutdown completed!"]), 0)
            self.assertEqual(result(["TEST-PASS", "AGENT-EXIT=7", "AGENT-EXIT=0"]), 1)
            with self.assertRaises(RuntimeError):
                result(["firmware"])

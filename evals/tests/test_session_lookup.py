import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[2] / "skills/follow-instructions/scripts/sessions.py"


class SessionLookup(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.logs = self.home / ".codex/sessions/2026"
        self.logs.mkdir(parents=True)
        self.header = json.dumps({"type": "session_meta", "payload": {"cwd": str(self.home)}}).encode()

    def lookup(self, *args):
        return subprocess.run(
            [sys.executable, "-I", SCRIPT, *args, self.home],
            env={**os.environ, "HOME": str(self.home)}, capture_output=True, text=True,
        )

    def test_only_original_directory(self):
        match = self.logs / "one.jsonl"
        match.write_bytes(self.header + b"\ninvalid body")
        (self.logs / "two.jsonl").write_bytes(self.header.replace(b'"}', b'/sub"}') + b"\n" + self.header)
        (self.logs / "copy.jsonl").symlink_to(match)
        (self.logs / "one.jsonl.old").write_bytes(self.header)
        self.assertEqual(self.lookup().stdout, f"{match}\n")
        self.assertEqual(self.lookup("--count").stdout, "total=1 zst=0\n")

    def test_incomplete_counts_fail(self):
        (self.logs / "bad.jsonl").write_bytes(b"{}")
        result = self.lookup("--count")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("bad.jsonl", result.stderr)

    def test_compressed(self):
        if sys.version_info >= (3, 14):
            import compression.zstd
            data = compression.zstd.compress(self.header)
        else:
            # Older runtimes must refuse compressed input before attempting a read.
            data = b""
        (self.logs / "one.jsonl.zst").write_bytes(data)
        result = self.lookup("--count")
        if sys.version_info >= (3, 14):
            self.assertEqual(result.stdout, "total=1 zst=1\n")
        else:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("3.14", result.stderr)

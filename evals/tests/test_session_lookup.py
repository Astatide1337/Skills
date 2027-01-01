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
        (self.home / "outside.jsonl").write_bytes(self.header)
        match.write_bytes(self.header + b"\ninvalid body")
        (self.logs / "two.jsonl").write_bytes(self.header.replace(b'"}', b'/sub"}') + b"\n" + self.header)
        (self.logs / "copy.jsonl").symlink_to(match)
        (self.logs / "one.jsonl.old").write_bytes(self.header)
        self.assertEqual(self.lookup().stdout, f"{match}\n")
        self.assertEqual(self.lookup("--count").stdout, "total=1 zst=0\n")

    def test_missing_archive(self):
        self.logs.parent.rename(self.home / "elsewhere")
        self.assertEqual(self.lookup("--count").returncode, 2)

    def test_wrong_record_type(self):
        (self.logs / "event.jsonl").write_bytes(self.header.replace(b"session_meta", b"event"))
        self.assertEqual(self.lookup("--count").returncode, 1)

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
            (self.logs / "broken.jsonl.zst").write_bytes(b"invalid")
            result = self.lookup("--count")
            self.assertEqual(result.stdout, "")
            self.assertIn("broken.jsonl.zst", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("3.14", result.stderr)

    def test_batch_counts_match_single_queries(self):
        (self.logs / "one.jsonl").write_bytes(self.header)
        (self.logs / "two.jsonl").write_bytes(self.header.replace(b'"}', b'/sub"}'))
        missing = self.home / "absent"
        (self.logs / "three.jsonl").write_bytes(self.header)
        roots = [self.home / "sub", missing, self.home / "sub", self.home]
        batch = self.lookup("--count", *roots[:-1])
        self.assertEqual(batch.returncode, 0, batch.stderr)
        self.assertEqual(batch.stdout.splitlines(), ["total=1 zst=0", "total=0 zst=0", "total=1 zst=0",
                                                    self.lookup("--count").stdout.strip()])
        self.assertEqual(self.lookup(missing).returncode, 2)
        (self.logs / "broken.jsonl").write_bytes(b"{}")
        failed = self.lookup("--count", missing)
        self.assertEqual((failed.returncode, failed.stdout), (1, ""))

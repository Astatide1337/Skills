import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[2] / "skills/follow-instructions/scripts/t3_latency.py"


class Latency(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.db = self.home / ".t3/userdata/statev2.sqlite"
        self.db.parent.mkdir(parents=True)

    def run_cli(self, *args, thread="one"):
        return subprocess.run([sys.executable, "-I", SCRIPT, *args], text=True, capture_output=True,
                              env={**os.environ, "HOME": str(self.home), "T3CODE_THREAD_ID": thread})

    def test_no_fallback_or_creation(self):
        self.assertNotEqual(self.run_cli(thread="").returncode, 0)
        self.assertNotEqual(self.run_cli().returncode, 0)
        self.assertFalse(self.db.exists())

    def test_scoped_aggregate(self):
        with sqlite3.connect(self.db) as db:
            db.execute("create table orchestration_v2_projection_turn_items(thread_id,type,status,payload_json)")
            def add(thread, kind, seconds, status="completed"):
                data = dict(startedAt="2026-01-01T00:00:01Z", completedAt=f"2026-01-01T00:00:{seconds:02d}Z",
                            toolName="preview", input="private-input", output="private-output")
                db.execute("insert into orchestration_v2_projection_turn_items values(?,?,?,?)",
                           (thread, kind, status, json.dumps(data)))
            add("two", "subagent", 10)
            add("one", "assistant_message", 42)
            add("one", "command_execution", 1)
            for end in range(2, 22):
                add("one", "dynamic_tool", end, "failed" if end == 2 else "completed")
            add("one", "dynamic_tool", 0)
            db.execute("insert into orchestration_v2_projection_turn_items values('one','dynamic_tool','running','{}')")
            db.execute("insert into orchestration_v2_projection_turn_items values('two','dynamic_tool','completed',?)",
                       (json.dumps(dict(startedAt="2026-01-01T00:00:00Z", completedAt="2026-01-01T00:00:00.1234Z")),))
        before = self.db.read_bytes()
        self.assertNotEqual(self.run_cli(thread="").returncode, 0)
        all_tools = json.loads(self.run_cli("--all").stdout)["tools"]
        self.assertEqual(all_tools["dynamic_tool"][-1], 0.123)
        result = self.run_cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {
            "excluded": 2, "tools": {
                "preview": [20, 1, 10.5, 19.0, 20.0, 210.0],
                "shell": [1, 0, 0.0, 0.0, 0.0, 0.0]}})
        self.assertIn("subagent", json.loads(self.run_cli("--all", thread="").stdout)["tools"])
        self.assertEqual(self.db.read_bytes(), before)

    def test_explicit_scope_and_native_tools(self):
        kinds = ("web_search", "file_search", "file_change")
        with sqlite3.connect(self.db) as db:
            db.execute("create table orchestration_v2_projection_turn_items(thread_id,type,status,payload_json)")
            raw = json.dumps(dict(startedAt="2026-01-01T00:00:00Z", completedAt="2026-01-01T00:00:01Z"))
            for kind in kinds:
                db.execute("insert into orchestration_v2_projection_turn_items values('one',?,'completed',?)",
                           (kind, raw))
            db.execute("insert into orchestration_v2_projection_turn_items values('two','subagent','completed',?)",
                       (raw,))
        expected = {kind: [1, 0, 1, 1, 1, 1] for kind in kinds}
        self.assertEqual(json.loads(self.run_cli().stdout)["tools"], expected)
        for env in ("", "two"):
            result = self.run_cli("--thread", "one", thread=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["tools"], expected)
        self.assertIn("--thread", self.run_cli(thread="").stderr)
        self.assertNotEqual(self.run_cli("--thread", "one", "--all").returncode, 0)
        self.assertNotEqual(self.run_cli("--thread", "").returncode, 0)

    def test_concurrent_delegations_do_not_double_count(self):
        with sqlite3.connect(self.db) as db:
            db.execute("create table orchestration_v2_projection_turn_items(thread_id,type,status,payload_json)")
            for kind, name, a, b in [
                ("subagent", "", 0, 10), ("dynamic_tool", "t3-code.delegate_task", 5, 15),
                ("dynamic_tool", "t3-code-direct.delegate_task", 14, 17),
                ("command_execution", "", 4, 8), ("web_search", "", 7, 12),
                ("dynamic_tool", "mcp__t3-code__delegate_task", 16, 19),
                ("dynamic_tool", "mcp__t3-code__request_secret", 0, 19),
                ("dynamic_tool", "t3-code.request_secret", 1, 14),
            ]:
                payload = dict(startedAt=f"2026-01-01T00:00:{a:02d}Z", completedAt=f"2026-01-01T00:00:{b:02d}Z",
                               toolName=name)
                db.execute("insert into orchestration_v2_projection_turn_items values('one',?,'completed',?)",
                           (kind, json.dumps(payload)))
        self.assertEqual(json.loads(self.run_cli("--overlap").stdout)["overlap"],
                         {"delegation_seconds": 19, "with_other_tools_seconds": 8, "without_other_tools_seconds": 11})
        self.assertNotEqual(self.run_cli("--overlap", "--all").returncode, 0)

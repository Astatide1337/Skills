"""The usage report is the evidence that agents open a runbook, so it must not overcount."""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import runbook_use

SKILL = "/home/node/.agents/skills/follow-instructions"
READ = f"command_execution /bin/bash -lc 'cat {SKILL}/runbooks/build.md && pwd'"


class OpenedTests(unittest.TestCase):
    def test_real_reads_count(self):
        for call in (
            READ,
            json.dumps({"file_path": f"{SKILL}/runbooks/build.md"}),
            json.dumps({"command": f"cd {SKILL} && sed -n 1,80p runbooks/build.md"}),
        ):
            with self.subTest(call=call):
                self.assertEqual(runbook_use.opened([call]), (["build"], True))

    def test_naming_listing_and_other_runbooks_do_not_count(self):
        for call in (
            f"command_execution /bin/bash -lc 'echo {SKILL}/runbooks/build.md'",
            f"command_execution /bin/bash -lc 'ls {SKILL}/runbooks/build.md'",
            "command_execution /bin/bash -lc 'cat docs/runbooks/failover.md'",
            json.dumps({"file_path": f"{SKILL}/runbooks/build.md", "content": "x"}),
        ):
            with self.subTest(call=call):
                self.assertEqual(runbook_use.opened([call]), ([], False))

    def test_an_edit_before_the_read_is_seen(self):
        for edit in (
            "command_execution /bin/bash -lc \"sed -i 's/a/b/' app.py\"",
            "command_execution /bin/bash -lc \"cat > app.py <<'EOF'\nx\nEOF\"",
            'file_change {"changes": []}',
            "command_execution /bin/bash -lc \"sed -ni 's/a/b/p' app.py\"",
            "command_execution /bin/bash -lc 'perl -pi -e s/a/b/ app.py'",
            "command_execution /bin/bash -lc 'cp a.py b.py'",
            json.dumps({"file_path": "/w/a.py", "old_string": "a", "new_string": "b"}),
        ):
            with self.subTest(edit=edit):
                self.assertEqual(runbook_use.opened([edit, READ]), (["build"], False))
        quiet = "command_execution /bin/bash -lc 'git status 2>/dev/null; python -c \"1\" 2>&1'"
        self.assertEqual(runbook_use.opened([quiet, READ]), (["build"], True))


if __name__ == "__main__":
    unittest.main()

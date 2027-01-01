from pathlib import Path
import os
import subprocess
import tempfile
import unittest

HOOK = Path(__file__).resolve().parents[2] / "scripts/lestatide/verified-push"


class Push(unittest.TestCase):
    def test_real_push(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            repo = root / "demo"
            repo.mkdir()

            def git(*args, ok=True, cwd=None, trusted=None):
                p = subprocess.run(["git", *args], cwd=cwd or repo, capture_output=True, text=True,
                                   env={**os.environ, "AGENT_GATES_TRUSTED": str(trusted or repo),
                                        "AGENT_VERIFY_CMD": "true"})
                self.assertEqual(p.returncode == 0, ok, p.stderr)
                return p.stdout.strip()

            def commit(value):
                (repo / "value").write_text(value)
                git("add", ".")
                git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "commit", "-qm", value)
                return git("rev-parse", "HEAD")

            git("init", "-q", "-b", "main")
            git("init", "--bare", "-q", "../remote")
            git("remote", "add", "origin", "../remote")
            (repo / ".git/hooks/pre-push").symlink_to(HOOK)
            (repo / "Makefile").write_text("verify:\n\t@echo run >>../calls\n\t@grep -qx ok value\n\t@touch artifact.log\n")
            failed = commit("broken")
            git("push", "origin", "main", ok=False)
            self.assertEqual(git("ls-remote", "origin"), "")
            good = commit("ok")
            git("push", "origin", "main", "HEAD:refs/heads/test")
            self.assertIn(good, git("ls-remote", "origin", "main"))
            git("push", "origin", failed + ":refs/heads/old", ok=False)
            (repo / "value").write_text("dirty")
            git("push", "origin", "HEAD:refs/heads/dirty", ok=False)
            git("push", "origin", ":refs/heads/test")
            self.assertEqual((root / "calls").read_text().splitlines(), ["run", "run"])
            self.assertTrue((repo / "artifact.log").is_file())
            git("restore", "value")
            git("push", "origin", "HEAD:refs/heads/untracked", ok=False)
            (repo / "artifact.log").unlink()
            sibling = root / "sibling"
            git("worktree", "add", "--detach", str(sibling))
            git("push", "origin", "HEAD:refs/heads/linked", cwd=sibling, ok=False)
            git("push", "origin", "HEAD:refs/heads/linked", cwd=sibling, trusted=sibling)
            (repo / "Makefile").write_text("verify:\n\t@echo changed > value\n")
            commit("ok")
            git("push", "origin", "HEAD:refs/heads/modified", ok=False)
            self.assertEqual((repo / "value").read_text().strip(), "changed")

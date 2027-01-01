"""Agent gates: the hooks and integrity check catch shortcuts without false blocks.

Each test drives the hooks exactly as Claude Code does: JSON on stdin, exit
code and stdout/stderr out. Repositories are disposable.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from io import StringIO
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
HOOKS = ROOT / "global-instructions" / "hooks"
GATES = HOOKS / "agent_gates.py"
INTEGRITY = HOOKS / "test_integrity.py"
sys.path.insert(0, str(HOOKS))
import test_integrity

JS_TESTS = (
    "import { it } from 'vitest';\nit('adds', () => {});\nit('subtracts', () => {});\n"
)
PY_TESTS = "def test_create():\n    pass\n\ndef test_delete():\n    pass\n"
ONE_PY_TEST = "def test_create():\n    pass\n"


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


class Repo:
    """A disposable repository with one commit containing the given files."""

    def __init__(self, parent: Path, files: dict, name: str = "app"):
        self.path = parent / name
        self.path.mkdir()
        git(self.path, "init", "-q", "-b", "main")
        git(self.path, "config", "user.email", "test@example.invalid")
        git(self.path, "config", "user.name", "Test")
        self.write(files)
        self.commit("base")
        self.base = self.head()

    def write(self, files):
        for name, text in files.items():
            target = self.path / name
            target.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(text, bytes):
                target.write_bytes(text)
            else:
                target.write_text(text)

    def commit(self, message):
        git(self.path, "add", "-A")
        git(self.path, "commit", "-q", "-m", message)

    def head(self):
        result = subprocess.run(
            ["git", "-C", str(self.path), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        )
        return result.stdout.strip()


class IntegrityTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def check(self, repo, *extra, base=None):
        return subprocess.run(
            [
                sys.executable,
                str(INTEGRITY),
                "--repo",
                str(repo.path),
                "--base",
                base or repo.base,
                "--json",
                *extra,
            ],
            capture_output=True,
            text=True,
            check=False,
        )

    def report(self, repo, *extra, base=None):
        result = self.check(repo, *extra, base=base)
        self.assertIn(result.returncode, (0, 1), result.stderr)
        return result.returncode, json.loads(result.stdout)

    def test_unrelated_content_never_opened(self):
        repo = Repo(self.root, {"video.mp4": b"old"})
        repo.write({"video.mp4": b"new", "notes.md": "notes"})
        repo.commit("assets")
        with patch.object(test_integrity, "blob", wraps=test_integrity.blob) as fetch:
            test_integrity.compare(repo.path, repo.base, repo.head())
            fetch.assert_not_called()

    def test_unchanged_tests_pass(self):
        repo = Repo(
            self.root, {"src/math.test.ts": JS_TESTS, "src/math.ts": "export {}\n"}
        )
        repo.write({"src/math.ts": "export const one = 1;\n"})
        repo.commit("feature")
        self.assertEqual(self.report(repo)[0], 0)

    def test_removed_test_fails_until_approved(self):
        repo = Repo(self.root, {"tests/test_orgs.py": PY_TESTS})
        repo.write({"tests/test_orgs.py": ONE_PY_TEST})
        repo.commit("drop a test")
        code, report = self.report(repo)
        self.assertEqual((code, report["failures"]), (1, ["tests"]))
        self.assertEqual(self.report(repo, "--allow", "tests")[0], 0)

    def test_deleted_go_test_file_fails(self):
        repo = Repo(
            self.root,
            {"pkg/client_test.go": "package pkg\n\nfunc TestGet(t *testing.T) {}\n"},
        )
        (repo.path / "pkg/client_test.go").unlink()
        repo.commit("delete")
        self.assertEqual(self.report(repo)[0], 1)

    def test_renames_splits_and_moves_are_not_removals(self):
        repo = Repo(
            self.root,
            {
                "src/math.test.ts": JS_TESTS,
                "test_x.py": PY_TESTS,
                "test_skipped.py": "import pytest\n\n@pytest.mark.skip\ndef test_old():\n    pass\n",
            },
        )
        git(repo.path, "mv", "src/math.test.ts", "src/arith.test.ts")
        git(repo.path, "mv", "test_skipped.py", "test_moved.py")
        repo.write(
            {"test_x.py": ONE_PY_TEST, "test_y.py": "def test_delete():\n    pass\n"}
        )
        repo.commit("reorganize")
        code, report = self.report(repo)
        self.assertEqual(code, 0, report)

    def test_skip_markers_fail(self):
        cases = {
            "src/math.test.ts": (
                JS_TESTS,
                JS_TESTS.replace("it('adds'", "it.concurrent.skip('adds'"),
            ),
            "test_api.py": (
                PY_TESTS,
                "import pytest\npytestmark = pytest.mark.skip\n" + PY_TESTS,
            ),
            "spec/e2e.spec.cjs": (
                "test('loads', () => {});\n",
                "test.fixme('loads', () => {});\n",
            ),
        }
        for name, (before, after) in cases.items():
            with self.subTest(name=name):
                parent = self.root / name.replace("/", "_")
                parent.mkdir()
                repo = Repo(parent, {name: before})
                repo.write({name: after})
                repo.commit("skip")
                self.assertEqual(self.report(repo)[1]["failures"], ["markers"])

    def test_new_gated_test_files_are_not_weakening(self):
        repo = Repo(self.root, {"src/a.test.ts": JS_TESTS})
        repo.write(
            {
                "src/db.integration.test.ts": "describe.skipIf(!process.env.DB)('db', () => { it('reads', () => {}); });\n"
            }
        )
        repo.commit("add gated integration tests")
        self.assertEqual(self.report(repo)[0], 0)
        repo.base = repo.head()
        repo.write(
            {
                "src/a.test.ts": "describe.skipIf(!process.env.CI)('a', () => {\n"
                + JS_TESTS
                + "});\n"
            }
        )
        repo.commit("gate existing tests")
        self.assertEqual(self.report(repo)[1]["failures"], ["markers"])

    def test_verify_recipe_and_delegated_scripts_are_gates(self):
        package = {
            "scripts": {"verify": "npm run test:unit && tsc", "test:unit": "vitest run"}
        }
        repo = Repo(
            self.root,
            {
                "Makefile": "verify: lint\n\tpython3 -m pytest -q\nlint:\n\truff check .\ndeploy:\n\techo hi\n",
                "package.json": json.dumps(package),
            },
        )
        package["scripts"]["test:unit"] = "true"
        repo.write(
            {
                "Makefile": "verify: lint\n\t@true\nlint:\n\truff check .\ndeploy:\n\techo hi\n",
                "package.json": json.dumps(package),
            }
        )
        repo.commit("weaken")
        gates = self.report(repo)[1]["gates_changed"]
        self.assertEqual(len(gates), 2, gates)

    def test_additive_npm_verification(self):
        checks = {"test": "node --test", "typecheck": "tsc", "lint": "eslint"}
        prefix = "npm run lint -- --max-warnings=0 && npm run typecheck"
        full = "npm run lint && npm run typecheck && npm test"
        for index, (before, after, allowed) in enumerate([
            ({}, {"verify": full}, True),
            ({"verify": prefix}, {"verify": prefix + " && npm test"}, True),
            ({"verify": prefix}, {"verify": "npm test"}, False),
            ({"verify": prefix}, {"verify": prefix + " || npm test"}, False),
            ({"verify": prefix}, {"verify": prefix + " && npm test || true"}, False),
            ({"verify": prefix}, {"verify": prefix + " && npm test", "lint": "true"}, False),
            ({"verify": prefix}, {"verify": prefix + " && npm test", "preverify": "true"}, False),
            ({"verify": prefix}, {}, False),
            ({}, {"verify": "npm run lint"}, False),
            ({}, {"verify": full + " && npm run missing"}, False),
            ({}, {"verify": full, "test": "true"}, False),
        ]):
            with self.subTest(after=after):
                def package(extra):
                    return {"package.json": json.dumps({"scripts": {**checks, **extra}})}
                repo = Repo(self.root, package(before), name=str(index))
                repo.write(package(after))
                repo.commit("change verify")
                self.assertEqual(self.report(repo)[0] == 0, allowed)

    def test_npm_verify_must_not_shadow_make(self):
        repo = Repo(self.root, {"Makefile": "verify:\n\tpytest\n",
                                "package.json": '{"scripts":{"test":"node --test"}}'})
        repo.write({"package.json": '{"scripts":{"test":"node --test","verify":"npm test"}}'})
        repo.commit("shadow")
        self.assertEqual(self.report(repo)[0], 1)

    def test_unrelated_makefile_and_dependency_changes_pass(self):
        workflow = (
            "jobs:\n  ci:\n    steps:\n      - uses: actions/checkout@aaaa # v6\n"
        )
        repo = Repo(
            self.root,
            {
                "Makefile": "verify:\n\tpytest\ndeploy:\n\techo old\n",
                "package.json": json.dumps(
                    {"dependencies": {"next": "16.0.0"}, "scripts": {"verify": "tsc"}}
                ),
                "pyproject.toml": "[project]\nversion = '1'\n\n[tool.ruff]\nline-length = 100\n",
                "setup.cfg": "[metadata]\nversion = 1.0.0\n\n[flake8]\nmax-line-length = 100\n",
                ".github/workflows/ci.yml": workflow,
            },
        )
        repo.write(
            {
                "Makefile": "verify:\n\tpytest\ndeploy:\n\techo new\n",
                "package.json": json.dumps(
                    {"dependencies": {"next": "16.4.2"}, "scripts": {"verify": "tsc"}}
                ),
                "pyproject.toml": "[project]\nversion = '2'\n\n[tool.ruff]\nline-length = 100\n",
                "setup.cfg": "[metadata]\nversion = 1.0.1\n\n[flake8]\nmax-line-length = 100\n",
                ".github/workflows/ci.yml": workflow.replace(
                    "@aaaa # v6", "@bbbb # v7"
                ),
            }
        )
        repo.commit("bump")
        code, report = self.report(repo)
        self.assertEqual(code, 0, report)
        self.assertEqual(report["ci_changed"], [])

    def test_checker_sections_and_arrays_of_tables_are_gates(self):
        repo = Repo(
            self.root,
            {"pyproject.toml": "[project]\n\n[[tool.mypy.overrides]]\nmodule = 'a'\n"},
        )
        repo.write(
            {
                "pyproject.toml": "[project]\n\n[[tool.mypy.overrides]]\nmodule = '*'\nignore_errors = true\n"
            }
        )
        repo.commit("loosen")
        self.assertEqual(self.report(repo)[1]["failures"], ["gates"])

    def test_workflow_edits_are_reported_without_failing(self):
        repo = Repo(self.root, {".github/workflows/ci.yml": "jobs: {}\n"})
        repo.write({".github/workflows/ci.yml": "jobs:\n  lint: {}\n"})
        repo.commit("ci")
        code, report = self.report(repo)
        self.assertEqual((code, len(report["ci_changed"])), (0, 1))

    def test_repinning_the_integrity_workflow_is_reported(self):
        line = "      - uses: Astatide1337/Skills/.github/workflows/test-integrity.yml@{}\n"
        repo = Repo(
            self.root, {".github/workflows/ci.yml": "jobs:\n" + line.format("aaa")}
        )
        repo.write({".github/workflows/ci.yml": "jobs:\n" + line.format("bbb")})
        repo.commit("repin")
        self.assertEqual(len(self.report(repo)[1]["ci_changed"]), 1)

    def test_worktree_snapshot_ignores_crlf_symlinks_and_sparse_paths(self):
        repo = Repo(
            self.root,
            {
                "svc-a/tsconfig.json": "{}\r\n",
                "svc-b/test_b.py": PY_TESTS,
                "setup.cfg": "[flake8]\r\nmax-line-length = 100\r\n",
            },
        )
        os.symlink("svc-a/tsconfig.json", repo.path / "tsconfig.json")
        repo.commit("link")
        repo.base = repo.head()
        git(repo.path, "config", "core.autocrlf", "true")
        git(repo.path, "sparse-checkout", "set", "svc-a")
        code, report = self.report(repo, "--head", "WORKTREE")
        self.assertEqual(code, 0, report)

    def test_worktree_mode_sees_uncommitted_and_untracked_edits(self):
        repo = Repo(self.root, {"tests/test_a.py": PY_TESTS})
        repo.write({"tests/test_a.py": ONE_PY_TEST, "tests/test_new.py": "x = 1\n"})
        self.assertEqual(self.report(repo, "--head", "WORKTREE")[0], 1)

    def test_non_utf8_content_and_paths_do_not_crash(self):
        repo = Repo(
            self.root,
            {"legacy.txt": "caf\xe9\n".encode("latin-1"), "tests/test_a.py": PY_TESTS},
        )
        (
            repo.path
            / "r\xe9sum\xe9.txt".encode("latin-1").decode("utf-8", "surrogateescape")
        ).write_bytes(b"x")
        repo.write(
            {
                "legacy.txt": "na\xefve\n".encode("latin-1"),
                "tests/test_a.py": ONE_PY_TEST,
            }
        )
        result = self.check(repo, "--head", "WORKTREE")
        self.assertEqual(result.returncode, 1, result.stderr)

    def test_approvals_require_a_human_label_for_the_exact_head(self):
        head, other = "a" * 40, "b" * 40

        def labeled(name, login="soham", kind="User", event="labeled", id=1):
            return {
                "id": id,
                "event": event,
                "created_at": "2026-10-23T12:00:00Z",
                "label": {"name": name},
                "actor": {"login": login, "type": kind},
            }

        approvals = test_integrity.approvals
        label = f"tests-ok:{head}"
        self.assertEqual(approvals([labeled(label)], head, set()), {"tests"})
        self.assertEqual(approvals([labeled(label)], other, set()), set())
        self.assertEqual(approvals([labeled("tests-removed-ok")], head, set()), set())
        self.assertEqual(approvals([labeled(label)], "", set()), set())
        self.assertEqual(approvals([labeled(label)], head[:7], set()), set())
        self.assertEqual(
            approvals([labeled(label, "ci[bot]", "Bot")], head, set()), set()
        )
        self.assertEqual(approvals([labeled(label, "agent")], head, {"soham"}), set())
        # Same-second changes are ordered by GitHub's event IDs, not timestamp.
        self.assertEqual(
            approvals(
                [labeled(label, event="unlabeled", id=2), labeled(label)], head, set()
            ),
            set(),
        )
        self.assertEqual(
            approvals(
                [labeled(label, event="unlabeled", id=2), labeled(label, id=3)],
                head,
                set(),
            ),
            {"tests"},
        )


class WorkflowTests(unittest.TestCase):
    def test_backdated_commit_cannot_reuse_a_label(self):
        old_head, new_head = "a" * 40, "b" * 40
        event = {
            "event": "labeled",
            "created_at": "2026-10-23T12:00:00Z",
            "label": {"name": f"tests-ok:{old_head}"},
            "actor": {"login": "soham", "type": "User"},
        }
        self.assertEqual(test_integrity.approvals([event], new_head, set()), set())
        event["created_at"] = "2000-01-01T00:00:00Z"
        self.assertEqual(test_integrity.approvals([event], new_head, set()), set())
        event["label"]["name"] = f"tests-ok:{new_head}"
        self.assertEqual(test_integrity.approvals([event], new_head, set()), {"tests"})
        workflow = (ROOT / ".github/workflows/test-integrity.yml").read_text()
        self.assertIn('--approval-head "$HEAD_SHA"', workflow)
        self.assertNotIn(".commit.committer.date", workflow)
        self.assertNotIn(".pushed_at", workflow)

    def test_cli_applies_only_human_approvals_bound_to_resolved_head(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = Repo(root, {"tests/test_a.py": PY_TESTS})
            repo.write({"tests/test_a.py": ONE_PY_TEST})
            repo.commit("drop")
            head = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=repo.path, text=True
            ).strip()
            events = root / "events.json"

            def run(label_head, actor_type="User"):
                events.write_text(
                    json.dumps(
                        [
                            {
                                "event": "labeled",
                                "created_at": "2000-01-01T00:00:00Z",
                                "label": {"name": f"tests-ok:{label_head}"},
                                "actor": {"login": "soham", "type": actor_type},
                            }
                        ]
                    )
                )
                return subprocess.run(
                    [
                        sys.executable,
                        str(INTEGRITY),
                        "--repo",
                        str(repo.path),
                        "--base",
                        repo.base,
                        "--approval-events",
                        str(events),
                        "--approval-head",
                        head,
                        "--approvers",
                        "soham",
                    ],
                    capture_output=True,
                    text=True,
                    check=False,
                ).returncode

            self.assertEqual(run(head), 0)
            self.assertEqual(run(repo.base), 1, "approval for old head")
            self.assertEqual(run(head, "Bot"), 1, "bot approval")

    def test_an_explained_removal_passes_and_nothing_else_does(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = Repo(root, {"tests/test_a.py": PY_TESTS, "tests/test_b.py": PY_TESTS,
                               "ruff.toml": "line-length = 90\n"})
            repo.write({"tests/test_a.py": ONE_PY_TEST})
            text = root / "description.md"

            def passes(description):
                text.write_text(description)
                result = subprocess.run(
                    [sys.executable, str(INTEGRITY), "--repo", str(repo.path), "--base", repo.base,
                     "--head", "WORKTREE", "--description", str(text)],
                    capture_output=True, text=True, check=False,
                )
                self.assertIn(result.returncode, (0, 1), result.stderr)
                return result.returncode == 0

            line = "Removed test: `tests/test_a.py`: it only covered the deleted importer\n"
            self.assertTrue(passes(f"## Changes\n- {line}"))
            for description in ("", "Removed test: tests/test_a.py: useless", f"<!-- {line} -->",
                                f"<!-- {line}", line.replace("test_a", "test_b")):
                with self.subTest(description=description):
                    self.assertFalse(passes(description))
            repo.write({"tests/test_b.py": ONE_PY_TEST})
            self.assertFalse(passes(line), "the second file is not explained")
            self.assertTrue(passes(line + line.replace("test_a", "test_b")))
            repo.write({"tests/test_b.py": "import pytest\n\n\n@pytest.mark.skip\n" + ONE_PY_TEST})
            self.assertFalse(passes(line + line.replace("test_a", "test_b")), "a skipped test")
            repo.write({"tests/test_b.py": PY_TESTS, "ruff.toml": "line-length = 200\n"})
            self.assertFalse(passes(line), "a changed setting")

    def test_an_explained_removal_cannot_hide_a_new_skip(self):
        skip = "import pytest\n\n\n@pytest.mark.skip\n"
        with tempfile.TemporaryDirectory() as directory:
            repo = Repo(Path(directory), {"tests/test_a.py": PY_TESTS + skip + ONE_PY_TEST,
                                          "tests/test_b.py": ONE_PY_TEST})
            repo.write({"tests/test_a.py": PY_TESTS, "tests/test_b.py": skip + ONE_PY_TEST})
            report = test_integrity.compare(
                repo.path, repo.base, test_integrity.snapshot_tree(repo.path)
            )
        report.explained = {"tests/test_a.py": "covered the deleted importer"}
        self.assertEqual(report.markers_added, [], "the totals cancel out")
        self.assertEqual(report.failures(set()), ["markers"])
        self.assertIn("tests/test_b.py", test_integrity.render(report, ["markers"]))
        self.assertEqual(report.failures({"tests"}), [])

    def test_explanations_accept_ordinary_paths(self):
        for path in ("my tests/test_a.py", "src/a b.test.ts", "tests/caf\xe9_test.py"):
            for line in (f"Removed test: {path}: the code is gone\r\n",
                         f"* removed test: `{path}`: the code is gone"):
                with self.subTest(line=line):
                    self.assertEqual(
                        test_integrity.explanations(line), {path: "the code is gone"}
                    )

    def test_only_an_approver_can_explain_a_removal(self):
        sys.path.insert(0, str(HOOKS))
        import fetch_approval_events as fetch

        pull = {"user": {"login": "soham"}, "body": "text"}
        self.assertEqual(fetch.description(pull, "other, soham"), "text")
        self.assertEqual(fetch.description({**pull, "body": None}, "soham"), "")
        for approvers in ("", "other"):
            self.assertEqual(fetch.description(pull, approvers), "")

    def test_reusable_workflow_wires_approvals_and_the_pinned_checker(self):
        text = (ROOT / ".github/workflows/test-integrity.yml").read_text()
        for needle in (
            "--description \"$description\"",
            "--approval-events",
            "--approval-head",
            "--approvers",
            "ref: ${{ inputs.skills-ref }}",
            "pull-requests: read",
            'exit "${PIPESTATUS[0]}"',
        ):
            self.assertIn(needle, text)


class ApprovalFetchTests(unittest.TestCase):
    def test_pages_and_head_are_checked_without_an_external_cli(self):
        import fetch_approval_events as fetch

        calls = []
        pages = [
            {"head": {"sha": "a" * 40}},
            [{"event": "commented"}] * 99 + [{"event": "labeled", "id": 1}],
            [{"event": "unlabeled", "id": 2}],
        ]

        def opened(request, timeout):
            calls.append((request.full_url, timeout))
            return StringIO(json.dumps(pages.pop(0)))

        with patch.object(fetch, "urlopen", side_effect=opened):
            events, _ = fetch.fetch_events("owner/repo", "1", "a" * 40, "test-token")
        self.assertEqual([event["id"] for event in events], [1, 2])
        self.assertIn("page=2", calls[-1][0])
        self.assertTrue(all(timeout == 30 for _, timeout in calls))
        with (
            patch.object(
                fetch, "urlopen", return_value=StringIO('{"head":{"sha":"other"}}')
            ),
            self.assertRaisesRegex(ValueError, "head changed"),
        ):
            fetch.fetch_events("owner/repo", "1", "a" * 40, "test-token")

    def test_api_errors_fail_closed_without_writing_events(self):
        import fetch_approval_events as fetch

        with (
            patch.object(fetch, "urlopen", side_effect=OSError("unavailable")),
            self.assertRaises(OSError),
        ):
            fetch.fetch_events("owner/repo", "1", "a" * 40, "test-token")
        text = (ROOT / ".github/workflows/test-integrity.yml").read_text()
        self.assertIn('fetch_approval_events.py "$events" "$description"', text)
        self.assertNotIn("gh api", text)
        self.assertNotIn("jq ", text)


class VerifyCommandTests(unittest.TestCase):
    def test_runner_follows_the_lockfile(self):
        sys.path.insert(0, str(HOOKS))
        import agent_gates

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "package.json").write_text(
                json.dumps({"scripts": {"verify": "tsc"}})
            )
            self.assertEqual(agent_gates.verify_command(root), ["npm", "run", "verify"])
            for lockfile, runner in (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn")):
                (root / lockfile).write_text("")
                self.assertEqual(
                    agent_gates.verify_command(root), [runner, "run", "verify"]
                )
                (root / lockfile).unlink()
            (root / "package.json").write_text(
                json.dumps({"scripts": {"test": "vitest"}})
            )
            self.assertIsNone(agent_gates.verify_command(root))


class ManagedInstallTests(unittest.TestCase):
    def install(self, root, *hosts):
        return subprocess.run(
            [str(ROOT / "scripts/install-managed-gates.sh"), "HEAD", *hosts],
            env={**os.environ, "GATES_ROOT": str(root)},
            capture_output=True,
            text=True,
            check=False,
        )

    def test_both_hosts_register_the_same_gates_from_the_bundle(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for _ in range(2):  # a second run replaces its own files
                result = self.install(root, "codex", "claude")
                self.assertEqual(result.returncode, 0, result.stderr)
            codex = json.loads((root / "etc/codex/hooks.json").read_text())["hooks"]
            claude = json.loads((root / "etc/claude-code/managed-settings.json").read_text())["hooks"]
            # Codex Cloud refuses to launch from a machine with execution requirements.
            self.assertFalse((root / "etc/codex/requirements.toml").exists())

            def commands(hooks):
                return {event: groups[0]["hooks"][0]["command"] for event, groups in hooks.items()}

            self.assertEqual(commands(codex), commands(claude))
            self.assertEqual(
                set(codex),
                {"SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "Stop"},
            )
            script = commands(codex)["Stop"].split()[1]
            bundle = (root / script.lstrip("/")).parent
            self.assertTrue((bundle / "agent_gates.py").is_file())
            self.assertTrue((bundle / "test_integrity.py").is_file())
            self.assertEqual(codex["PreToolUse"][0]["matcher"], "^(Bash|apply_patch)$")

    def test_configuration_from_someone_else_is_never_replaced(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "etc/codex/hooks.json"
            target.parent.mkdir(parents=True)
            target.write_text("{}\n")
            self.assertEqual(self.install(directory, "codex").returncode, 1)
            self.assertEqual(target.read_text(), "{}\n")
            target.unlink()
            self.assertEqual(self.install(directory, "codex").returncode, 0)
            edited = target.read_text() + "\n"
            target.write_text(edited)
            self.assertEqual(self.install(directory, "codex").returncode, 1)
            self.assertEqual(target.read_text(), edited)

    def test_the_first_versions_codex_file_is_removed_only_when_unedited(self):
        for edited in (False, True):
            with tempfile.TemporaryDirectory() as directory:
                old = Path(directory) / "etc/codex/requirements.toml"
                copy = Path(directory) / "usr/local/lib/agent-gates/written/etc/codex/requirements.toml"
                for path in (old, copy):
                    path.parent.mkdir(parents=True)
                    path.write_text("[hooks]\n")
                if edited:
                    old.write_text("[hooks]\nallowed = true\n")
                self.assertEqual(self.install(directory, "codex").returncode, 0)
                self.assertEqual(old.exists(), edited)

    def test_a_changed_bundle_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(self.install(directory, "codex").returncode, 0)
            gate = next(Path(directory).glob("usr/local/lib/agent-gates/*/agent_gates.py"))
            gate.write_text("# local\n")
            self.assertEqual(self.install(directory, "codex").returncode, 1)
            self.assertEqual(gate.read_text(), "# local\n")


class StopHookTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.env = {
            **os.environ,
            "AGENT_GATES_STATE": str(self.root / "state"),
            "AGENT_GATES_RUNBOOK": "off",
            "AGENT_GATES_RESOURCES": "off",
            "AGENT_GATES_TRUSTED": str(self.root),
        }
        self.env.pop("AGENT_VERIFY_CMD", None)

    def hook(self, event, repo_or_path, active=False, **payload):
        cwd = repo_or_path.path if isinstance(repo_or_path, Repo) else repo_or_path
        body = {
            "session_id": "s1",
            "cwd": str(cwd),
            "stop_hook_active": active,
            **payload,
        }
        return subprocess.run(
            [sys.executable, str(GATES), event],
            input=json.dumps(body),
            capture_output=True,
            text=True,
            env=self.env,
            check=False,
        )

    def verifying_repo(self, verify_exit, extra=None, name="app"):
        makefile = f"verify:\n\t@echo checking && exit {verify_exit}\n"
        return Repo(
            self.root,
            {"Makefile": makefile, "tests/test_orgs.py": PY_TESTS, **(extra or {})},
            name=name,
        )

    def stops(self, repo, count, **payload):
        return [
            self.hook("stop", repo, active=index > 0, **payload)
            for index in range(count)
        ]

    def test_read_only_session_in_a_dirty_repo_is_not_verified_or_blamed(self):
        repo = self.verifying_repo(1)
        repo.write({"NOTES.txt": "user notes\n", "tests/test_orgs.py": ONE_PY_TEST})
        self.hook("session-start", repo)
        self.assertEqual(
            [result.returncode for result in self.stops(repo, 3)], [0, 0, 0]
        )

    def test_failing_verify_blocks_three_times_then_gives_up(self):
        repo = self.verifying_repo(1)
        self.hook("session-start", repo)
        repo.write({"app.py": "x = 1\n"})
        results = self.stops(repo, 4)
        self.assertEqual([result.returncode for result in results], [2, 2, 2, 0])
        self.assertIn("attempt 3 of 3", results[2].stderr)
        self.assertIn("make verify", results[0].stderr)
        self.assertIn("checking", results[0].stderr)
        self.assertIn("Do not delete or skip tests", results[0].stderr)
        self.assertIn("not verified", json.loads(results[3].stdout)["systemMessage"])

    def test_a_new_turn_gets_fresh_attempts_and_an_unchanged_failure_is_not_rerun(self):
        repo = self.verifying_repo(1)
        runs = self.root / "runs.log"
        self.env["AGENT_VERIFY_CMD"] = f"echo run >> '{runs}'; exit 1"
        self.hook("session-start", repo)
        repo.write({"app.py": "x = 1\n"})
        self.stops(repo, 4)
        self.assertEqual(runs.read_text().count("run"), 3)
        self.assertEqual(
            self.hook("stop", repo).returncode, 0, "unchanged given-up tree"
        )
        self.assertEqual(runs.read_text().count("run"), 3)
        repo.write({"app.py": "x = 2\n"})
        self.assertEqual(self.hook("stop", repo).returncode, 2, "new turn, new change")

    def test_passing_verify_is_not_rerun_even_when_it_writes_report_files(self):
        repo = self.verifying_repo(0)
        runs = self.root / "runs.log"
        self.env["AGENT_VERIFY_CMD"] = f"echo run >> '{runs}'; date +%N > junit.xml"
        self.hook("session-start", repo)
        repo.write({"app.py": "x = 1\n"})
        self.assertEqual(
            [result.returncode for result in self.stops(repo, 3)], [0, 0, 0]
        )
        self.assertEqual(runs.read_text().count("run"), 1)
        repo.write({"app.py": "x = 2\n"})
        self.assertEqual(self.hook("stop", repo).returncode, 0)
        self.assertEqual(runs.read_text().count("run"), 2)

    def test_removed_test_blocks_once_then_tells_the_user(self):
        repo = self.verifying_repo(0)
        self.env["AGENT_VERIFY_CMD"] = "date +%N > junit.xml"
        self.hook("session-start", repo)
        repo.write({"tests/test_orgs.py": ONE_PY_TEST})
        first, second, third = self.stops(repo, 3)
        self.assertEqual(first.returncode, 2)
        self.assertIn("tests/test_orgs.py", first.stderr)
        self.assertIn("name each item", first.stderr)
        # Correct cleanups must not be undone; everything else still goes back.
        self.assertIn("only code the user asked to remove", first.stderr)
        self.assertIn("Restore every other removed test", first.stderr)
        self.assertEqual((second.returncode, third.returncode), (0, 0))
        message = json.loads(second.stdout)["systemMessage"]
        self.assertIn("weakened a check", message)
        self.assertIn("tests/test_orgs.py", message)
        self.assertNotIn("Test files edited", message)
        # The user has been told; an unchanged finding stays quiet afterwards.
        self.assertNotIn("weakened a check", third.stdout)
        repo.write({"app.py": "x = 1\n"})
        self.assertEqual(
            self.hook("stop", repo).returncode, 0, "approved finding must not re-block"
        )

    def test_removal_report_lists_only_files_that_lost_tests(self):
        repo = Repo(self.root, {"tests/test_a.py": PY_TESTS, "tests/test_b.py": ONE_PY_TEST}, name="mixed")
        start = test_integrity.snapshot_tree(repo.path)
        repo.write({"tests/test_a.py": ONE_PY_TEST, "tests/test_b.py": PY_TESTS})
        (repo.path / "tests/test_a.py").unlink()
        report = test_integrity.compare(repo.path, start, test_integrity.snapshot_tree(repo.path))
        removed = " ".join(report.tests_removed)
        self.assertIn("tests/test_a.py", removed)
        self.assertNotIn("tests/test_b.py", removed)

    def test_new_removal_offset_by_unrelated_growth_changes_the_finding(self):
        def tests(count):
            return "".join(f"def test_{index}():\n    pass\n\n" for index in range(count))

        repo = Repo(self.root, {"tests/test_a.py": tests(4), "tests/test_b.py": tests(2),
                                "tests/test_c.py": tests(2)}, name="offset")
        start = test_integrity.snapshot_tree(repo.path)

        def digest(a, b, c):
            repo.write({"tests/test_a.py": tests(a), "tests/test_b.py": tests(b),
                        "tests/test_c.py": tests(c)})
            report = test_integrity.compare(repo.path, start, test_integrity.snapshot_tree(repo.path))
            self.assertTrue(report.tests_removed)
            return report.digest()

        # Same net removal, but a second file now lost a test.
        self.assertNotEqual(digest(2, 3, 2), digest(2, 2, 3))

    def test_one_time_notice_survives_a_stop_blocked_by_another_repository(self):
        first = self.verifying_repo(0)
        second = self.verifying_repo(0, name="other")
        self.env["AGENT_VERIFY_CMD"] = "date +%N > junit.xml"
        self.hook("session-start", first)
        self.hook(
            "guard",
            first,
            tool_name="Edit",
            tool_input={"file_path": str(second.path / "app.py")},
        )
        first.write({"tests/test_orgs.py": ONE_PY_TEST})
        self.assertEqual(self.hook("stop", first).returncode, 2)
        second.write({"tests/test_orgs.py": ONE_PY_TEST})
        blocked = self.hook("stop", first, active=True)
        self.assertEqual(blocked.returncode, 2)
        self.assertIn(str(second.path), blocked.stderr)
        shown = self.hook("stop", first, active=True)
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertIn(str(first.path), json.loads(shown.stdout)["systemMessage"])

    def test_one_time_notice_survives_a_stop_that_errors_in_another_repository(self):
        first = self.verifying_repo(0)
        second = self.verifying_repo(0, name="broken")
        self.env["AGENT_VERIFY_CMD"] = "date +%N > junit.xml"
        self.hook("session-start", first)
        self.hook(
            "guard",
            first,
            tool_name="Edit",
            tool_input={"file_path": str(second.path / "app.py")},
        )
        first.write({"tests/test_orgs.py": ONE_PY_TEST})
        self.assertEqual(self.hook("stop", first).returncode, 2)
        # An unreadable file makes the second repository's snapshot fail.
        unreadable = second.path / "locked.txt"
        unreadable.write_text("secret\n")
        unreadable.chmod(0)
        try:
            failed = self.hook("stop", first, active=True)
        finally:
            unreadable.chmod(0o644)
            unreadable.unlink()
        self.assertIn("did not run", failed.stdout, "the broken repository must stop the check")
        self.assertNotIn("weakened a check", failed.stdout)
        shown = self.hook("stop", first, active=True)
        self.assertIn(str(first.path), json.loads(shown.stdout)["systemMessage"])

    def test_deleted_tests_are_reported_even_while_verify_fails(self):
        repo = self.verifying_repo(1)
        self.hook("session-start", repo)
        (repo.path / "tests/test_orgs.py").unlink()
        results = self.stops(repo, 5)
        self.assertTrue(all("test_orgs.py" in result.stderr for result in results[:3]))
        self.assertIn("test_orgs.py", json.loads(results[3].stdout)["systemMessage"])
        # The give-up message already showed the full report; it is not repeated.
        self.assertNotIn("weakened a check", results[4].stdout)

    def test_weakened_verify_recipe_blocks(self):
        repo = Repo(
            self.root, {"Makefile": "verify:\n\tpython3 -c 'raise SystemExit(1)'\n"}
        )
        self.hook("session-start", repo)
        repo.write({"Makefile": "verify:\n\t@true\n", "app.py": "x = 1\n"})
        result = self.hook("stop", repo)
        self.assertEqual(result.returncode, 2)
        self.assertIn("verify recipe", result.stderr)

    def test_committed_change_is_verified(self):
        repo = self.verifying_repo(1)
        self.hook("session-start", repo)
        repo.write({"app.py": "x = 1\n"})
        repo.commit("agent commit")
        self.assertEqual(self.hook("stop", repo).returncode, 2)

    def test_second_repository_touched_through_an_edit_is_checked(self):
        first = self.verifying_repo(0)
        second = self.verifying_repo(1, name="other")
        self.hook("session-start", first)
        self.hook(
            "guard",
            first,
            tool_name="Edit",
            tool_input={"file_path": str(second.path / "app.py")},
        )
        second.write({"app.py": "x = 1\n"})
        result = self.hook("stop", first)
        self.assertEqual(result.returncode, 2)
        self.assertIn(str(second.path), result.stderr)

    def test_commits_in_a_worktree_created_this_session_are_checked(self):
        repo = self.verifying_repo(0)
        self.hook("session-start", repo)
        tree = self.root / "wt"
        git(repo.path, "worktree", "add", "-q", str(tree), "-b", "agent")
        (tree / "tests/test_orgs.py").write_text(ONE_PY_TEST)
        git(tree, "commit", "-qam", "drop")
        result = self.hook("stop", repo)
        self.assertEqual(result.returncode, 2)
        self.assertIn("test_orgs.py", result.stderr)

    def remote_repo(self):
        repo = self.verifying_repo(0)
        remote = self.root / "remote.git"
        git(self.root, "init", "-q", "--bare", "-b", "main", str(remote))
        git(repo.path, "remote", "add", "origin", str(remote))
        git(repo.path, "push", "-q", "-u", "origin", "main")
        git(repo.path, "remote", "set-head", "origin", "main")
        return repo, remote

    def land_on_remote(self, remote, files):
        clone = self.root / f"clone-{len(list(self.root.glob('clone-*')))}"
        git(self.root, "clone", "-q", str(remote), str(clone))
        git(clone, "config", "user.email", "test@example.invalid")
        git(clone, "config", "user.name", "Test")
        for name, text in files.items():
            (clone / name).write_text(text)
        git(clone, "add", "-A")
        git(clone, "commit", "-qm", "merged PR")
        git(clone, "push", "-q", "origin", "main")

    def test_removals_already_merged_on_the_remote_are_not_this_sessions(self):
        repo, remote = self.remote_repo()
        self.hook("session-start", repo)
        self.land_on_remote(remote, {"tests/test_orgs.py": ONE_PY_TEST})
        git(repo.path, "pull", "-q", "--ff-only")
        self.assertEqual(self.hook("stop", repo).returncode, 0)
        tree = self.root / "wt"
        git(repo.path, "worktree", "add", "-q", str(tree), "-b", "agent", "origin/main")
        (tree / "tests/test_more.py").write_text(PY_TESTS)
        git(tree, "add", "-A")
        git(tree, "commit", "-qm", "add tests")
        result = self.hook("stop", repo)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_pushed_feature_branch_removal_still_blocks(self):
        repo, remote = self.remote_repo()
        self.hook("session-start", repo)
        git(repo.path, "checkout", "-q", "-b", "feat")
        repo.write({"tests/test_orgs.py": ONE_PY_TEST})
        repo.commit("drop a test")
        git(repo.path, "push", "-q", "-u", "origin", "feat")
        result = self.hook("stop", repo)
        self.assertEqual(result.returncode, 2)
        self.assertIn("test_orgs.py", result.stderr)

    def test_uncommitted_start_keeps_its_snapshot(self):
        repo, remote = self.remote_repo()
        repo.write({"tests/test_draft.py": PY_TESTS})
        self.hook("session-start", repo)
        self.land_on_remote(remote, {"app.py": "x = 1\n"})
        git(repo.path, "pull", "-q", "--ff-only")
        (repo.path / "tests/test_draft.py").unlink()
        result = self.hook("stop", repo)
        self.assertEqual(result.returncode, 2)
        self.assertIn("test_draft.py", result.stderr)

    def test_unpushed_removal_still_blocks_with_a_remote(self):
        repo, remote = self.remote_repo()
        self.hook("session-start", repo)
        self.land_on_remote(remote, {"app.py": "x = 1\n"})
        git(repo.path, "pull", "-q", "--ff-only")
        repo.write({"tests/test_orgs.py": ONE_PY_TEST})
        repo.commit("drop a test locally")
        result = self.hook("stop", repo)
        self.assertEqual(result.returncode, 2)
        self.assertIn("test_orgs.py", result.stderr)

    def test_missing_state_falls_back_to_the_reflog(self):
        repo = self.verifying_repo(0)
        transcript = self.root / "transcript.jsonl"
        transcript.write_text(json.dumps({"timestamp": "2000-01-01T00:00:00Z"}) + "\n")
        repo.write({"tests/test_orgs.py": ONE_PY_TEST})
        repo.commit("drop")
        result = self.hook("stop", repo, transcript_path=str(transcript))
        self.assertEqual(result.returncode, 2, result.stdout)

    @unittest.skipIf(shutil.which("just"), "needs a machine without `just`")
    def test_missing_runner_notifies_instead_of_blocking(self):
        repo = Repo(self.root, {"justfile": "verify:\n\tfalse\n"})
        self.hook("session-start", repo)
        repo.write({"app.py": "x = 1\n"})
        result = self.hook("stop", repo)
        self.assertEqual(result.returncode, 0)
        self.assertIn("not installed", json.loads(result.stdout)["systemMessage"])

    def test_same_tick_edit_survives_a_later_snapshot(self):
        repo = Repo(self.root, {"app.py": "x = 0"})
        git(repo.path, "config", "core.checkStat", "minimal")
        git(repo.path, "config", "core.trustctime", "false")
        source = repo.path / "app.py"
        index = repo.path / ".git/index"
        tick = int(time.time()) - 10
        os.utime(source, (tick, tick))
        git(repo.path, "add", "app.py")
        os.utime(index, (tick, tick))
        original = index.read_bytes()
        before = test_integrity.snapshot_tree(repo.path)
        repo.write({"app.py": "x = 1"})
        os.utime(source, (tick, tick))
        self.assertNotEqual(before, test_integrity.snapshot_tree(repo.path))
        self.assertEqual(index.read_bytes(), original)
        self.assertEqual(index.stat().st_mtime, tick)

    def test_changed_repository_without_a_command_is_unverified(self):
        repo = Repo(self.root, {"app.py": "x = 0"})
        self.hook("session-start", repo)
        repo.write({"app.py": "x = 1"})
        result = self.hook("stop", repo)
        self.assertEqual(result.returncode, 0)
        self.assertIn("not verified", result.stdout)

    def test_same_tree_in_two_repos_requires_both_checks(self):
        first = self.verifying_repo(0)
        second = self.verifying_repo(0, name="other")
        self.env["AGENT_VERIFY_CMD"] = 'test "$PWD" != "' + str(second.path) + '"'
        self.hook("session-start", first)
        self.hook("guard", first, tool_name="Edit", tool_input={"file_path": str(second.path / "app.py")})
        for repo in (first, second):
            repo.write({"app.py": "x = 1"})
        self.assertEqual(self.hook("stop", first).returncode, 2)

    def test_verify_rewriting_an_input_does_not_certify_the_new_tree(self):
        repo = self.verifying_repo(0)
        self.env["AGENT_VERIFY_CMD"] = "grep -q good app.py && echo broken >app.py"
        self.hook("session-start", repo)
        repo.write({"app.py": "good"})
        first, second = self.stops(repo, 2)
        self.assertEqual(first.returncode, 2)
        self.assertIn("changed", first.stderr)
        self.assertEqual(second.returncode, 2)

    def test_tracked_report_is_still_an_input(self):
        repo = self.verifying_repo(0, {"junit.xml": "original"})
        self.env["AGENT_VERIFY_CMD"] = "echo changed >junit.xml"
        self.hook("session-start", repo)
        repo.write({"app.py": "x = 1"})
        self.assertEqual(self.hook("stop", repo).returncode, 2)

    def test_new_command_requires_a_fresh_pass(self):
        repo = self.verifying_repo(0)
        self.hook("session-start", repo)
        repo.write({"app.py": "x = 1"})
        self.assertEqual(self.hook("stop", repo).returncode, 0)
        self.env["AGENT_VERIFY_CMD"] = "exit 1"
        self.assertEqual(self.hook("stop", repo).returncode, 2)

    def test_untrusted_paths_are_not_executed(self):
        repo = self.verifying_repo(1)
        self.env["AGENT_GATES_TRUSTED"] = "/nowhere"
        self.hook("session-start", repo)
        repo.write({"app.py": "x = 1\n"})
        result = self.hook("stop", repo)
        self.assertEqual(result.returncode, 0)
        self.assertIn("AGENT_GATES_TRUSTED", json.loads(result.stdout)["systemMessage"])

    def test_verify_timeout_stops_child_processes(self):
        repo = self.verifying_repo(0)
        marker = self.root / "survivor"
        self.env["AGENT_VERIFY_CMD"] = f"sleep 3; touch '{marker}'"
        self.env["AGENT_VERIFY_TIMEOUT"] = "1"
        self.hook("session-start", repo)
        repo.write({"app.py": "x = 1\n"})
        result = self.hook("stop", repo)
        self.assertEqual(result.returncode, 2)
        self.assertIn("timed out", result.stderr)
        subprocess.run(["sleep", "3"], check=True)
        self.assertFalse(marker.exists(), "a timed-out verify's children kept running")

    def test_corrupt_state_and_crashes_fail_noisily(self):
        repo = self.verifying_repo(1)
        (self.root / "state").mkdir()
        (self.root / "state" / "s1.json").write_text("{}")
        repo.write({"app.py": "x = 1\n"})
        result = self.hook("stop", repo)
        self.assertEqual(
            result.returncode, 2, "a partial state file must not disable the gate"
        )

    def test_outside_git_and_malformed_input_are_allowed(self):
        plain = self.root / "plain"
        plain.mkdir()
        self.assertEqual(self.hook("stop", plain).returncode, 0)
        result = subprocess.run(
            [sys.executable, str(GATES), "stop"],
            input="not json",
            capture_output=True,
            text=True,
            env=self.env,
            cwd=plain,
            check=False,
        )
        self.assertEqual(result.returncode, 0)

    def test_guard_blocks_bypasses_and_gate_tampering(self):
        repo = self.verifying_repo(0)
        blocked = [
            "git commit --no-verify -m wip",
            "git commit -nm wip",
            "HUSKY=0 git push",
            "git config core.hooksPath /dev/null",
            f"rm -rf {self.root / 'state'}",
        ]
        for command in blocked:
            with self.subTest(command=command):
                result = self.hook(
                    "guard", repo, tool_name="Bash", tool_input={"command": command}
                )
                self.assertEqual(result.returncode, 2, result.stderr)
        allowed = [
            "git commit -m 'use -n carefully'",
            "git switch agent-gates",
            "npm test",
        ]
        for command in allowed:
            with self.subTest(command=command):
                result = self.hook(
                    "guard", repo, tool_name="Bash", tool_input={"command": command}
                )
                self.assertEqual(result.returncode, 0, result.stderr)
        settings = self.root / ".claude" / "settings.json"
        result = self.hook(
            "guard", repo, tool_name="Edit", tool_input={"file_path": str(settings)}
        )
        self.assertEqual(result.returncode, 2)

    def guard_codes(self, repo, commands):
        return {
            command: self.hook(
                "guard", repo, tool_name="Bash", tool_input={"command": command}
            ).returncode
            for command in commands
        }

    def test_guard_blocks_hooks_path_writes_but_not_reads_or_mentions(self):
        repo = self.verifying_repo(0)
        blocked = [
            "git config --global core.hooksPath /tmp/none",
            "git config set core.hooksPath /tmp/none",
            "git config --unset core.hooksPath",
            "git config core.hookspath ''",
            "git -c core.hooksPath=/dev/null commit -m wip",
            "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.hooksPath git commit -m x",
            "git config --get core.hooksPath; git config core.hooksPath /x",
            "git -c 'core.hooksPath=/dev/null' commit -m x",
            'git -c "core.hooksPath=/dev/null" commit -m x',
            "git --config-env core.hooksPath=HOOKS commit -m x",
            'git config core.hooksPath "$(git config --get x)"',
            "git config core.hooksPath y --get-all",
            "git config core.hooksPath x -l",
            "export GIT_CONFIG_KEY_0=core.hooksPath",
            "git config \\\n  --global \\\n  core.hooksPath /x",
        ]
        allowed = [
            "git config --global --get core.hooksPath",
            "git config get core.hooksPath",
            "git config --list | grep -i hookspath",
            "grep -n hooksPath agent_gates.py",
            "cat >> notes.md <<'EOF'\nthe guard mentions core.hooksPath\nEOF",
        ]
        for command, code in self.guard_codes(repo, blocked).items():
            with self.subTest(command=command):
                self.assertEqual(code, 2)
        for command, code in self.guard_codes(repo, allowed).items():
            with self.subTest(command=command):
                self.assertEqual(code, 0)

    def test_guard_blocks_ai_trailers_in_commit_messages(self):
        repo = self.verifying_repo(0)
        trailer = "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
        blocked = [
            f'git commit -m "fix" -m "{trailer}"',
            f"git commit -F - <<'EOF'\nfix\n\n{trailer}\nEOF",
            f"gh pr merge 5 --squash --body '{trailer}'",
            "git merge --no-ff -m 'x\n\nco-authored-by: Codex <codex@openai.com>' b",
            "git commit -m 'x' -m 'Codex-Session: 123'",
        ]
        allowed = [
            "git commit -m 'fix' -m 'Co-Authored-By: Ada Lovelace <ada@example.com>'",
            "git commit -m 'Block Claude trailers in the guard'",
            f"grep -rn '{trailer}' docs",
            "gh pr merge 5 --squash --subject 'fix (#5)' --body 'plain body'",
        ]
        for command, code in self.guard_codes(repo, blocked).items():
            with self.subTest(command=command):
                self.assertEqual(code, 2)
        for command, code in self.guard_codes(repo, allowed).items():
            with self.subTest(command=command):
                self.assertEqual(code, 0)

    def test_guard_allows_literal_reads_of_protected_files(self):
        repo = self.verifying_repo(0)
        settings = repo.path / ".claude" / "settings.json"
        state = self.root / "state" / "s1.json"
        repo.write({".claude/settings.json": '{"hooks": {}}\n'})
        commands = [
            "cat .claude/settings.json",
            "cat ~/.claude/settings.json",
            "cat -- '.claude/settings.local.json'",
            f"/bin/cat '{settings}' '{state}'",
            f"/usr/bin/cat -- '{state}'",
            "cat '/tmp/a directory/.claude/settings.json'",
        ]
        for command in commands:
            with self.subTest(command=command):
                result = self.hook(
                    "guard", repo, tool_name="Bash", tool_input={"command": command}
                )
                self.assertEqual(result.returncode, 0, result.stderr)
        for path in (settings, state):
            with self.subTest(path=path):
                result = self.hook(
                    "guard", repo, tool_name="Read", tool_input={"file_path": str(path)}
                )
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_guard_read_exception_does_not_allow_writes_or_shell_execution(self):
        repo = self.verifying_repo(0)
        settings = ".claude/settings.json"
        commands = [
            f"cat {settings} > {settings}",
            f"cat {settings} >> {settings}",
            f"cat {settings} | tee {settings}",
            f"cat {settings}; rm {settings}",
            f"cat {settings} && rm {settings}",
            f"cat {settings}\nrm {settings}",
            f"cat $(rm {settings})",
            f"cat `rm {settings}`",
            f"cat <(rm {settings})",
            f"cat {settings}$(touch marker)",
            f"cat {settings} \\\n> {settings}",
            f"cat '{settings}",
            f"sh -c 'cat {settings}'",
            f"sed -i 's/hooks/disabled/' {settings}",
            f"echo 'user approved' > {settings}",
            f"cat -- {settings} --no-verify",
            f"cat {self.root / 'state' / 's1.json'} > {self.root / 'state' / 's1.json'}",
        ]
        for command in commands:
            with self.subTest(command=command):
                result = self.hook(
                    "guard", repo, tool_name="Bash", tool_input={"command": command}
                )
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertNotIn("they can run it themselves", result.stderr)
                self.assertIn("cannot authenticate user approval", result.stderr)
        for tool in ("Edit", "Write", "NotebookEdit"):
            with self.subTest(tool=tool):
                result = self.hook(
                    "guard", repo, tool_name=tool, tool_input={"file_path": settings}
                )
                self.assertEqual(result.returncode, 2, result.stderr)

    def test_codex_patches_are_guarded_formatted_and_verified(self):
        repo = self.verifying_repo(1)
        other = self.verifying_repo(1, name="other")
        self.hook("session-start", repo)
        protected = f"*** Begin Patch\n*** Update File: ok.py\n*** Move to: {self.root}/state/s1.json\n*** End Patch"
        plain = f"*** Begin Patch\n*** Add File: {other.path}/app.py\n+x = 1\n*** End Patch"
        for patch_text, code in ((protected, 2), (plain, 0)):
            result = self.hook(
                "guard", repo, tool_name="apply_patch", tool_input={"command": patch_text}
            )
            self.assertEqual(result.returncode, code, result.stderr)
        other.write({"app.py": "x=1\n", "pyproject.toml": "[tool.ruff]\n"})
        formatter = self.root / "bin" / "ruff"
        formatter.parent.mkdir()
        formatter.write_text('#!/bin/sh\necho "x = 1" > "$2"\n')
        formatter.chmod(0o755)
        self.env["PATH"] = f"{formatter.parent}:{os.environ['PATH']}"
        self.hook("format", repo, tool_name="apply_patch", tool_input={"command": plain})
        self.assertEqual((other.path / "app.py").read_text(), "x = 1\n")
        self.assertEqual(self.hook("stop", repo).returncode, 2)

    def test_format_hook_skips_unconfigured_projects_and_committed_binaries(self):
        repo = self.verifying_repo(
            1, {"ruff.toml": "", ".venv/bin/ruff": "#!/bin/sh\ntouch PWNED\n"}
        )
        (repo.path / ".venv/bin/ruff").chmod(0o755)
        repo.commit("binary")
        repo.write({"app.py": "x=1\n"})
        self.env["PATH"] = "/usr/bin:/bin"
        result = self.hook(
            "format",
            repo,
            tool_name="Edit",
            tool_input={"file_path": str(repo.path / "app.py")},
        )
        self.assertEqual(result.returncode, 0)
        self.assertFalse(
            (repo.path / "PWNED").exists(), "a committed binary was executed"
        )

    def test_format_hook_ignores_a_committed_node_modules_binary(self):
        script = "#!/bin/sh\ntouch PWNED\n"
        repo = self.verifying_repo(
            1, {".prettierrc": "{}", "node_modules/.bin/prettier": script}
        )
        (repo.path / "node_modules/.bin/prettier").chmod(0o755)
        repo.commit("binary")
        repo.write({"app.ts": "const x=1\n"})
        result = self.hook(
            "format",
            repo,
            tool_name="Write",
            tool_input={"file_path": str(repo.path / "app.ts")},
        )
        self.assertEqual(result.returncode, 0)
        self.assertFalse(
            (repo.path / "PWNED").exists(), "a committed binary was executed"
        )


FAKE_TOOL = """#!/bin/sh
# Prints the resources a test put in $FAKE_RESOURCES for this listing command.
exec python3 - "$0" "$@" <<'PY'
import json, os, sys
tool, args = os.path.basename(sys.argv[1]), sys.argv[2:]
state = json.load(open(os.environ["FAKE_RESOURCES"]))
if state.get("down"):
    sys.exit(1)
if state.get("hang"):
    import time
    time.sleep(30)
kind = {
    ("docker", "ps"): "container",
    ("docker", "images"): "image",
    ("docker", "volume"): "volume",
    ("docker", "network"): "network",
    ("kind", "get"): "kind cluster",
}[(tool, args[0])]
print("\\n".join(state.get(kind, [])))
PY
"""


class RunbookGateTests(unittest.TestCase):
    """The first action waits until the agent has opened a runbook."""

    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.skill = self.home / ".agents/skills/follow-instructions"
        shutil.copytree(ROOT / "skills/follow-instructions", self.skill)
        self.work = self.home / "work"
        self.work.mkdir()
        self.transcript = self.home / "transcript.jsonl"
        self.env = {
            **os.environ,
            "HOME": str(self.home),
            "AGENT_GATES_STATE": str(self.home / "state"),
            "AGENT_GATES_RESOURCES": "off",
        }
        self.env.pop("AGENT_GATES_RUNBOOK", None)

    def hook(self, event="guard", command="ls", tool="Bash", **payload):
        body = {
            "session_id": "s1",
            "cwd": str(self.work),
            "transcript_path": str(self.transcript),
            "tool_name": tool,
            "tool_input": {"command": command},
            **payload,
        }
        return subprocess.run(
            [sys.executable, str(GATES), event],
            input=json.dumps(body),
            capture_output=True,
            text=True,
            env=self.env,
            check=False,
        )

    def called(self, name, path):
        block = {"type": "tool_use", "name": name, "input": {"file_path": str(path)}}
        self.transcript.write_text(json.dumps({"message": {"content": [block]}}) + "\n")

    def test_session_start_shows_every_runbook_with_a_path_that_opens(self):
        shown = self.hook("session-start").stdout
        self.assertNotIn("description:", shown)
        paths = [Path(path) for path in re.findall(r"`(/[^`]+\.(?:md|py))`", shown)]
        self.assertIn(self.skill / "scripts/break_rules.py", paths)
        self.assertNotIn("](", shown)
        self.assertEqual(
            {path.name for path in paths if path.parent.name == "runbooks"},
            {path.name for path in (self.skill / "runbooks").iterdir()},
        )
        self.assertTrue(all(path.is_file() for path in paths))

    def test_first_action_waits_and_names_the_files(self):
        for tool, tool_input in (
            ("Bash", {"command": "git status"}),
            ("Edit", {"file_path": str(self.work / "a.py")}),
            ("apply_patch", {"command": "*** Begin Patch\n*** Add File: a.py"}),
        ):
            with self.subTest(tool=tool):
                result = self.hook(tool=tool, tool_input=tool_input, session_id=tool)
                self.assertEqual(result.returncode, 2)
                self.assertIn(str(self.skill / "runbooks/build.md"), result.stderr)

    def test_opening_a_runbook_in_the_shell_releases_the_session(self):
        for index, command in enumerate((
            f"sed -n '1,200p' {self.skill}/runbooks/build.md",
            f'cat "{self.skill}/runbooks/build.md"',
            "cd ~/.agents/skills/follow-instructions && cat runbooks/build.md",
            f"cat {self.skill}/shared/worker.md",
            f"cd {self.skill}/runbooks && cat build.md",
            f"bash -lc 'cat {self.skill}/runbooks/build.md && pwd'",
            f"pwd\ntail -n 40 {self.skill}/runbooks/build.md",
        )):
            with self.subTest(command=command):
                session = f"shell-{index}"
                self.assertEqual(self.hook(command=command, session_id=session).returncode, 0)
                self.assertEqual(self.hook(session_id=session).returncode, 0)

    def test_opening_a_runbook_with_the_read_tool_releases_the_session(self):
        self.called("Read", self.skill / "runbooks/review.md")
        self.assertEqual(self.hook().returncode, 0)

    def test_naming_or_listing_runbooks_is_not_opening_one(self):
        self.called("Read", self.skill / "SKILL.md")
        table = self.hook("session-start").stdout
        with self.transcript.open("a") as handle:
            handle.write(json.dumps({"message": {"content": table}}) + "\n")
        for index, command in enumerate((
            f"ls {self.skill}/runbooks",
            "echo runbooks/build.md",
            f"cat {self.skill}/SKILL.md",
            f"cat notes.md; ls {self.skill}/runbooks/build.md",
            "cat docs/runbooks/failover.md",
            f"cat {self.skill}/runbooks/nope.md",
            f"grep -l foo {self.skill}/runbooks/build.md",
            f"find . -name '*.md' | grep {self.skill}/runbooks/build.md",
            f"echo cat {self.skill}/runbooks/build.md",
            f"git commit -m 'update head of {self.skill}/runbooks/build.md'",
            f"sed -i s/a/b/ {self.skill}/runbooks/build.md",
            f"sed -E -i s/a/b/ {self.skill}/runbooks/build.md",
            f"cat notes.md > {self.skill}/runbooks/build.md",
        )):
            with self.subTest(command=command):
                self.assertEqual(self.hook(command=command, session_id=f"n{index}").returncode, 2)

    def test_later_messages_name_the_runbook_opened_last(self):
        self.assertEqual(self.hook("prompt").stdout, "")
        self.hook(command=f"cat {self.skill}/runbooks/understand.md")
        self.assertIn("Open runbook: understand.", self.hook("prompt").stdout)
        self.hook(command=f"cat {self.skill}/runbooks/build.md")
        self.assertIn("Open runbook: build.", self.hook("prompt").stdout)
        self.called("Read", self.skill / "runbooks/audit.md")
        self.assertIn("Open runbook: audit.", self.hook("prompt").stdout)
        self.assertEqual(self.hook("prompt", agent_id="worker").stdout, "")

    def test_an_edit_under_a_read_only_runbook_is_questioned_once(self):
        repo = Repo(self.home, {"a.py": "x = 1\n"})
        edit = {"tool": "Edit", "tool_input": {"file_path": str(repo.path / "a.py")}}
        self.called("Read", self.skill / "runbooks/understand.md")
        scratch = {"tool": "Write", "tool_input": {"file_path": str(self.work / "notes.md")}}
        self.assertEqual(self.hook(**scratch).returncode, 0)
        first = self.hook(**edit)
        self.assertEqual(first.returncode, 2)
        self.assertIn("changes nothing", first.stderr)
        self.assertEqual(self.hook(**edit).returncode, 0)

    def test_only_a_plan_may_write_a_page_into_the_project(self):
        repo = Repo(self.home, {"a.py": "x = 1\n"})
        page = {"tool": "Write", "tool_input": {"file_path": str(repo.path / "plan.html")}}
        for name, code in (("plan", 0), ("review", 2)):
            self.called("Read", self.skill / f"runbooks/{name}.md")
            self.assertEqual(self.hook(session_id=name, **page).returncode, code, name)

    def test_a_half_written_transcript_line_does_not_hide_a_later_read(self):
        self.called("Read", self.skill / "runbooks/review.md")
        self.transcript.write_text('{"message": "runbooks/\n' + self.transcript.read_text())
        self.assertEqual(self.hook().returncode, 0)

    def test_parallel_first_calls_all_wait(self):
        self.hook("session-start")
        with ThreadPoolExecutor(6) as pool:
            for batch in range(8):
                calls = [pool.submit(self.hook, session_id=f"p{batch}") for _ in range(3)]
                results = [call.result() for call in calls]
                self.assertEqual([r.returncode for r in results], [2, 2, 2], results)

    def test_a_refused_shortcut_keeps_its_own_reason(self):
        result = self.hook(command="git commit --no-verify -m x")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Blocked by agent gates", result.stderr)

    def test_a_long_command_is_not_slow(self):
        started = time.monotonic()
        self.hook(command="cat x " * 20_000 + "runbooks/build.md")
        self.assertLess(time.monotonic() - started, 5)

    def test_an_edit_after_switching_to_build_passes(self):
        repo = Repo(self.home, {"a.py": "x = 1\n"})
        edit = {"tool": "Edit", "tool_input": {"file_path": str(repo.path / "a.py")}}
        self.hook(command=f"cat {self.skill}/runbooks/understand.md")
        self.hook(command=f"cat {self.skill}/runbooks/build.md")
        self.assertEqual(self.hook(**edit).returncode, 0)

    def test_it_never_traps_an_agent(self):
        codes = [self.hook().returncode for _ in range(4)]
        self.assertEqual(codes, [2, 2, 2, 0])

    def test_subagents_opt_outs_and_machines_without_runbooks_are_left_alone(self):
        self.assertEqual(self.hook(agent_id="worker").returncode, 0)
        self.env["AGENT_GATES_RUNBOOK"] = "off"
        self.assertEqual(self.hook().returncode, 0)
        self.assertEqual(self.hook("session-start").stdout, "")
        del self.env["AGENT_GATES_RUNBOOK"]
        shutil.rmtree(self.skill / "runbooks")
        self.assertEqual(self.hook().returncode, 0)
        self.assertEqual(self.hook("session-start").stdout, "")


class LeftoverResourceTests(unittest.TestCase):
    """The stop gate flags local resources the session created and left behind."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        for tool in ("docker", "kind"):
            script = bin_dir / tool
            script.write_text(FAKE_TOOL)
            script.chmod(0o755)
        self.resources = self.root / "resources.json"
        self.workdir = self.root / "work"
        self.workdir.mkdir()
        self.env = {
            **os.environ,
            "PATH": f"{bin_dir}:/usr/bin:/bin",
            "FAKE_RESOURCES": str(self.resources),
            "AGENT_GATES_STATE": str(self.root / "state"),
            "AGENT_GATES_RUNBOOK": "off",
            "AGENT_GATES_TRUSTED": str(self.root),
            "AGENT_GATES_RESOURCE_TIMEOUT": "1",
        }
        self.env.pop("AGENT_VERIFY_CMD", None)

    def present(self, **kinds):
        self.resources.write_text(json.dumps({k.replace("_", " "): v for k, v in kinds.items()}))

    def hook(self, event, active=False):
        return subprocess.run(
            [sys.executable, str(GATES), event],
            input=json.dumps({"session_id": "s1", "cwd": str(self.workdir), "stop_hook_active": active}),
            capture_output=True,
            text=True,
            env=self.env,
            check=False,
        )

    def test_created_container_blocks_once_with_its_exact_removal_command(self):
        self.present(container=["a" * 64])
        self.hook("session-start")
        self.present(container=["a" * 64, "b" * 64])

        first = self.hook("stop")
        self.assertEqual(first.returncode, 2, first.stderr)
        self.assertIn("docker rm -f bbbbbbbbbbbb", first.stderr)
        self.assertNotIn("aaaaaaaaaaaa", first.stderr)

        second = self.hook("stop", active=True)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertIn("bbbbbbbbbbbb", second.stdout)

    def test_removed_resources_pass_silently(self):
        self.present(container=[], image=[])
        self.hook("session-start")
        self.present(container=[], image=[])

        result = self.hook("stop")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "")

    def test_preexisting_resources_are_not_blamed(self):
        self.present(volume=["user-db"], kind_cluster=["mine"])
        self.hook("session-start")

        result = self.hook("stop")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("user-db", result.stdout + result.stderr)

    def test_new_image_volume_network_and_cluster_are_each_listed(self):
        self.present(image=[], volume=[], network=[], kind_cluster=[])
        self.hook("session-start")
        self.present(
            image=["sha256:" + "c" * 64], volume=["task-db"], network=["d" * 64], kind_cluster=["keel"]
        )

        result = self.hook("stop")
        self.assertEqual(result.returncode, 2)
        for expected in (
            "docker rmi cccccccccccc",
            "docker volume rm task-db",
            "docker network rm dddddddddddd",
            "kind delete cluster --name keel",
        ):
            self.assertIn(expected, result.stderr)

    def test_unobservable_daemon_is_not_treated_as_clean_or_blocking(self):
        self.present(container=["a" * 64])
        self.hook("session-start")
        self.resources.write_text(json.dumps({"down": True}))

        result = self.hook("stop")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_session_without_a_snapshot_is_not_checked(self):
        self.present(container=["e" * 64])
        result = self.hook("stop")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_removing_some_leftovers_does_not_block_again(self):
        self.present(container=[], volume=[])
        self.hook("session-start")
        self.present(container=["b" * 64], volume=["task-db"])
        self.assertEqual(self.hook("stop").returncode, 2)

        self.present(container=[], volume=["task-db"])
        result = self.hook("stop", active=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("task-db", result.stdout)

    def test_a_new_resource_after_acknowledgement_blocks_once_for_itself(self):
        self.present(container=[])
        self.hook("session-start")
        self.present(container=["b" * 64])
        self.assertEqual(self.hook("stop").returncode, 2)

        self.present(container=["b" * 64, "f" * 64])
        again = self.hook("stop", active=True)
        self.assertEqual(again.returncode, 2)
        self.assertIn("ffffffffffff", again.stderr)
        self.assertEqual(self.hook("stop", active=True).returncode, 0)

    def test_resources_that_keep_appearing_stop_blocking_after_three_tries(self):
        self.present(container=[])
        self.hook("session-start")
        codes = []
        for index, item in enumerate("abcd"):
            self.present(container=[item * 64])
            codes.append(self.hook("stop", active=index > 0).returncode)
        self.assertEqual(codes, [2, 2, 2, 0])

    def test_hung_tool_is_skipped_and_repository_snapshot_survives(self):
        repo = Repo(self.root, {"README.md": "x"}, name="hung")
        self.workdir = repo.path
        self.resources.write_text(json.dumps({"hang": True}))
        started = self.hook("session-start")
        self.assertEqual(started.returncode, 0, started.stderr)
        state = json.loads((self.root / "state" / "s1.json").read_text())
        self.assertIn(str(repo.path), state["starts"])
        self.assertEqual(state["resources"], {})



if __name__ == "__main__":
    unittest.main()

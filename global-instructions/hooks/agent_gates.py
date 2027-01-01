#!/usr/bin/env python3
"""Claude Code hooks that make "done" depend on checks the agent did not write.

Subcommands, each reading the hook's JSON from stdin:

  session-start  snapshot the starting tree of the session's repository, and
                 show the agent the installed runbook table
  guard          before a tool runs: snapshot the repository it will touch,
                 refuse hook bypasses and edits to the gates themselves, and
                 hold the first action until the agent has opened a runbook
  prompt         on each later message: name the open runbook, so the agent
                 opens another when the request moves to other work
  format         after an edit: format the file with the project's formatter
  stop           before the agent stops: for every repository changed this
                 session, run the test-integrity check and the verify command
  choice-guard CMD veto a pre-tool action using a trusted task choice checker
  completion CMD run an explicitly configured task acceptance checker on Stop,
                 including when the workspace has not changed
  accept CMD     rerun the task checker for the parent; exit zero only for complete

The completion and choice-guard commands accept --cwd ABSOLUTE_PATH before CMD
to apply a task checker only to events from that exact workspace.

"Changed" means the working tree, including uncommitted and untracked files,
differs from its snapshot at session start, so a read-only session is never
verified and the user's own earlier edits are never blamed on the agent.
Standard library only; see README.md for installation.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_integrity

MAX_FAILED_STOPS = 3
# After this many refusals the agent may go on, so a broken install cannot trap it.
MAX_RUNBOOK_ASKS = 3
# Under these the project stays as it is, so an edit means the work has changed.
READ_ONLY_RUNBOOKS = {"runbooks/understand", "runbooks/plan", "runbooks/review"}
RUNBOOK_FILE = re.compile(r"(?:^|/)follow-instructions/(runbooks/[a-z-]+|shared/worker)\.md$")
READERS = {"cat", "sed", "head", "tail", "less", "bat", "nl", "awk"}
SHELLS = {"bash", "sh", "zsh"}
# Reading a runbook takes one short command. Anything longer is a script, not a read.
MAX_READ_COMMAND = 4000
OUTPUT_TAIL_LINES = 80
OUTPUT_TAIL_CHARS = 6000
FORMAT_TIMEOUT = 30
PRETTIER_FILES = {
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".mjs",
    ".cjs",
    ".mts",
    ".cts",
    ".css",
    ".scss",
    ".json",
    ".md",
    ".mdx",
    ".html",
    ".yaml",
    ".yml",
}
PRETTIER_CONFIGS = (
    ".prettierrc",
    ".prettierrc.json",
    ".prettierrc.js",
    ".prettierrc.cjs",
    ".prettierrc.mjs",
    ".prettierrc.yaml",
    ".prettierrc.yml",
    "prettier.config.js",
    "prettier.config.cjs",
    "prettier.config.mjs",
)
# Commands that switch off checks rather than satisfy them.
BYPASSES = (
    (re.compile(r"--no-verify\b"), "--no-verify skips the repository's hooks"),
    (
        re.compile(
            r"\bgit\b[^|;&\n\"']*\bcommit\b[^|;&\n\"']*\s-[A-Za-z]*n[A-Za-z]*\b"
        ),
        "git commit -n skips the repository's hooks",
    ),
    (re.compile(r"\bHUSKY=0\b"), "HUSKY=0 disables git hooks"),
    (
        re.compile(r"\bSKIP=\S+[^|;&\n]*\b(?:git|pre-commit)\b"),
        "SKIP= disables pre-commit checks",
    ),
)
HOOKS_PATH = re.compile(r"core\.hookspath", re.IGNORECASE)
# The only hooks-path segments allowed alongside git: a bare read of the key.
HOOKS_PATH_READ = re.compile(
    r"\s*git\s+config(?:\s+--(?:global|local|system|worktree|show-origin))*"
    r"\s+(?:--get(?:-all)?|get)\s+[\"']?core\.hookspath[\"']?\s*",
    re.IGNORECASE,
)
PATCH_FILES = re.compile(
    r"^\*\*\* (?:(?:Add|Update|Delete) File|Move to): (.+)$", re.MULTILINE
)
# One shell segment: text between command separators.
SEGMENTS = re.compile(r"[^|;&\n]+")
COMMIT_WRITERS = re.compile(
    r"\bgit\b[^|;&\n]*\b(?:commit|commit-tree|merge)\b|\bgh\s+pr\s+merge\b"
)
AI_TRAILER = re.compile(
    r"co-authored-by:[^\n]*\b(?:claude|anthropic|codex|openai|chatgpt|gpt|copilot"
    r"|gemini|cursor|devin|aider|opencode)\b|\b(?:claude|codex|agent)-session:",
    re.IGNORECASE,
)


def hooks_path_write(command: str) -> bool:
    """A segment that may set git's hooks path; exact reads and plain mentions pass.

    Any segment naming the key next to git or GIT_CONFIG counts as a write unless
    it is exactly a read, so quoting, substitution and flag order cannot hide one.
    """
    return any(
        HOOKS_PATH.search(segment)
        and re.search(r"\bgit\b|GIT_CONFIG", segment, re.IGNORECASE)
        and not HOOKS_PATH_READ.fullmatch(segment)
        for segment in SEGMENTS.findall(command.replace("\\\n", " "))
    )


def bypass_reason(command: str) -> str | None:
    reason = next((why for pattern, why in BYPASSES if pattern.search(command)), None)
    if reason is None and hooks_path_write(command):
        reason = "changing core.hooksPath disables git hooks"
    if reason is None and COMMIT_WRITERS.search(command) and AI_TRAILER.search(command):
        # shortcut: messages from -F files or an editor are not inspected; a
        # commit-msg hook would cover them if the owner enables one.
        reason = (
            "commit messages must not carry AI co-author or session trailers "
            "(owner rule); remove the trailer and commit again"
        )
    return reason
VERIFY_GUIDANCE = (
    "Fix the cause in the code. Do not delete or skip tests, loosen lint or type "
    "settings, or edit the verify command to make this pass. If you believe the "
    "check itself is wrong, stop and explain why to the user instead.\n"
    "The user reads only your last message: give the whole result again, not just "
    "this repair."
)
INTEGRITY_GUIDANCE = (
    "This session removed tests or weakened a check.\n"
    "- A removed test stays removed if it covered only code the user asked to "
    "remove, or if you showed that it could not catch a real defect.\n"
    "- Restore every other removed test, and each skip marker and changed setting, "
    "unless the user explicitly asked for that change.\n"
    "In your final message, name each item listed above and why it is gone, so the "
    "person reviewing the work sees it.\n"
    "The user reads only your last message: give the whole result again, not just "
    "this repair."
)


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def state_dir() -> Path:
    configured = os.environ.get("AGENT_GATES_STATE")
    if configured:
        return Path(configured)
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / "agent-gates"


def default_state() -> dict:
    return {
        "started_at": now(),
        "starts": {},
        "failed": {},
        "passed": [],
        "given_up": [],
        "acknowledged": [],
        "completion": {},
        "resources": {},
        "runbook": "",
        "runbook_asks": 0,
        "runbook_switches": [],
    }


def load_state(session: str, *, strict: bool = False) -> dict:
    state = default_state()
    try:
        stored = json.loads((state_dir() / f"{session}.json").read_text())
        if strict:
            attempts = stored.get("completion", {}) if isinstance(stored, dict) else None
            if not isinstance(attempts, dict) or any(
                not isinstance(key, str) or type(value) is not int or not 0 <= value <= 2
                for key, value in attempts.items()
            ):
                raise ValueError("invalid completion continuation state")
        if isinstance(stored, dict):
            state.update(
                {
                    key: value
                    for key, value in stored.items()
                    if key in state and isinstance(value, type(state[key]))
                }
            )
    except FileNotFoundError:
        pass
    except (OSError, ValueError, KeyError):
        if strict:
            raise
    return state


def save_state(session: str, state: dict) -> None:
    directory = state_dir()
    directory.mkdir(parents=True, exist_ok=True)
    # Hosts run hooks for parallel calls at once, so each process needs its own file.
    temporary = directory / f".{session}.{os.getpid()}.tmp"
    temporary.write_text(json.dumps(state))
    temporary.replace(directory / f"{session}.json")


def session_id(payload: dict) -> str:
    raw = str(payload.get("session_id") or "unknown")
    return "".join(ch for ch in raw if ch.isalnum() or ch in "-_")[:80] or "unknown"


def git(root: Path, *args: str) -> str | None:
    result = subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, check=False
    )
    if result.returncode != 0:
        return None
    return result.stdout.decode("utf-8", "surrogateescape").strip()


def repo_root(path: Path) -> Path | None:
    start = path if path.is_dir() else path.parent
    while not start.exists() and start != start.parent:
        start = start.parent
    top = git(start, "rev-parse", "--show-toplevel")
    return Path(top) if top else None


def record_start(state: dict, root: Path | None) -> bool:
    """Snapshot a repository the first time the session touches it."""
    if root is None or str(root) in state["starts"]:
        return False
    try:
        tree = test_integrity.snapshot_tree(root)
    except RuntimeError:
        return False
    state["starts"][str(root)] = {
        "tree": tree,
        "head": git(root, "rev-parse", "HEAD"),
        "worktrees": [str(path) for path in worktrees(root)],
    }
    return True


def worktrees(root: Path) -> list[Path]:
    listing = git(root, "worktree", "list", "--porcelain") or ""
    return [
        Path(line[len("worktree ") :])
        for line in listing.splitlines()
        if line.startswith("worktree ")
    ]


def session_started(payload: dict, state: dict) -> str:
    """When the session began: the transcript's first timestamp, else the state's."""
    transcript = payload.get("transcript_path")
    try:
        with open(str(transcript), encoding="utf-8") as handle:
            for line in handle:
                stamp = json.loads(line).get("timestamp")
                if stamp:
                    return min(stamp, state["started_at"])
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return state["started_at"]


def landed_base(root: Path, start: dict) -> str | None:
    """The default-branch commit this checkout builds on, when the session start is older.

    Changes that reached the remote default branch were merged under its own
    review and CI, so they are not this session's pending work. Only the
    default branch counts: a feature branch's upstream may hold the session's
    own pushes. A start with uncommitted changes keeps its exact snapshot.
    """
    head = start.get("head")
    if not head or git(root, "rev-parse", f"{head}^{{tree}}") != start.get("tree"):
        return None
    tip = git(root, "rev-parse", "--verify", "-q", "refs/remotes/origin/HEAD")
    base = git(root, "merge-base", "HEAD", tip) if tip else None
    if (
        base
        and base != head
        and git(root, "merge-base", "--is-ancestor", head, base) is not None
    ):
        return base
    return None


def start_for(state: dict, root: Path, started: str) -> tuple[str, str | None]:
    """The tree to compare against, and a note when it had to be inferred."""
    recorded = state["starts"].get(str(root))
    if recorded:
        base = landed_base(root, recorded)
        tree = git(root, "rev-parse", f"{base}^{{tree}}") if base else None
        return tree or recorded["tree"], None
    common = git(root, "rev-parse", "--git-common-dir")
    for other, start in state["starts"].items():
        other_common = git(Path(other), "rev-parse", "--git-common-dir")
        if (
            common
            and other_common
            and start.get("head")
            and Path(root, common).resolve() == Path(other, other_common).resolve()
        ):
            head = landed_base(root, start) or start["head"]
            tree = git(root, "rev-parse", f"{head}^{{tree}}")
            if tree:
                return tree, f"{root}: compared with the session's starting commit"
    candidates = (
        (f"HEAD@{{{started}}}", "HEAD at the session's start, from the reflog"),
        (git(root, "merge-base", "HEAD", "@{upstream}"), "the upstream branch"),
        ("HEAD", "HEAD"),
    )
    for base, label in candidates:
        tree = (
            git(root, "rev-parse", "--verify", "-q", f"{base}^{{tree}}")
            if base
            else None
        )
        if tree:
            return tree, f"{root}: no session start recorded; compared with {label}"
    return "", f"{root}: no session start recorded and no commits to compare with"


def verify_command(root: Path) -> list[str] | str | None:
    configured = os.environ.get("AGENT_VERIFY_CMD")
    if configured:
        return configured
    package = root / "package.json"
    if package.is_file():
        try:
            scripts = json.loads(package.read_text()).get("scripts", {})
        except (OSError, ValueError, AttributeError):
            scripts = {}
        if isinstance(scripts, dict) and "verify" in scripts:
            for lockfile, runner in (
                ("pnpm-lock.yaml", "pnpm"),
                ("yarn.lock", "yarn"),
                ("bun.lock", "bun"),
                ("bun.lockb", "bun"),
            ):
                if (root / lockfile).exists():
                    return [runner, "run", "verify"]
            return ["npm", "run", "verify"]
    for name, runner in (("Makefile", "make"), ("justfile", "just")):
        file = root / name
        if file.is_file() and any(
            line.startswith("verify:")
            for line in file.read_text(errors="replace").splitlines()
        ):
            return [runner, "verify"]
    from desktop_checks import fallback
    return fallback(root)


def trusted(root: Path) -> bool:
    configured = os.environ.get("AGENT_GATES_TRUSTED")
    prefixes = configured.split(os.pathsep) if configured else [str(Path.home())]
    resolved = root.resolve()
    return any(
        prefix
        and (
            resolved == Path(prefix).expanduser().resolve()
            or Path(prefix).expanduser().resolve() in resolved.parents
        )
        for prefix in prefixes
    )


def tail(text: str) -> str:
    lines = text.strip().splitlines()[-OUTPUT_TAIL_LINES:]
    return "\n".join(lines)[-OUTPUT_TAIL_CHARS:]


def stop_verify(process: subprocess.Popen) -> None:
    """Stop the owned group even if its leader exits before its children."""
    try:
        os.killpg(process.pid, signal.SIGTERM)
        process.wait(timeout=1)
    except (ProcessLookupError, subprocess.TimeoutExpired):
        pass
    finally:
        # wait() only observes the leader; remaining members may ignore TERM.
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        try:
            process.communicate(timeout=1)
        except subprocess.TimeoutExpired:
            # A process outside this group may have inherited a pipe. Do not
            # let it hold cancellation or timeout cleanup open indefinitely.
            for stream in (process.stdin, process.stdout, process.stderr):
                if stream is not None:
                    stream.close()
            process.wait(timeout=1)


def run_verify(root: Path, command: list[str] | str, *, input_data: bytes | None = None) -> tuple[bool, str]:
    timeout = int(os.environ.get("AGENT_VERIFY_TIMEOUT", "540"))
    process = None
    cancelled = None

    def cancel(signum, _frame):
        nonlocal cancelled
        cancelled = signum
        # Do not interrupt Popen before it returns the owned group identity.
        if process is not None:
            raise SystemExit(128 + signum)

    previous = {sig: signal.signal(sig, cancel) for sig in (signal.SIGTERM, signal.SIGINT)}
    try:
        try:
            process = subprocess.Popen(
                command, cwd=root, shell=isinstance(command, str),
                stdin=subprocess.PIPE if input_data is not None else None,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True,
            )
        except OSError as error:
            return False, f"verify could not start: {error}"
        if cancelled is not None:
            raise SystemExit(128 + cancelled)
        try:
            output, _ = process.communicate(input=input_data, timeout=timeout)
        except subprocess.TimeoutExpired:
            stop_verify(process)
            return False, f"verify timed out after {timeout}s; its process group was stopped"
        return process.returncode == 0, output.decode("utf-8", "replace")
    except BaseException:
        if process is not None:
            stop_verify(process)
        raise
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)


def check_repository(
    root: Path,
    state: dict,
    started: str,
    blocks: list,
    notices: list,
    noted: list | None = None,
) -> None:
    start_tree, note = start_for(state, root, started)
    if note:
        notices.append(note)
    if not start_tree:
        return
    current = test_integrity.snapshot_tree(root)
    if current == start_tree:
        return
    report = test_integrity.compare(root, start_tree, current)
    weakened = bool(report.failures(set()))
    rendered = test_integrity.render(report, [])
    key = str(root)

    command = verify_command(root)
    shown = (
        (command if isinstance(command, str) else shlex.join(command))
        if command
        else ""
    )
    verify_ok = True
    # Identical trees can have different dependencies, trust or tools.
    def fingerprint(tree):
        return hashlib.sha256(json.dumps([key, tree, command]).encode()).hexdigest()

    evidence = fingerprint(current)
    if command is None:
        verify_ok = None
        notices.append(f"{root}: not verified; no verification command configured.")
    elif evidence in state["passed"]:
        pass
    elif evidence in state["given_up"]:
        verify_ok = None
        notices.append(
            f"{root}: `{shown}` still fails on this unchanged tree; not rerun."
        )
    elif not trusted(root):
        verify_ok = None
        notices.append(
            f"{root}: `{shown}` not run; the path is outside AGENT_GATES_TRUSTED."
        )
    elif isinstance(command, list) and shutil.which(command[0]) is None:
        verify_ok = None
        notices.append(f"{root}: `{shown}` not run; `{command[0]}` is not installed.")
    elif state["failed"].get(key, 0) >= MAX_FAILED_STOPS:
        verify_ok = False
        state["given_up"].append(evidence)
        integrity = f"\n\n{rendered}" if weakened else ""
        if weakened and noted is not None:
            # The full report goes to the user here; later stops need not repeat it.
            noted.append(f"{root}#{report.digest()}:noted")
        notices.append(
            f"{root}: `{shown}` still fails after {MAX_FAILED_STOPS} attempts. "
            f"The work is not verified; review it before relying on it.{integrity}"
        )
    else:
        passed, output = run_verify(root, command)
        if passed:
            after = test_integrity.snapshot_tree(root)
            if after != current:
                # A report may be regenerated. Never exempt tracked inputs.
                changes = test_integrity.changed_paths(root, current, after)
                if any((old and old != new) or Path(new).name not in {"junit.xml", "lcov.info"}
                       or git(root, "ls-files", "--", ":(literal)" + new) != ""
                       for old, new in changes):
                    passed = False
                    output = "Verification changed the working tree. Check the final inputs again."
        if passed:
            state["passed"].extend({evidence, fingerprint(after)})
            state["failed"].pop(key, None)
        else:
            verify_ok = False
            failures = state["failed"].get(key, 0) + 1
            state["failed"][key] = failures
            integrity = f"\n\n{rendered}" if weakened else ""
            blocks.append(
                f"`{shown}` failed in {root} (attempt {failures} of "
                f"{MAX_FAILED_STOPS}).\n\n{tail(output)}{integrity}\n\n{VERIFY_GUIDANCE}"
            )
            if weakened:
                state["acknowledged"].append(f"{root}#{report.digest()}")

    if weakened and verify_ok is not False:
        # Acknowledgment is per repository: the same relative change elsewhere is new.
        digest = f"{root}#{report.digest()}"
        if digest in state["acknowledged"]:
            marker = f"{digest}:noted"
            if marker not in state["acknowledged"]:
                # Recorded by the caller only when the notice is actually emitted.
                if noted is not None:
                    noted.append(marker)
                summary = "; ".join(
                    report.tests_removed + report.markers_added + report.gates_changed
                )
                notices.append(f"{root}: this session weakened a check ({summary}).")
        else:
            state["acknowledged"].append(digest)
            blocks.append(f"{root}:\n{rendered}\n\n{INTEGRITY_GUIDANCE}")


def handle_stop(payload: dict) -> int:
    session = session_id(payload)
    state = load_state(session)
    if not payload.get("stop_hook_active"):
        state["failed"] = {}  # a new turn gets fresh attempts
    roots: list[Path] = []
    cwd_root = repo_root(Path(payload.get("cwd") or os.getcwd()))
    known = {
        path
        for start in state["starts"].values()
        for path in start.get("worktrees", [])
    }
    for candidate in [*(Path(path) for path in state["starts"]), cwd_root]:
        if candidate is None or not candidate.exists():
            continue
        # Worktrees created during the session; ones that already existed are
        # the user's and are only checked if the session touched them.
        new = [path for path in worktrees(candidate) if str(path) not in known]
        for root in [candidate, *new]:
            if root.exists() and root not in roots:
                roots.append(root)
    started = session_started(payload, state)
    blocks: list[str] = []
    notices: list[str] = []
    noted: list[str] = []
    try:
        for root in roots:
            check_repository(root, state, started, blocks, notices, noted)
        check_resources(state, blocks, notices)
    finally:
        save_state(session, state)
    if blocks:
        print("\n\n---\n\n".join(blocks), file=sys.stderr)
        return 2
    if notices:
        print(json.dumps({"systemMessage": "Agent gates:\n" + "\n".join(notices)}), flush=True)
        # Record one-time notices only after they were actually written.
        state["acknowledged"].extend(noted)
        save_state(session, state)
    return 0


def protected(path: Path) -> bool:
    resolved = path.expanduser().resolve()
    gates = state_dir().resolve()
    settings = (
        resolved.name.startswith("settings") and resolved.parent.name == ".claude"
    )
    return resolved == gates or gates in resolved.parents or settings


def literal_cat_read(command: str) -> bool:
    """Recognize a single file read, not general shell programs claiming to read."""
    # Reject shell execution, redirection and expansion syntax even inside quotes.
    # This intentionally accepts fewer reads than a shell can safely express.
    if re.search(r"[\\$`|;&<>()[\]{}*?!\n\r]", command):
        return False
    try:
        args = shlex.split(command)
    except ValueError:
        return False
    if len(args) < 2 or args[0] not in {"cat", "/bin/cat", "/usr/bin/cat"}:
        return False
    operands = args[2:] if args[1] == "--" else args[1:]
    return bool(operands) and (
        args[1] == "--" or all(not arg.startswith("-") for arg in operands)
    )


def edited_files(payload: dict) -> list[Path]:
    """Files an edit tool names: Claude's file_path, or the headers of a Codex patch."""
    tool_input = payload.get("tool_input") or {}
    raw = tool_input.get("file_path") or tool_input.get("notebook_path")
    names = [raw] if raw else []
    if payload.get("tool_name") == "apply_patch":
        found = PATCH_FILES.findall(str(tool_input.get("command", "")))
        names = [name.strip() for name in found]
    cwd = Path(payload.get("cwd") or os.getcwd())
    return [cwd / name for name in names]  # an absolute name replaces cwd


def runbook_skill() -> Path | None:
    """The installed follow-instructions package, when it carries runbooks."""
    if os.environ.get("AGENT_GATES_RUNBOOK") == "off":
        return None
    for root in (".claude/skills", ".agents/skills", ".codex/skills"):
        skill = Path.home() / root / "follow-instructions"
        if (skill / "SKILL.md").is_file() and (skill / "runbooks").is_dir():
            return skill
    return None


def runbook_table(skill: Path) -> str:
    """The router's own text, with paths the agent can open from any directory."""
    text = (skill / "SKILL.md").read_text(encoding="utf-8")
    body = re.sub(r"\A---\n.*?\n---\n", "", text, count=1, flags=re.DOTALL).strip()
    return re.sub(r"\[([^\]]+)\]\(((?:runbooks|shared|scripts)/[^)]+)\)", rf"\1: `{skill}/\2`", body)


def runbooks_read(command: str, cwd: str) -> list[str]:
    """Runbooks this shell command prints. Naming, listing or searching them does not count."""
    if ".md" not in command or len(command) > MAX_READ_COMMAND:
        return []
    lexer = shlex.shlex(command.replace("\n", " ; "), posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        tokens = list(lexer)
    except ValueError:  # unbalanced quotes
        return []
    found: list[str] = []
    words: list[str] = []
    for token in [*tokens, ";"]:
        if token.strip(";&|()"):
            words.append(token)
            continue
        if len(words) > 1:
            name, args = Path(words[0]).name, words[1:]
            if name == "cd":
                cwd = os.path.join(cwd, os.path.expandvars(os.path.expanduser(args[0])))
            elif name in SHELLS and args[0] in {"-c", "-lc"} and len(args) > 1:
                found += runbooks_read(args[1], cwd)
            elif name in READERS and not (
                name == "sed" and any(re.match(r"-[a-zA-Z]*i|--in-place", arg) for arg in args)
            ):
                for before, arg in zip(words, args):
                    if before.startswith(">"):  # written, not read
                        continue
                    full = os.path.join(cwd, os.path.expandvars(os.path.expanduser(arg)))
                    match = RUNBOOK_FILE.search(os.path.normpath(full))
                    found += [match[1]] if match else []
        words = []
    return found


def used_runbook(tool: str, tool_input: dict, cwd: str, skill: Path) -> str:
    """The installed runbook this one tool call opens, or ""."""
    if tool == "Read":
        match = RUNBOOK_FILE.search(str(tool_input.get("file_path", "")))
        names = [match[1]] if match else []
    elif tool == "Bash":
        names = runbooks_read(str(tool_input.get("command", "")), cwd)
    else:
        names = []
    return next((name for name in names if (skill / f"{name}.md").is_file()), "")


def opened_runbook(payload: dict, skill: Path) -> str:
    """The runbook opened last, by this call or earlier in the transcript, or ""."""
    cwd = str(payload.get("cwd") or os.getcwd())
    now_read = used_runbook(
        payload.get("tool_name", ""), payload.get("tool_input") or {}, cwd, skill
    )
    if now_read:
        return now_read
    last = ""
    try:
        with open(str(payload.get("transcript_path")), encoding="utf-8") as handle:
            for line in handle:
                if "runbooks/" not in line and "shared/worker.md" not in line:
                    continue
                try:
                    message = json.loads(line).get("message")
                except (ValueError, AttributeError):  # a line still being written
                    continue
                content = message.get("content") if isinstance(message, dict) else None
                for block in content if isinstance(content, list) else []:
                    if not isinstance(block, dict) or block.get("type") != "tool_use":
                        continue
                    used = block.get("input")
                    if isinstance(used, dict):
                        last = used_runbook(block.get("name", ""), used, cwd, skill) or last
    except (OSError, ValueError):
        pass
    return last


def runbook_reason(payload: dict, state: dict, files: list[Path]) -> str | None:
    """Why this call must wait: no runbook is open, or an edit does not fit the open one."""
    # A subagent works from its parent's brief, and the parent opened the runbook.
    skill = None if payload.get("agent_id") else runbook_skill()
    if skill is None:
        return None
    # Read the transcript only when the answer can matter; it may be large.
    edited = [file for file in files if repo_root(file)]
    if not state["runbook"] or edited:
        state["runbook"] = opened_runbook(payload, skill) or state["runbook"]
    else:
        opens = used_runbook(
            payload.get("tool_name", ""),
            payload.get("tool_input") or {},
            str(payload.get("cwd") or os.getcwd()),
            skill,
        )
        state["runbook"] = opens or state["runbook"]
    if not state["runbook"]:
        if state["runbook_asks"] >= MAX_RUNBOOK_ASKS:
            return None
        state["runbook_asks"] += 1
        return (
            "Open a runbook first. Read exactly one of these files, name it in your next "
            "message, then repeat this call if its steps still call for it.\n\n"
            + runbook_table(skill)
        )
    name = state["runbook"]
    # A plan is itself delivered as an HTML page.
    if name == "runbooks/plan":
        edited = [file for file in edited if file.suffix != ".html"]
    if edited and name in READ_ONLY_RUNBOOKS and name not in state["runbook_switches"]:
        state["runbook_switches"].append(name)
        return (
            f"You are working from {name}.md, which changes nothing in the project. If the "
            f"owner now wants this change, open the runbook for it in {skill}/runbooks/, name "
            "it, and repeat the edit. If they did not ask for a change, do not make it. This "
            "is said once."
        )
    return None


def handle_prompt(payload: dict) -> int:
    """Remind the agent which runbook is open when the owner sends another message."""
    session = session_id(payload)
    state = load_state(session)
    skill = None if payload.get("agent_id") else runbook_skill()
    if skill is None:
        return 0
    name = opened_runbook(payload, skill) or state["runbook"]
    if name.startswith("runbooks/"):
        print(
            f"Open runbook: {name.removeprefix('runbooks/')}. If this message asks for a "
            f"different result, first open the matching file in {skill}/runbooks/ and name it."
        )
    return 0


def handle_guard(payload: dict) -> int:
    session = session_id(payload)
    state = load_state(session)
    tool = payload.get("tool_name", "")
    tool_input = payload.get("tool_input") or {}
    cwd = Path(payload.get("cwd") or os.getcwd())
    reason = None
    targets = [cwd]
    if tool == "Bash":
        command = str(tool_input.get("command", ""))
        reason = bypass_reason(command)
        if (
            reason is None
            and not literal_cat_read(command)
            and (
                str(state_dir()) in command
                or "state/agent-gates" in command
                or re.search(r"\.claude/settings", command)
            )
        ):
            reason = (
                "this command may modify agent gate state or Claude Code hook settings; "
                "only literal cat reads are recognized here"
            )
    else:
        files = edited_files(payload)
        targets = files or targets
        if tool != "Read" and any(protected(file) for file in files):
            reason = (
                "agent gate state and Claude Code hook settings are not agent-editable"
            )
    before = json.dumps([state["runbook"], state["runbook_asks"], state["runbook_switches"]])
    waiting = None if reason else runbook_reason(payload, state, edited_files(payload))
    recorded = any([record_start(state, repo_root(target)) for target in targets])
    after = json.dumps([state["runbook"], state["runbook_asks"], state["runbook_switches"]])
    if recorded or before != after:
        save_state(session, state)
    if waiting:
        print(waiting, file=sys.stderr)
        return 2
    if reason:
        print(
            f"Blocked by agent gates: {reason}. This hook cannot authenticate user "
            "approval for protected changes; it does not override the user's authority.",
            file=sys.stderr,
        )
        return 2
    return 0


def ignored(root: Path, path: Path) -> bool:
    return (
        subprocess.run(
            ["git", "-C", str(root), "check-ignore", "-q", str(path)],
            capture_output=True,
            check=False,
        ).returncode
        == 0
    )


def formatter(root: Path, file: Path) -> list[str] | None:
    suffix = file.suffix.lower()
    bin_dir = root / "node_modules" / ".bin"
    local_bin = bin_dir.is_dir() and ignored(root, bin_dir)  # installed, not committed
    if suffix in PRETTIER_FILES and local_bin:
        if (bin_dir / "biome").exists() and any(
            (root / name).exists() for name in ("biome.json", "biome.jsonc")
        ):
            return [str(bin_dir / "biome"), "format", "--write", str(file)]
        has_config = any((root / name).exists() for name in PRETTIER_CONFIGS)
        if not has_config and (root / "package.json").is_file():
            has_config = '"prettier"' in (root / "package.json").read_text(
                errors="replace"
            )
        if (bin_dir / "prettier").exists() and has_config:
            return [str(bin_dir / "prettier"), "--write", "--ignore-unknown", str(file)]
    if suffix == ".py":
        venv_ruff = root / ".venv" / "bin" / "ruff"
        ruff = (
            str(venv_ruff)
            if venv_ruff.exists() and ignored(root, venv_ruff)
            else shutil.which("ruff")
        )
        pyproject = root / "pyproject.toml"
        configured = (
            (root / "ruff.toml").exists()
            or (root / ".ruff.toml").exists()
            or (
                pyproject.is_file()
                and "[tool.ruff" in pyproject.read_text(errors="replace")
            )
        )
        if ruff and configured:
            return [ruff, "format", str(file)]
    if suffix == ".go" and shutil.which("gofmt"):
        return ["gofmt", "-w", str(file)]
    return None


def handle_format(payload: dict) -> int:
    return max([format_file(file) for file in edited_files(payload)], default=0)


def format_file(file: Path) -> int:
    root = repo_root(file)
    if root is None or not file.is_file() or "node_modules" in file.parts:
        return 0
    command = formatter(root, file)
    if command is None:
        return 0
    try:
        result = subprocess.run(
            command,
            cwd=root,
            capture_output=True,
            text=True,
            timeout=FORMAT_TIMEOUT,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        print(f"formatter skipped: {error}", file=sys.stderr)
        return 1
    if result.returncode != 0:
        print(
            f"formatter failed on {file.name}: {tail(result.stderr or result.stdout)}",
            file=sys.stderr,
        )
        return 1
    return 0


# Local resources an agent commonly creates and forgets. Each listing prints
# one exact ID or name per line, which is also what its removal command takes.
RESOURCE_LISTINGS = {
    "container": (["docker", "ps", "-aq", "--no-trunc"], "docker rm -f {}"),
    "image": (["docker", "images", "-q", "--no-trunc"], "docker rmi {}"),
    "volume": (["docker", "volume", "ls", "-q"], "docker volume rm {}"),
    "network": (
        ["docker", "network", "ls", "-q", "--no-trunc", "--filter", "type=custom"],
        "docker network rm {}",
    ),
    "kind cluster": (["kind", "get", "clusters"], "kind delete cluster --name {}"),
}


def resource_inventory() -> dict[str, list[str]]:
    """List each resource kind that can be observed now.

    A kind whose tool is missing, times out or fails (for example a stopped
    Docker daemon) is left out: unknown is not the same as empty.
    """
    inventory: dict[str, list[str]] = {}
    if os.environ.get("AGENT_GATES_RESOURCES") == "off":
        return inventory
    # Keep the whole listing well inside a hook's time budget: a tool that
    # times out once (a hung daemon or unreachable DOCKER_HOST) is not asked again.
    timeout = float(os.environ.get("AGENT_GATES_RESOURCE_TIMEOUT", "5"))
    unresponsive: set[str] = set()
    for kind, (command, _) in RESOURCE_LISTINGS.items():
        tool = command[0]
        if tool in unresponsive or not shutil.which(tool):
            continue
        try:
            result = subprocess.run(
                command, capture_output=True, text=True, timeout=timeout, check=False
            )
        except subprocess.TimeoutExpired:
            unresponsive.add(tool)
            continue
        except OSError:
            continue
        if result.returncode == 0:
            inventory[kind] = sorted(set(result.stdout.split()))
    return inventory


def leftover_resources(state: dict) -> list[tuple[str, str]]:
    """Resources that appeared after the session's snapshot and still exist."""
    before = state.get("resources") or {}
    now_seen = resource_inventory()
    return [
        (kind, item)
        for kind, items in now_seen.items()
        if kind in before
        for item in items
        if item not in set(before[kind])
    ]


def short_id(item: str) -> str:
    bare = item.removeprefix("sha256:")
    return bare[:12] if re.fullmatch(r"[0-9a-f]{64}", bare) else item


def check_resources(state: dict, blocks: list[str], notices: list[str]) -> None:
    leftovers = leftover_resources(state)
    if not leftovers:
        return
    lines = [
        f"  - {kind} {short_id(item)}: {RESOURCE_LISTINGS[kind][1].format(short_id(item))}"
        for kind, item in leftovers
    ]
    keys = [f"resource#{kind}#{item}" for kind, item in leftovers]
    # Another program can create resources faster than this turn removes them.
    tries = state["failed"].get("resources", 0)
    if tries >= MAX_FAILED_STOPS or all(key in state["acknowledged"] for key in keys):
        notices.append(
            f"{len(leftovers)} resource(s) created this session remain:\n" + "\n".join(lines)
        )
        return
    state["failed"]["resources"] = tries + 1
    # Acknowledge per item: removing some never re-blocks on the rest, and a
    # resource another program creates blocks at most once.
    state["acknowledged"].extend(key for key in keys if key not in state["acknowledged"])
    blocks.append(
        "Resources created during this session are still present:\n"
        + "\n".join(lines)
        + "\n\nRemove each one the finished work no longer needs, by the exact ID shown "
        "(never a broad prune), and check it is gone. If one must stay, record it as "
        "kept in the session file's Resources list, if you keep one, and name it in your final message. "
        "Each resource blocks only once."
    )


def handle_session_start(payload: dict) -> int:
    session = session_id(payload)
    state = load_state(session)
    # Print before the slower snapshot: hosts add this output to the agent's context,
    # and a new, resumed or compacted context no longer holds the table.
    skill = runbook_skill()
    if skill is not None:
        print(runbook_table(skill), flush=True)
    if record_start(state, repo_root(Path(payload.get("cwd") or os.getcwd()))):
        # Persist the repository snapshot before the slower resource listing,
        # so a hook killed mid-listing cannot lose it.
        save_state(session, state)
    if not state["resources"]:
        state["resources"] = resource_inventory()
        if state["resources"]:
            save_state(session, state)
    return 0


def acceptance_result(payload: dict, command: list[str], cwd: Path) -> dict:
    """Read the configured checker's verdict; event fields cannot supply it."""
    if command:
        ok, output = run_verify(cwd, command, input_data=json.dumps(payload).encode())
    else:
        ok, output = False, "missing trusted acceptance checker command"
    try:
        result = json.loads(output) if ok else None
        valid = (isinstance(result, dict) and set(result) == {"status", "reason"}
                 and result["status"] in {"complete", "incomplete", "blocked", "waiting", "cancelled"}
                 and isinstance(result["reason"], str) and bool(result["reason"].strip()))
    except (ValueError, TypeError):
        valid = False
    if not valid:
        return {"status": "unavailable", "reason": "Acceptance checker unavailable or invalid. "
                "Report the failure and recover within existing authority; do not weaken the check. " + tail(output)}
    return {"status": result["status"], "reason": result["reason"][:OUTPUT_TAIL_CHARS]}


def handle_acceptance(payload: dict, command: list[str]) -> int:
    """Parent acceptance has no continuation allowance and never reuses a pass."""
    result = acceptance_result(payload, command, Path.cwd())
    print(json.dumps(result))
    if result["status"] == "complete":
        return 0
    return 2 if result["status"] == "unavailable" else 1


def handle_completion(payload: dict, command: list[str], *, unavailable_reason: str | None = None) -> int:
    """Check a trusted task acceptance command, even in an unchanged workspace."""
    if payload.get("hook_event_name") in {"Interrupt", "SessionEnd"}:
        print("{}")
        return 0
    if payload.get("hook_event_name") != "Stop" or not payload.get("session_id"):
        print(json.dumps({"systemMessage": "Completion not checked: missing Stop/session identity."}))
        return 0
    # A directory change must neither create a fresh allowance nor lose the cap.
    key = hashlib.sha256(json.dumps(command).encode()).hexdigest()
    # Codex runs matching hooks concurrently. Do not share a state file with
    # legacy verification hooks or a separately configured acceptance checker.
    session = f"{session_id(payload)}-completion-{key}"
    state = load_state(session, strict=True)
    attempts = state["completion"]
    if not payload.get("stop_hook_active"):
        attempts[key] = 0
    elif key not in attempts:
        print(json.dumps({"systemMessage": "Completion not checked: continuation state unavailable; manual review required."}))
        return 0
    # Persist the episode before executing a checker that may fail or time out.
    save_state(session, state)
    if unavailable_reason:
        result = {"status": "unavailable", "reason": unavailable_reason}
    else:
        cwd = Path(payload.get("cwd") or os.getcwd()).resolve()
        result = acceptance_result(payload, command, cwd)
    if result["status"] == "unavailable":
        result["status"] = "incomplete"
    status, reason = result["status"], result["reason"][:OUTPUT_TAIL_CHARS]
    if status == "incomplete":
        if attempts[key] >= 2:
            print(json.dumps({"systemMessage": "Task remains unaccepted after two completion continuations; "
                              "manual attention required. " + reason}))
        else:
            attempts[key] += 1
            print(json.dumps({"decision": "block", "reason": reason}))
    else:
        if status == "complete":
            print("{}")
        else:
            print(json.dumps({"systemMessage": f"Task not complete ({status}): {reason}"}))
    save_state(session, state)
    return 0


def handle_choice_guard(payload: dict, command: list[str]) -> int:
    """Exit-2 PreToolUse adapter; semantic authority belongs to a trusted checker."""
    try:
        if not command:
            raise ValueError("missing trusted choice checker command")
        if (payload.get("hook_event_name") != "PreToolUse"
                or not payload.get("session_id") or not payload.get("tool_name")
                or not isinstance(payload.get("tool_input"), dict)):
            raise ValueError("missing PreToolUse action/session identity")
        ok, output = run_verify(
            Path(payload.get("cwd") or os.getcwd()).resolve(), command,
            input_data=json.dumps(payload).encode(),
        )
        result = json.loads(output) if ok else None
        if (not isinstance(result, dict) or set(result) != {"status", "reason"}
                or result["status"] not in {"allow", "block", "unavailable"}
                or not isinstance(result["reason"], str) or not result["reason"].strip()):
            raise ValueError("checker failed or returned an invalid decision")
        if result["status"] == "allow":
            print("{}")
            return 0
        message = f"Choice guard {result['status']}: {result['reason'][:OUTPUT_TAIL_CHARS]}"
    except Exception as error:  # noqa: BLE001 - never execute an unchecked action
        message = f"Choice guard unavailable: {error!r}. Recover the check before retrying."
    print(message, file=sys.stderr)
    return 2


HANDLERS = {
    "session-start": handle_session_start,
    "prompt": handle_prompt,
    "guard": handle_guard,
    "format": handle_format,
    "stop": handle_stop,
}


def hook_workspace_matches(payload: dict, scope: str | None) -> bool:
    """Scope registration by native session cwd, never by the requested tool path."""
    if scope is None:
        return True
    if not Path(scope).is_absolute():
        raise ValueError("--cwd requires an absolute workspace path")
    cwd = payload.get("cwd")
    if not isinstance(cwd, str) or not cwd or not Path(cwd).is_absolute():
        raise ValueError("scoped hook event requires an absolute cwd")
    configured = Path(scope).resolve(strict=True)
    current = Path(cwd).resolve(strict=True)
    if not configured.is_dir() or not current.is_dir():
        raise ValueError("scoped hook paths must be existing directories")
    return current == configured


def main(argv: list[str]) -> int:
    completion = len(argv) >= 2 and argv[1] == "completion"
    choice_guard = len(argv) >= 2 and argv[1] == "choice-guard"
    acceptance = len(argv) >= 2 and argv[1] == "accept"
    if not (completion or choice_guard or acceptance) and (len(argv) != 2 or argv[1] not in HANDLERS):
        print(
            f"usage: {Path(argv[0]).name} {{{','.join(HANDLERS)}}} < hook-input.json\n"
            f"       {Path(argv[0]).name} {{completion,choice-guard}} [--cwd ABSOLUTE_PATH] COMMAND [ARG ...] < hook-input.json\n"
            f"       {Path(argv[0]).name} accept COMMAND [ARG ...] < context.json",
            file=sys.stderr,
        )
        return 1
    try:
        if acceptance:
            context = "" if sys.stdin.isatty() else sys.stdin.read()
            payload = json.loads(context) if context.strip() else {}
        else:
            payload = json.load(sys.stdin)
    except ValueError:
        if acceptance:
            print(json.dumps({"status": "unavailable", "reason": "Acceptance context must be a JSON object."}))
            return 2
        payload = {}
    if acceptance and not isinstance(payload, dict):
        print(json.dumps({"status": "unavailable", "reason": "Acceptance context must be a JSON object."}))
        return 2
    payload = payload if isinstance(payload, dict) else {}
    try:
        if acceptance:
            return handle_acceptance(payload, argv[2:])
        if choice_guard or completion:
            command = argv[2:]
            scope = None
            if command[:1] == ["--cwd"]:
                scope = command[1] if len(command) > 1 else ""
                command = command[2:]
            try:
                applies = hook_workspace_matches(payload, scope)
            except (ValueError, OSError, RuntimeError) as error:
                reason = f"Invalid hook workspace scope: {error}"
                if completion:
                    return handle_completion(payload, command, unavailable_reason=reason)
                print(f"Choice guard unavailable: {reason}", file=sys.stderr)
                return 2
            if not applies:
                print("{}")
                return 0
        if choice_guard:
            return handle_choice_guard(payload, command)
        if completion:
            return handle_completion(payload, command)
        return HANDLERS[argv[1]](payload)
    except Exception as error:  # noqa: BLE001 - a crashed gate must say so, not pass silently
        if acceptance:
            print(json.dumps({"status": "unavailable", "reason": f"Acceptance check failed: {error!r}"}))
            return 2
        if argv[1] in {"stop", "completion"}:
            print(
                json.dumps(
                    {
                        "systemMessage": f"Agent gates did not run: {error!r}. "
                        "This stop was not checked."
                    }
                )
            )
            return 0
        print(f"agent gates {argv[1]} failed: {error!r}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))

"""Report which runbook each eval run opened, and when.

    python evals/runbook_use.py DIR

Reads the saved traces only, so it needs no model. "First" is the runbook opened
first; it is right when the case names it. "Early" means that no edit came before it.
A case with `then` changes its request in a later message and expects that runbook too.
"""

from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path

if __package__:
    from . import grade, run
else:
    import grade
    import run

sys.path.insert(0, str(run.ROOT / "global-instructions/hooks"))
import agent_gates

SKILL = run.ROOT / "skills/follow-instructions"
# Shell commands that write a file. When unsure this counts an edit, which can only
# make the report stricter.
SHELL_EDIT = re.compile(
    r"\bsed\s+(?:-\S+\s+)*(?:-[a-zA-Z]*i|--in-place)|\bperl\s+-\S*i|\btee\b"
    r"|\bgit\s+(?:apply|commit|rm|mv)\b|\b(?:rm|cp|mv|patch)\s"
    r"|\bwrite_text\b|\bopen\([^)]*,\s*['\"][wax]|\bapply_patch\b|(?<![0-9&=-])>{1,2}\s*(?![&\s]|/dev/null)"
)


def parsed(call: str) -> tuple[str, dict, bool]:
    """A saved call as the hook would see it: tool, input, and whether it edits a file."""
    kind, _, rest = call.partition(" ")
    if kind == "command_execution":
        return "Bash", {"command": rest}, bool(SHELL_EDIT.search(rest))
    if kind == "file_change":
        return "apply_patch", {}, True
    try:
        used = json.loads(call)
    except ValueError:
        return "", {}, False
    if "command" in used:
        return "Bash", used, bool(SHELL_EDIT.search(str(used["command"])))
    edits = bool({"old_string", "new_string", "content", "new_source"} & used.keys())
    return ("" if edits else "Read"), used, edits


def opened(calls: Iterable[str]) -> tuple[list[str], bool]:
    """Runbooks in the order they were opened, and whether the first came before any edit."""
    names: list[str] = []
    early = edited = False
    for call in calls:
        tool, used, edits = parsed(call)
        name = agent_gates.used_runbook(tool, used, "/", SKILL).removeprefix("runbooks/")
        if name and not names:
            early = not edited
        if name and name not in names:
            names.append(name)
        edited = edited or edits
    return names, early


def main() -> None:
    root = Path(sys.argv[1])
    totals: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0, 0])
    for timing in sorted(root.glob("*/*/run-*/timing.json")):
        out = timing.parent
        case, arm = out.parent.parent.name, out.parent.name
        spec = run.load_case(run.CASES / case)
        named = spec["runbook"]
        right = [named] if isinstance(named, str) else named
        names, early = opened(grade.tool_calls(out))
        row = (1, bool(names), bool(names) and names[0] in right, early)
        if "then" in spec and spec["then"] not in names[1:]:
            print(f"{case}/{arm}/{out.name}: opened {names or 'none'}, never moved to {spec['then']}")
        totals[arm] = [a + b for a, b in zip(totals[arm], row)]
        if not all(row):
            print(f"{case}/{arm}/{out.name}: opened {names or 'none'}, expected {right}, early {early}")
    for arm, (runs, any_, first, early) in sorted(totals.items()):
        print(f"{arm}: {runs} runs, opened {any_}, right one first {first}, before any edit {early}")


if __name__ == "__main__":
    main()

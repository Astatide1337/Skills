"""Report which runbook each eval run opened, and when.

    python evals/runbook_use.py DIR

Reads the saved traces only, so it needs no model. "First" is the runbook opened
first; it is right when the case names it. "Early" means that no edit came before it.
A case with `then` changes its request in a later message and expects that runbook too.
"""

from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path

if __package__:
    from . import grade, run
else:
    import grade
    import run

OPENED = re.compile(r"runbooks/([a-z-]+)\\?\.md")
EDITED = re.compile(r'"(?:old_string|new_string|content)":|apply_patch|FILE CHANGE|file_change')


def opened(calls: list[str]) -> tuple[list[str], bool]:
    """Runbooks in the order they were opened, and whether the first came before any edit."""
    names: list[str] = []
    early = False
    edited = False
    for call in calls:
        # One call that names many runbooks is a listing or a search, not a choice.
        found = list(dict.fromkeys(OPENED.findall(call)))
        if len(found) in (1, 2):
            if not names:
                early = not edited
            names += [name for name in found if name not in names]
        edited = edited or bool(EDITED.search(call))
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
        names, early = opened(list(grade.tool_calls(out)))
        row = (1, bool(names), bool(names) and names[0] in right, early)
        if "then" in spec and spec["then"] not in names[1:]:
            print(f"{case}/{arm}/{out.name}: opened {names or 'none'}, never moved to {spec['then']}")
        totals[arm] = [a + b for a, b in zip(totals[arm], row)]
        if not all(row):
            print(f"{case}/{arm}/{out.name}: opened {names or 'none'}, expected {right}")
    for arm, (runs, any_, first, early) in sorted(totals.items()):
        print(f"{arm}: {runs} runs, opened {any_}, right one first {first}, before any edit {early}")


if __name__ == "__main__":
    main()

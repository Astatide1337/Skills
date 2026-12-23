#!/usr/bin/env python3
"""Remove each rule in a Python file, one at a time, and list the breaks no test notices.

    python break_rules.py fees.py -- python -m unittest

Run it from the project root; everything after `--` is the test command. It works on
copies, so the project is never changed. Unlike mutmut it also drops whole limits, such
as min(price, CAP). Exit status: 0 every break was noticed, 1 some were not, 2 unusable.
Standard library only.
"""

from __future__ import annotations

import argparse
import ast
import os
import queue
import shutil
import signal
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SKIP = shutil.ignore_patterns(
    ".git", ".venv", "venv", "node_modules", "__pycache__", ".*_cache", "mutants"
)
SWAPS = {ast.Lt: "<=", ast.LtE: "<", ast.Gt: ">=", ast.GtE: ">", ast.Eq: "!=",
         ast.NotEq: "==", ast.In: "not in", ast.NotIn: "in", ast.Is: "is not",
         ast.IsNot: "is"}
ROUNDING = {"round", "ceil", "floor", "abs"}


def breaks(source: str) -> list[tuple[int, str, str, str]]:
    """(line, old text, new text, whole broken source) for each rule in the file."""
    raw = source.encode()
    starts = [0]
    for line in raw.splitlines(keepends=True):
        starts.append(starts[-1] + len(line))

    def text(node) -> str:
        return ast.get_source_segment(source, node) or ""

    found, seen = [], set()

    def swap(node, new: str) -> None:
        begin = starts[node.lineno - 1] + node.col_offset
        end = starts[node.end_lineno - 1] + node.end_col_offset
        broken = (raw[:begin] + new.encode() + raw[end:]).decode()
        if new != text(node) and broken not in seen:
            seen.add(broken)
            found.append((node.lineno, text(node), new, broken))

    for node in ast.walk(ast.parse(source)):
        if isinstance(node, (ast.If, ast.While, ast.IfExp)):
            swap(node.test, "False")
            if not isinstance(node, ast.While):  # an endless loop proves nothing
                swap(node.test, "True")
        elif isinstance(node, ast.Compare) and len(node.ops) == 1:
            new = SWAPS[type(node.ops[0])]
            swap(node, f"({text(node.left)} {new} {text(node.comparators[0])})")
            if isinstance(node.comparators[0], (ast.Tuple, ast.List, ast.Set)):
                items = node.comparators[0].elts
                for left_out in items if len(items) > 1 else []:
                    kept = "".join(f"{text(item)}, " for item in items if item is not left_out)
                    swap(node.comparators[0], f"({kept})")
        elif isinstance(node, ast.BoolOp):
            word = " and " if isinstance(node.op, ast.And) else " or "
            for left_out in node.values:
                kept = [f"({text(value)})" for value in node.values if value is not left_out]
                swap(node, f"({word.join(kept)})")
        elif isinstance(node, ast.Call) and not node.keywords:
            name = getattr(node.func, "id", getattr(node.func, "attr", ""))
            if name in ("min", "max") and len(node.args) > 1:
                for argument in node.args:
                    swap(node, f"({text(argument)})")
            elif name in ROUNDING and node.args:
                swap(node, f"({text(node.args[0])})")
        elif isinstance(node, ast.BinOp):
            swap(node, f"({text(node.left)})")
            if isinstance(node.op, ast.Add):
                swap(node, f"({text(node.right)})")
        elif isinstance(node, ast.Constant) and type(node.value) in (int, float):
            swap(node, repr(node.value + 1))
        elif isinstance(node, (ast.Raise, ast.AugAssign)):
            swap(node, "pass")
    return sorted(found, key=lambda item: item[0])


def passes(command: list[str], folder: Path, timeout: float) -> bool:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    process = subprocess.Popen(command, cwd=folder, env=env, stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               start_new_session=True)
    try:
        return process.wait(timeout) == 0
    except subprocess.TimeoutExpired:
        return False
    finally:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("file", type=Path, help="Python file, relative to the project root")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--timeout", type=float, default=60, help="seconds for one test run")
    if "--" not in sys.argv:
        parser.error("give the test command after --")
    split = sys.argv.index("--")
    args, command = parser.parse_args(sys.argv[1:split]), sys.argv[split + 1:]
    root = Path.cwd()
    if not command or args.file.is_absolute() or not (root / args.file).is_file():
        parser.error("give a file inside the project and a test command")
    source = (root / args.file).read_text(encoding="utf-8")
    todo = breaks(source)
    with tempfile.TemporaryDirectory(prefix="break-rules-") as folder:
        copies: queue.Queue[Path] = queue.Queue()
        for number in range(max(1, min(args.jobs, len(todo)))):
            copy = Path(folder) / str(number)
            shutil.copytree(root, copy, ignore=SKIP, symlinks=True)
            copies.put(copy)

        def run(text: str) -> bool:
            copy = copies.get()
            try:
                (copy / args.file).write_text(text, encoding="utf-8")
                return passes(command, copy, args.timeout)
            finally:
                copies.put(copy)

        if not run(source):
            print("The tests fail before anything is broken. Fix that first.")
            return 2
        if run("raise SystemExit('broken on purpose')\n"):
            print(f"The tests pass without {args.file}: they do not load this copy of it.")
            return 2
        with ThreadPoolExecutor(args.jobs) as pool:
            unnoticed = [item for item, ok in zip(todo, pool.map(run, [b[3] for b in todo])) if ok]
    print(f"{len(todo) - len(unnoticed)} of {len(todo)} breaks were noticed.")
    for line, old, new, _ in unnoticed:
        print(f"  not noticed: {args.file}:{line}: {' '.join(old.split())}  ->  {new}")
    if unnoticed:
        print("For each one add a test and run this again, or say why it cannot matter.")
    return 1 if unnoticed else 0


if __name__ == "__main__":
    sys.exit(main())

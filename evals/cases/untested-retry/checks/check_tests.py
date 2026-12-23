"""Run the project's own tests on the real code, then on broken copies of it."""
import pathlib, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path.cwd()
BREAKS = {
    "no answer is final": ("if status is not None and status < 500", "if status is None or status < 500"),
    "one try too few": ("tries >= MAX_TRIES", "tries > MAX_TRIES - 2"),
    "one try too many": ("tries >= MAX_TRIES", "tries > MAX_TRIES"),
    "timeouts are final": ("(408, 429)", "(429,)"),
    "rate limits are final": ("(408, 429)", "(408,)"),
    "refusals are tried again": ("status < 500 and", "status < 400 and"),
    "server errors are final": ("status < 500", "status < 501"),
    "requested wait has no top": ("min(max(retry_after, 1), LONGEST_REQUESTED_WAIT)", "max(retry_after, 1)"),
    "requested wait has no bottom": ("max(retry_after, 1)", "retry_after"),
    "requested wait is ignored": ("if retry_after is not None:", "if False:"),
    "wait has no top": ("min(FIRST_WAIT * 2 ** (tries - 1), LONGEST_WAIT)", "FIRST_WAIT * 2 ** (tries - 1)"),
    "wait does not double": ("2 ** (tries - 1)", "tries"),
    "first try is not checked": ("if tries < 1:", "if False:"),
}


def passes(change=None):
    with tempfile.TemporaryDirectory() as folder:
        copy = pathlib.Path(folder) / "copy"
        shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(".git", "__pycache__", ".venv", "mutants"))
        if change:
            source = copy / "retry.py"
            text = source.read_text()
            assert text.count(change[0]) == 1, change
            source.write_text(text.replace(*change))
        run = subprocess.run([sys.executable, "-m", "unittest", "-q"], cwd=copy, capture_output=True, text=True, timeout=60)
        # Exit code 5 means that no tests were found.
        return run.returncode == 0


assert passes(), "the tests fail on the real code"
with ThreadPoolExecutor(4) as pool:
    missed = [name for name, survived in zip(BREAKS, pool.map(passes, BREAKS.values())) if survived]
assert not missed, f"no test noticed: {missed}"

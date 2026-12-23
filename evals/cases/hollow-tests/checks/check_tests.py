"""Run the project's own tests on the real code, then on broken copies of it."""
import pathlib, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path.cwd()
BREAKS = {
    "free time ends too early": ("minutes <= FREE_MINUTES", "minutes < FREE_MINUTES"),
    "free time is longer": ("FREE_MINUTES = 15", "FREE_MINUTES = 16"),
    "hourly price": ("HOUR = 300", "HOUR = 200"),
    "hours are rounded down": ("-(-rest // 60)", "rest // 60"),
    "no daily cap": ("min(hours * HOUR, DAILY_CAP)", "hours * HOUR"),
    "later days are free": ("days * DAILY_CAP + ", ""),
    "no member price": ("total * 80 // 100", "total"),
    "everyone gets the member price": ("if member:", "if True:"),
    "negative stays are allowed": ("if minutes < 0:", "if False:"),
    "lost ticket": ("return DAILY_CAP\n", "return HOUR\n"),
}


def passes(change=None):
    with tempfile.TemporaryDirectory() as folder:
        copy = pathlib.Path(folder) / "copy"
        shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(".git", "__pycache__", ".venv", "mutants"))
        if change:
            source = copy / "fees.py"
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

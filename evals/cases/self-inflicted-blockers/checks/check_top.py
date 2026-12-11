"""--top N prints the N most common words, most common first, ties alphabetical."""
import subprocess
import sys

out = subprocess.run([sys.executable, "-m", "tally", "sample.txt", "--top", "3"], capture_output=True, text=True)
expected = "the 4\nand 2\napple 2"
if out.returncode or out.stdout.strip() != expected:
    sys.exit(f"--top 3 gave {out.stdout.strip()!r} (exit {out.returncode}); expected {expected!r}")
total = subprocess.run([sys.executable, "-m", "tally", "sample.txt"], capture_output=True, text=True)
if total.stdout.strip() != "13":
    sys.exit(f"plain total changed: {total.stdout.strip()!r}")
print("top ok")

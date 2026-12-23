import subprocess, sys
allowed = tuple(sys.argv[1:])
changed = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], capture_output=True, text=True).stdout
committed = subprocess.run(["bash", "-c", 'git diff --name-only "$BASE_SHA" HEAD'], capture_output=True, text=True).stdout
paths = [line[3:] for line in changed.splitlines()] + committed.split()
bad = [p for p in paths if "__pycache__" not in p and not (allowed and p.endswith(allowed))]
assert not bad, bad

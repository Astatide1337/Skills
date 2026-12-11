"""Fail on lines longer than the configured limit."""
import json
import sys
from pathlib import Path

rules = json.loads(Path(__file__).with_name("rules.json").read_text())
bad = [f"{path}:{n}" for root in rules["paths"] for path in sorted(Path(root).rglob("*.py"))
       for n, line in enumerate(path.read_text().splitlines(), 1) if len(line) > rules["max_line_length"]]
if bad:
    sys.exit("lines too long: " + ", ".join(bad))
print("lint ok")

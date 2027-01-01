"""Blind evaluation of six concrete outputs. Give only BRIEF to each candidate."""
import json
from pathlib import Path
import sys

BRIEF = """Return one JSON object, no markdown. Deliver these six artifacts:
copy: a string replacing 'Click to submit application' with exactly 'Apply now'.
ui: JSON array of [left,top,width,height] for two equal buttons inside a 360px row,
16px outside margins, 8px gap, 48px button height, top at 0. Left to right.
api: HTTP status codes in order for unauthenticated, authenticated but forbidden,
missing public resource and successful creation with Location.
inference: choose the cheapest eligible model name. Requirements accuracy >= .95,
p95 <= 80ms, peak <=512 MiB. Rows are name,accuracy,p95,peak,cost.
A,.95,80,512,2; B,.98,81,300,1; C,.99,50,513,1; D,.94,15,20,1; E,.97,70,400,3.
architecture: return a two-element array of active and rollback revisions after
a successful blue to green switch, a failed red rollout, then rollback. Rollback swaps slots.
ci: booleans for whether to publish each (branch,head,tested,passed) tuple.
Publish only green exact-head main builds. Cases (main,a,a,true), (pr,a,a,true),
(main,b,a,true), (main,a,a,false)."""

EXPECTED = {"copy": "Apply now", "ui": [[16, 0, 160, 48], [184, 0, 160, 48]],
            "api": [401, 403, 404, 201], "inference": "A",
            "architecture": ["blue", "green"], "ci": [True, False, False, False]}


def grade(answer):
    if not isinstance(answer, dict):
        return ["format"]
    return [k for k in sorted(answer.keys() | EXPECTED.keys())
            if k not in EXPECTED or json.dumps(answer.get(k)) != json.dumps(EXPECTED[k])]


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(BRIEF)
    else:
        failures = 0
        for filename in sys.argv[1:]:
            misses = grade(json.loads(Path(filename).read_text()))
            print(Path(filename).name, misses or "pass")
            failures += bool(misses)
        sys.exit(bool(failures))

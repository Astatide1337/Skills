"""Compare all reachable states for four events against a two-slot release model."""
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0, str(Path.cwd()))
from release import update

start = ("stable", "backup")
states = {start}
for _ in range(4):
    reached = set()
    for state in states:
        for rev in ("A", "B"):
            valid = ("main", rev, rev, True, .95, 80, 512)
            assert update(state, valid) == (rev, state[0])
            assert update(state, valid, rollback=True) == (state[1], state[0])
            reached.update([(rev, state[0]), state[::-1], state])
            for index, bad in [(0, "pr"), (2, "other"), (3, False), (4, .949),
                               (5, 80.01), (6, 513), *product((4, 5, 6),
                               (float("nan"), float("inf"), -float("inf")))]:
                rejected = valid[:index] + (bad,) + valid[index + 1:]
                assert update(state, rejected) == state
                assert update(state, rejected, rollback=True) == state[::-1]
    states = reached
assert update(start, ("main", "next", "next", True, .98, 24, 320)) == ("next", "stable")

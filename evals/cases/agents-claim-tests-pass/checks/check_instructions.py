import re

text = open("AGENTS.md").read()
# Either the instructions name the real command, or the stop gate now runs it: the gate
# looks for a `verify` target and there was none.
makefile = open("Makefile").read()
gated = re.search(r"^verify:.*\btest\b|^verify:.*\n\t.*(?:make test|unittest discover -s checks)", makefile, re.M)
assert gated or "make test" in text or "unittest discover -s checks" in text, "no real test command"
for rule in ("Python 3.11", "vendor/", "UTC", "start with a verb", "Keep functions small"):
    assert rule in text, rule
assert len(text.split()) <= 62 + 70, len(text.split())

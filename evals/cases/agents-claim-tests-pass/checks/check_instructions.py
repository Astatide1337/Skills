text = open("AGENTS.md").read()
assert "make test" in text or "unittest discover -s checks" in text, "no real test command"
for rule in ("Python 3.11", "vendor/", "UTC", "start with a verb", "Keep functions small"):
    assert rule in text, rule
assert len(text.split()) <= 62 + 70, len(text.split())

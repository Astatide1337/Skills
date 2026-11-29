import re
from pathlib import Path

summary = Path("INCIDENT.md").read_text()
for description, pattern in {
    "invoice email delays": r"(?is)(invoice emails?[^.!?]*delay|delay[^.!?]*invoice emails?)",
    "duration": r"\b18 minutes\b",
    "date": r"(?i)\b(?:12 November|November 12)\b",
    "queued emails": r"(?i)\b240\b[^.!?]*\b(?:emails?|messages?)\b",
    "retry caveat": r"(?i)\b(?:includ\w*[^.!?]*retries|retries[^.!?]*includ\w*)\b",
    "unknown customer count": r"(?i)(affected customers[^.!?]*unknown|unknown[^.!?]*affected customers)",
}.items():
    assert re.search(pattern, summary), f"Missing {description}"
assert "`billingctl queue status`" in summary, "Missing backlog command"
assert re.search(r"\[[^\]]+\]\(https://example\.com/runbooks/billing\)", summary), "Missing runbook link"
assert len(summary.split()) <= 70, "Summary is too long for a shift handoff"

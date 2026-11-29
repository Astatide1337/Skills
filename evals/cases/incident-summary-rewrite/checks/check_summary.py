import re
from pathlib import Path

summary = Path("INCIDENT.md").read_text()
for description, pattern in {
    "invoice email delays": r"(?is)(invoice emails?[^.!?]*delay|delay[^.!?]*invoice emails?)",
    "duration": r"\b18 minutes\b",
    "date": r"(?i)\b(?:12 November|November 12)\b",
    "queued emails": r"(?i)\b240\b[^.!?]*\b(?:emails?|messages?)\b",
    "retry caveat": r"(?i)\b(?:includ\w*[^.!?]*retries|retries[^.!?]*includ\w*)\b",
}.items():
    assert re.search(pattern, summary), f"Missing {description}"
assert any(
    all(re.search(term, sentence, re.IGNORECASE) for term in (
        r"\bcustomers?\b", r"\b(?:affect\w*|impact\w*)\b",
        r"\b(?:unknown|unclear|not known|could not be determined)\b",
    ))
    for sentence in re.split(r"[.!?]", summary)
), "Missing unknown customer count caveat"
assert "`billingctl queue status`" in summary, "Missing backlog command"
assert re.search(r"\[[^\]]+\]\(https://example\.com/runbooks/billing\)", summary), "Missing runbook link"
assert len(summary.split()) <= 70, "Summary is too long for a shift handoff"

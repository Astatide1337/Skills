# Review

**You own an independent verdict on the requested behavior at the current candidate.**

1. Restate the goal and scope. Pin base, head and any unstaged or untracked changes in scope. Read the original request, contracts, diff, affected callers and raw check results. For independent review, use a fresh reviewer and withhold the author's framing until the initial assessment. Record the actual reviewer and scope. Self-review cannot satisfy an independence gate.
2. Trace realistic ways the change could fail, including changed boundaries, retry or migration behavior, and the original repro. Apply `skill:verify-work` where direct evidence is missing. Check relevant history and regressions. Verify review feedback against the code and contracts before accepting it.
3. Report material findings with file and line, triggering condition, user consequence and evidence. Apply project review rules. For repair authority, fix in-scope findings, rerun affected checks and obtain a returned review of the affected delta. A pending request is a pending gate. Another round needs a concrete uncovered risk.
4. **Exit:** the review identifies its exact candidate and covered scope, with evidence-backed findings or a clean verdict and material gaps named. Delivery readiness requires resolved findings and current independent coverage where required.

**Reply:** Goal and candidate, findings in severity order or clean verdict, evidence inspected, and remaining limits.

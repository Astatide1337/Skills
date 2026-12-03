# Review

**You own an independent verdict on the requested behavior at the current candidate.**

1. Restate the goal and scope. Pin base, head and any unstaged or untracked changes in scope. Read the original request, contracts, diff, affected callers and raw check results. For independent review, use a fresh reviewer and withhold the author's framing until the initial assessment. For a requested Sol review, use the named Sol version or the latest available Sol. Record the actual reviewer and scope. Self-review cannot satisfy an independence gate.
2. Trace realistic ways the change could fail, including changed boundaries, retry or migration behavior, and the original repro. Apply `skill:verify-work` where direct evidence is missing. Check relevant history and regressions. Verify review feedback against the code and contracts before accepting it.
3. Report material findings with file and line, triggering condition, user consequence and evidence. Apply project review rules. For repair authority, fix in-scope findings and rerun affected checks. Obtain a returned review of the delta only for a non-trivial repair; verify a trivial correction directly. A pending request is a pending gate. Block only on a bug a user would hit, a broken gate or a false claim, and record other findings without blocking. Run at most one more round, scoped to a non-trivial repair; after it, verify further repairs directly; owner gates still apply.
4. Start every drafted or posted PR/MR comment with `> <model slug>, responding on behalf of Soham.` Use the exact runtime slug when available and `> AI assistant, responding on behalf of Soham.` otherwise. Post only when authorized and follow PR delivery's write approval rule.
5. **Exit:** the review identifies its exact candidate and covered scope, with evidence-backed findings or a clean verdict and material gaps named. Delivery readiness requires resolved findings and current independent coverage where required.

**Reply:** Goal and candidate, findings in severity order or clean verdict, evidence inspected, and remaining limits.

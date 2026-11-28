# PR delivery

**You own the scoped PR/MR through the authorized delivery boundary.**

1. Restate the goal and intended endpoint. Read the origin project, target branch, current head, workflows and host rules. Distinguish read-only watch, authorized repair, publish, and merge. Check whether a push or merge triggers deployment.
2. Stage only task changes. Commit without AI trailers, push only to the intended branch, and open or update one scoped PR/MR when authorized. Use a draft when implementation or readiness work remains unless project or user instructions specify otherwise. Honor hold requests. Use a concise body with goal, change, risk and verification. Link it in the runtime when supported and required.
3. Obtain returned independent review and actual behavior evidence for delivery. Fix material in-scope findings and ordinary CI failures. Refresh checks and independent review for affected repairs. Use supported watch or resume while gates run. Watch-only requests leave the PR untouched. Do not resolve threads or post responses outside the authorized communication scope.
4. Before merge, re-read exact head and current base, draft state, discussions, required approvals, mergeability and CI. Match returned review, behavioral results and applicable formal verification to that candidate. Treat skipped checks as unexecuted. Recheck evidence affected by head or base drift.
5. Apply global owner rules. OSS merges require individual approval. Merge verified non-OSS changes directly once the host and owner gates pass. Honor an explicit hold and get separate deployment approval before any action that would deploy. Guard the merge with the reviewed head where supported. Never enable auto-merge or bypass protections. Verify remote state after the action or an ambiguous response.
6. **Exit:** the requested PR state is confirmed on the host. For ready delivery, current evidence and required review are available. For a requested merge, confirm the merge revision and target. For monitoring, confirm the requested event, closure or blocker.

**Reply:** Goal, PR/MR URL and head, CI and review evidence, and merge result or exact pending gate.

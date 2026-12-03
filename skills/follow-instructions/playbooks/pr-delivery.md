# PR delivery

**You own the scoped PR/MR through the authorized delivery boundary.**

1. Confirm the origin project, target branch, head, workflows, host rules and authorized endpoint. Before every push or merge, inspect workflows for deployments or other actions outside the request. Every Rutgers GitLab remote write, including a push or comment, needs explicit owner approval; the delivery default does not grant it.
2. "Draft a PR/MR" means its text only; "open a draft PR/MR" creates it. For authorized delivery, stage only task changes, commit without AI trailers, push to the intended branch, and open or update one scoped PR/MR. Use a draft while work remains unless told otherwise; honor holds. Assign Soham's verified host account and read it back. The body holds the goal, the change, its risk and the requirement trace from the session file. Link it in the runtime when required.
3. Obtain returned independent review and actual behavior evidence for delivery. Fix material in-scope findings and ordinary CI failures. Refresh checks; re-review only non-trivial repairs. Watch CI until it finishes with the host's wait mechanism. Watch-only requests leave the PR untouched. Post or resolve threads only within the authorized communication scope.
4. Before merge, re-read exact head and current base, draft state, discussions, required approvals, mergeability and CI. Match returned review, behavioral results and applicable formal verification to that candidate. Skipped checks are unexecuted; a standing merge needs passing CI that exercised the reviewed change, so missing or all-skipped CI leaves the PR open. Recheck evidence affected by head or base drift.
5. Apply global owner rules. OSS merges require individual approval. Merge verified non-OSS changes once host and owner gates pass. Honor an explicit hold and get separate deployment approval before any action that would deploy. Guard the merge with the reviewed head where supported. Never enable auto-merge or bypass protections. Read back remote state after acting.
6. **Exit:** the requested PR state is confirmed on the host. For ready delivery, current evidence and required review are available. For a merge, confirm its revision and target. For monitoring, confirm the requested event, closure or blocker.

**Reply:** The session report: PR/MR URL and head, CI and review evidence, merge result or exact pending gate.

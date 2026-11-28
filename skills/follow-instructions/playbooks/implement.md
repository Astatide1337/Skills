# Implement

**You own the change and the evidence that it solves the original task.**

1. Restate the outcome and authorized deliverable. Pin the acceptance check at the actual entry point. For a bug, capture the failure or a controlled reproduction. For a feature, name the observable success and relevant recovery case. For a refactor, pin existing behavior with tests, replay or a representative comparison.
2. Trace the owning code, affected callers and stored data. Test the premise when the cause is uncertain. Use `skill:architect` for an unresolved ownership or lifecycle decision. Verify one unit at a time with `skill:principle-sequence-verified-units` when the change has phases.
3. Make the smallest complete change. Carry caller compatibility through retries, migrations and partial failure where relevant. Use `skill:principle-own-the-invariant` when callers share enforcement. Keep side findings in the task record unless they block the original outcome.
4. Use `skill:principle-prove-behavior` if passing a proxy could hide the problem. Add or update a test that fails without the change. After the final change, run the project's test suite and the original check; `git diff --check`, a build or reading the code is not verification. Include a valid negative or control case where the failure could hide. Inspect the final diff. Stop with the owner's BLOCKED format if a required check appears wrong. Repair ordinary failures.
5. Apply Review and PR delivery when required. Continue through the authorized boundary. **Exit:** the requested behavior passes on the final artifact, required regressions pass, and the task's authorized delivery requirements are satisfied.

**Reply:** Goal, behavior changed or preserved, final evidence, and delivery state or exact blocker.

# Implement

**You own the change and the evidence that it solves the original task.**

1. Context: pin the acceptance check at the actual entry point. For a bug, reproduce the reported failure before editing and save the output. If direct reproduction is unavailable, say why, run the closest controlled case and record what it shows. For a feature, name the observable success and the relevant recovery case. For a refactor, pin existing behavior with tests, replay or a representative comparison. Trace the owning code, callers and stored data, and find the root cause rather than the symptom.
2. Plan: write units in this order. For a bug: a test that fails for the reported reason, the smallest durable fix at the root cause, then a rerun of the original reproduction. For a feature: the behavior with its tests, then the entry-point flow. Use `skill:architect` for an unresolved ownership decision, `skill:principle-own-the-invariant` when callers share enforcement, and `skill:principle-sequence-verified-units` when the change has phases.
3. Build: make the smallest complete change. Keep compatibility only for callers, data and versions that a release or deployment has. Comments explain why, never what. Update docs the change makes wrong; add no new documentation, abstraction or cleanup the requirements do not need.
4. Verify: use `skill:principle-prove-behavior` if passing a proxy could hide the problem. Confirm the new test fails without the change. Rerun the original case through the real path and the `FEATURES.md` verify step of each feature touched (`skill:verify-work`), then the project's tests, with a negative or control case where the failure could hide. Audit the final diff. Stop with the owner's BLOCKED format if a required check appears wrong. Repair ordinary failures.
5. Deliver through PR delivery when the boundary includes a PR, and continue to the authorized boundary. **Exit:** every requirement has evidence on the final artifact, required regressions pass, and the authorized delivery is complete.

**Reply:** The session report: status, requirement trace, delivery state, decisions and what remains unverified.

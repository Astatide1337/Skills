## Lestatide laptop only

- Define an observable acceptance check per request. Match depth to risk. Inspect copy, test failures and boundaries, use properties for invariants, mutation for weak tests and proofs for critical state.
- Use a fresh agent-screen for each disposable GUI test from the checkout, never the desktop. Use T3 Device Local_API_37_2 for Android 17 by default. Claim only tested platforms.
- Non-login shells. Large scratch: export TMPDIR=/var/tmp before mktemp. Use `agent-build cargo …` or `agent-build cmake …` without project settings, compact-dev for quick Rust checks only. Trusted disposable tests from a checkout: `agent-job COMMAND` (private temp/target, 8 GiB, 2h, 10 GiB sampled scratch). Home, repo edits and containers persist. Use --rm and task labels.
- Sudo: separate dependent commands in ONE task terminal. Authenticate once per host rules, inspect results, then close. Never store passwords or share root.
- Before pruning consult ~/.local/state/lesta-usage/daily.json samples every five minutes. Absence proves nothing.

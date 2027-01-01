# Local verification on Lestatide

- `agent-windows check.ps1` runs one trusted self-contained script in a
  disposable Dockur Windows 11 Enterprise evaluation VM. Use ASCII or UTF-8 with BOM.
  Reserve the `AGENT-EXIT=` prefix for the runner, set `$ErrorActionPreference = 'Stop'`, and exit nonzero on failure.
  The guest has no network or shared folders. Use only for Windows behavior.
  Allow 8 GiB per worker. The ten-minute timeout includes boot.
- Docker and /dev/kvm are required. The powered-off
  base, EFI variables and TPM state live together in
  `~/.local/share/agent-windows/{base.qcow2,vars.fd,tpm}`. A new qcow2 overlay
  and separate firmware and TPM copies are discarded after each run. Renew an
  expired evaluation with authorized media or a licensed image. Install windows-worker.cmd in the test account Startup folder. The guest must
  run test.ps1 from CD on login, send TEST-PASS or TEST-FAIL followed by output
  to COM1, then shut down. Keep the base private and offline.
- Default to T3 Device Local_API_37_2 (Android 17, Google APIs x86_64). Choose older devices for compatibility checks.
- Run `agent-android` in a task terminal for a fresh Docker Android 14 emulator.
  Analytics are disabled. Each run uses its own internal Docker network without internet access. Use the printed transport for builds and instrumentation tests.
  Stop the launcher when done. For interactive tests select that transport in T3 Device. Use Local_API_35 for Android 15.
- Use Apple verification on xcode-27 for macOS 27, Safari and the latest available iPhone 18 Pro simulator runtime on that runner. Check versions in the run logs. The local Dockur macOS 15 guest is persistent and shared. Use only on a
  separately authorized host. It has outbound network access. If
  `docker inspect -f "{{.State.Running}}" agent-macos-macos-1` prints true,
  leave the existing session alone. Otherwise start it
  with `docker start agent-macos-macos-1`. Open http://127.0.0.1:8006 locally.
  Shut down from the Apple menu when finished if you started it. No personal
  accounts or secrets. Its disk is in `~/.local/share/agent-macos`.
  `macos.yml` records the pinned configuration. It requires the cached image.
- `verified-push` is an opt-in Git pre-push hook for checkouts without hosted
  branch protection. Install by symlinking the hook to the executable in a
  trusted versioned copy of this tree. Never replace existing hooks. It checks
  one clean, checked-out revision per push, including linked worktrees within trusted paths.
  For a worktree outside home, set AGENT_GATES_TRUSTED to its exact trusted path. Multiple
  refs for that commit share a check. Delete-only pushes need no test. Inspect
  the output and run separate behavioral checks. Local hooks cover ordinary Git
  pushes only. API writes and other machines need independent enforcement.

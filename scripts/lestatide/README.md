# Local verification on Lestatide

- `agent-windows check.ps1` runs one trusted self-contained script in a
  disposable Windows 11 Enterprise evaluation VM. Use ASCII or UTF-8 with BOM,
  set `$ErrorActionPreference = 'Stop'`, and exit nonzero on failure.
  No network, host mounts or interactive session. Use only for Windows behavior.
  Allow 8 GiB per worker. The ten-minute timeout includes boot.
- The private KVM runtime is in `~/.local/opt/agent-virt/usr`. The powered-off
  base, EFI variables and TPM state live together in
  `~/.local/share/agent-windows/{base.qcow2,vars.fd,tpm}`. A new qcow2 overlay
  and separate firmware and TPM copies are discarded after each run. Renew an
  expired evaluation with authorized media or a licensed image. Install windows-worker.cmd in the test account Startup folder. The guest must
  run test.ps1 from CD on login, send TEST-PASS or TEST-FAIL followed by output
  to COM1, then shut down. Keep the base private and offline.
- `verified-push` is an opt-in Git pre-push hook for checkouts without hosted
  branch protection. Install by symlinking the hook to the executable in a
  trusted versioned copy of this tree. Never replace existing hooks. It checks
  one clean, checked-out revision per push, including linked worktrees within trusted paths.
  For a worktree outside home, set AGENT_GATES_TRUSTED to its exact trusted path. Multiple
  refs for that commit share a check. Delete-only pushes need no test. Inspect
  the output and run separate behavioral checks. Local hooks cover ordinary Git
  pushes only. API writes and other machines need independent enforcement.

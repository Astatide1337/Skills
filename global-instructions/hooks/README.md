# Agent gates

These hooks run repository checks, detect common attempts to bypass them, and
report whether verification finished. The optional completion and choice guards
call a trusted checker for a specific task. CI can enforce the test-integrity
check when the repository requires its status.

Local hooks have documented retry limits and failure modes. They do not make
all agent actions safe or prove that every requested outcome is complete.

## What runs

| Piece | When | Effect |
|---|---|---|
| `agent_gates.py session-start` | Session start | Shows the agent the installed runbook table. Snapshots the repository's working tree, including uncommitted and untracked files, and lists existing Docker containers, images, volumes, custom networks and kind clusters. |
| `agent_gates.py prompt` | Each message from the user | Names the open runbook and asks for another when the request has moved on. |
| `agent_gates.py guard` | Before `Bash`, `Edit`, `Write`, `MultiEdit`, `NotebookEdit` | Snapshots any other repository the tool is about to touch. Refuses `--no-verify`, `git commit -n`, `HUSKY=0`, `SKIP=…`, `core.hooksPath` changes (reads are allowed), commit or merge messages that carry an AI `Co-Authored-By` or `*-Session` trailer, and edits to the gate's state or Claude Code's hook settings. Holds the first call until the agent has opened a runbook. |
| `agent_gates.py format` | After `Edit`, `Write`, `MultiEdit` | Formats the file with the project's own Biome, Prettier, Ruff or gofmt, when the project configures one. Never runs a binary committed to the repository. |
| `agent_gates.py stop` | Before the agent stops | For every repository that changed this session, runs the integrity check and the verify command. Blocks failed stops within the retry limit below. Flags local resources the session created and left behind. |
| `test_integrity.py` | Locally or in CI | Fails on removed tests, new skip/only/todo markers in existing tests, and edits to lint, type, test-runner or verify configuration. Reports workflow edits without failing. |
| `.github/workflows/test-integrity.yml` | Pull requests in application repositories | Runs the integrity check against the base branch. A human approves an intentional change with a label. |

### The runbook gate

- **What it does.** The session starts with the table from the installed `follow-instructions` skill in context. Until the agent opens one `runbooks/*.md` file, or `shared/worker.md` for delegated work, the guard refuses its shell commands and edits and shows the table again. Listing, naming or searching the files does not count, and neither does a project's own `runbooks/` folder.
- **When the work changes.** Each later message comes with one line naming the open runbook, so the agent opens another when the request moves on. The first edit to a project file under `understand`, `plan` or `review` is refused once with the same advice. An HTML page under `plan` is allowed, because that is how a plan is delivered.
- **It cannot trap an agent.** After 3 refusals the session continues without a runbook.
- **Who it skips.** Subagents, which work from their parent's brief, machines where the installed skill has no runbooks, and sessions with `AGENT_GATES_RUNBOOK=off`, for scripted runs that need no routing.
- **What it does not do.** It cannot tell whether the agent chose the right runbook or followed it. The evals measure that.

### The stop gate

- **Only checks what this session changed.** A repository counts as changed when its working tree differs from the session-start snapshot. A read-only session is never verified, even in a dirty repository, and edits you made before the session are never blamed on the agent.
- **Checks every repository the session touched.** That covers the session's own repository, any repository an edit or command reached, and git worktrees created during the session. If no snapshot exists (for example, the state was lost), it compares against `HEAD` at the session's start from the reflog, then the upstream branch, and says so.
- **Finds the verify command** from, in order: `AGENT_VERIFY_CMD`; a `verify` script in `package.json`, run with the lockfile's package manager; or a `verify:` target in a `Makefile` or `justfile`. A repository without one gets an explicit unverified notice and the integrity check.
- **Runs verify only on trusted paths.** It runs only under `AGENT_GATES_TRUSTED` (paths separated by `:`, defaulting to your home directory). Elsewhere it notifies you instead of running. It also notifies instead of blocking when the runner (`just`, `pnpm` and so on) is not installed.
- **On failure,** the agent sees the last 80 lines of output and is told to fix the cause, not the check. Each turn gets 3 attempts. After that the agent may stop, with a notice that the work is unverified, and that unchanged tree is not verified again. A new turn starts fresh.
- **Avoids rerunning.** A passing tree is remembered per checkout and command, including untracked junit.xml and lcov.info reports. Other changes during verification invalidate the result. A timed-out verify has its whole process group stopped.
- **Integrity findings** appear even while verify fails. A finding blocks once and asks the agent to restore the check, or to name each item if you asked for the change. After that you get a notice on every stop instead, so you always see it. An approved finding does not block again when unrelated files change.
- **Leftover resources** are Docker containers, images, volumes and custom networks, and kind clusters, that appear after the session-start listing and still exist at stop. Each is shown with its exact removal command. Each resource blocks once; after that it is a notice on every stop, so a resource kept on purpose, or one another program created, does not trap the agent. A kind whose tool is missing, fails or does not answer within `AGENT_GATES_RESOURCE_TIMEOUT` seconds (default 5; a tool that times out is not asked again) is skipped rather than treated as clean, and sessions with no start listing are not checked. The repository snapshot is saved before the listing, so a slow daemon cannot lose it. Resources other software creates during the session are listed too. Set `AGENT_GATES_RESOURCES=off` to skip this check.
- **Internal errors** produce a "this stop was not checked" notice rather than passing silently.

State lives in `${XDG_STATE_HOME:-~/.local/state}/agent-gates/`; override it with `AGENT_GATES_STATE`. `AGENT_VERIFY_TIMEOUT` defaults to 540 seconds.

## Install (Claude Code)

Installing is an explicit, per-machine choice, like `global-instructions/AGENTS.md`:

1. Copy the `hooks` block from `claude-settings.example.json` into `~/.claude/settings.json`, or into one project's `.claude/settings.json` to try it there first.
2. Replace `$SKILLS_DIR` with the absolute path of this checkout.
3. Optionally set `AGENT_GATES_TRUSTED` to the directories whose verify commands may run.
4. Run `/hooks` in Claude Code and confirm all five are listed.

Requires Python 3.11+ as `python3` and `git` on `PATH`. Verification and formatting
also require the project’s own tools.

## Install for every agent on a machine

One root-owned copy covers both hosts, including agents started by T3 or
OpenBot. Codex reads it as system hooks, which need no per-user trust review.

```sh
sudo scripts/install-managed-gates.sh <commit> codex claude
```

It writes `/etc/codex/hooks.json`, `/etc/claude-code/managed-settings.json`
and the hook bundle under `/usr/local/lib/agent-gates/<commit>`. Leave out
`claude` where `~/.claude/settings.json` already registers the gates, or they
run twice. Do not put the hooks in `/etc/codex/requirements.toml`: Codex Cloud
refuses to launch from a machine that has one. The script removes the
one its first version wrote, unless it was edited since. It refuses to replace a file it did not write. To remove the gates,
delete those two files. New sessions pick up the change.

## Task acceptance in Codex and T3

The existing `stop` check verifies changed code. It cannot detect a missing
deliverable when the agent changed nothing. The separate `completion` command
runs a task-specific acceptance check on every `Stop`, without relying on
changes or the assistant's final wording:

```sh
python3 agent_gates.py completion python3 /trusted/task_acceptance.py < hook-input.json
```

Select and review the checker for the task. Keep its code outside directories
the agent can write. Trusting a hook definition does not protect every script
it calls. A checker written by the implementing agent is not an independent
judge of that agent’s work. The hook takes its command only from configuration,
never from the event payload, final reply or transcript.

The command runs in the event's working directory, without a shell, with the
event JSON on stdin so a trusted checker can locate the actual session's evidence.
Event fields and assistant narration are not acceptance or approval; never let
them choose a command, redefine the requirement or fabricate a returned review.
If the checker command is missing, the hook requests another continuation,
subject to the limit below. The checker must exit zero and print exactly one
JSON object with `status` and a nonempty `reason`.
Do not print credentials or other diagnostics into this output.

| Checker status | Hook behavior |
| --- | --- |
| `complete` | Allows stopping. The checker is responsible for proving the actual task outcome. |
| `incomplete` | Returns `decision: block` and the reason, requesting another native continuation. |
| `blocked`, `waiting`, `cancelled` | Allows stopping with an explicit **not complete** notice. The checker must establish the missing permission or dependency, pending operation, or cancellation from actual state; an assistant assertion is insufficient. |
| Invalid output, nonzero exit, timeout | Reports an unavailable check and requests recovery; never counts as acceptance. |

It requests at most two continuations per stop episode. After that it yields
with a notice that acceptance failed and manual attention is needed.
A new user turn resets the allowance. Missing continuation state also yields an
explicit unchecked notice. `Interrupt` and `SessionEnd` do not run the checker.
`AGENT_VERIFY_TIMEOUT` limits the checker run. Timeout and cancellation terminate
its process group; checkers that launch detached processes must own their cleanup.

`codex-completion.example.json` shows an opt-in `Stop` registration. Replace its
absolute paths and merge it alongside existing hooks rather than overwriting
them. Codex requires review and trust of non-managed definitions; see the
[official hook reference](https://learn.chatgpt.com/docs/hooks). Do not bypass
trust or install it globally to test it. First exercise a separate owned Codex
home and disposable workspace, and verify the runtime actually invokes it.

A missing or broken hook bundle can allow an action without checking it. Verify
that the complete bundle, including `test_integrity.py`, loads and is invoked
before relying on it. Test every tool path you intend to cover. Native Codex
invocation does not establish T3 integration.

The checker proves only its explicit task requirements. A passing test suite
supports completion only when it covers the requested deliverable.

### Parent acceptance

A worker can end after the Stop hook exhausts its repair attempts. A runtime's
finished-run status does not establish task acceptance. Before accepting the
returned work, the parent runs the same reviewed task checker again:

```sh
# Run in the candidate workspace.
python3 /path/to/Skills/global-instructions/hooks/agent_gates.py accept \
  python3 /trusted/task_acceptance.py
```

`accept` executes the configured command in the parent's current working
directory and prints its verdict. Omitted stdin supplies `{}`; pipe a JSON
object when the checker needs context. The checker validates its required inputs.
Only `complete` returns exit 0. Incomplete, blocked, waiting and cancelled
return 1; a missing, failed, timed-out or invalid checker returns 2 with
`status: unavailable`. Invalid context is rejected before the checker runs.
There is no retry allowance or cached pass. Context fields cannot select a
command, change its working directory or supply a verdict.

Choose the checker before delegation from the original request and approved
requirements. It must inspect current artifacts and underlying check results,
including additional agreed cases and required review. Bind retained evidence
to the tested source and contract; reject missing or stale evidence. Have its
requirements and valid/invalid controls reviewed separately from implementation.
The parent inspects the verdict and raw evidence, resolves failed obligations,
and reruns acceptance after repairs. A false claim about an earlier check also
needs correction; running a later check cannot make that history true.

For T3, locate the project's active hook source through Codex `/hooks` in that
environment before registering definitions. A linked worktree may load hooks
from the main checkout instead of its own `.codex` directory. Preserve existing
definitions and use the supported review and trust flow. Project discovery may
also require a `.codex` directory in the target worktree, even when definitions
come from the main checkout. Confirm the source and exact commands in `/hooks`
from the target workspace. This repository does not install task-specific
registrations automatically.

Use an owned workspace first and check actual invocation through T3. When a
definition is shared, scope its task commands to the native session's workspace:

```sh
python3 /path/to/hooks/agent_gates.py completion --cwd /absolute/task-worktree \
  python3 /trusted/task_acceptance.py
```

`choice-guard` accepts the same option. `--cwd` matches the event's absolute
`cwd` after resolving symlinks; it does not match descendants or tool target
paths. Events outside that workspace return `{}` without running the checker
or changing continuation state. Missing or invalid event paths remain unchecked
or rejected; they cannot establish acceptance. Confirm both target rejection
and an unaffected session before relying on a shared definition. This selects
sessions; it does not contain their writes or protect the checker from them.
Parent `accept` has no scope option and always runs its configured checker.

The parent must invoke `accept`; Skills cannot make T3 invoke it or prevent every
possible unchecked handoff. Full-access processes can also modify external
checker files. Use real write isolation when protection is required; an external
path or a hash alone supplies no such protection.

## CI check for application repositories

```yaml
on:
  pull_request:
    types: [opened, synchronize, reopened, edited, labeled, unlabeled]
permissions:
  contents: read
  pull-requests: read
jobs:
  integrity:
    uses: Astatide1337/Skills/.github/workflows/test-integrity.yml@<sha>
    with:
      skills-ref: <same sha>
      approvers: your-login
```

- **Make it a required status check.** Otherwise a PR can delete the job.
- **Pin both refs to the same commit** so the checker cannot change underneath you.
- **To remove a test nobody needs,** add `Removed test: path/to/test_file.py: <why>` to the PR description, one line per file, with a reason of at least three words. It counts only on a pull request opened by one of `approvers`, and only for removed tests; skip markers and changed settings still need a label.
- **To approve any other intentional change,** apply `tests-ok:<full-head-sha>` or `gates-ok:<full-head-sha>`. Create the label with the PR's full 40-character head SHA. Only human label events from `approvers` count. New commits need new labels; unsuffixed or old-head labels never approve a change.

Run the same check locally before pushing:

```bash
python3 global-instructions/hooks/test_integrity.py --repo /path/to/app --base origin/main --head WORKTREE
```

## Limits

- **Counting is a heuristic.** It is line-based for JS/TS, Python and Go, totaled per language, so moving tests between files is not a removal. It catches deleted and skipped tests. The stop gate asks about each finding once: a test of code you asked to remove, or one shown to be useless, may stay deleted if the agent names it. The count cannot judge whether the remaining tests are any good. A new test file that skips itself, such as integration tests gated on an environment variable, does not count as weakening.
- **Adding checks.** An npm `verify` chain may append existing unchanged checks with `&&`
  without a human label. A new chain must include all existing root lint, typecheck,
  test, format:check and check scripts and cannot shadow Make or Just. Removals,
  changed check bodies, failure masking and other shell rewrites still need review.
- **Not everything is watched.** It covers Makefile and justfile only through the `verify` target and its prerequisites, and `package.json` only through check scripts and the scripts they call. It does not watch every possible test-selection setting.
- **The guard matches patterns.** It catches common hook bypasses, not every way to disable a check. The trailer check reads only a message written in the command itself, not one from a `-F` file or an editor. A required CI check provides another check at PR delivery.
- **Registrations are host-specific.** The Claude verification/guard/format
  example and Codex task-acceptance example register different commands. Confirm
  the selected host invokes the intended commands before relying on them.
  The CI check is independent of the agent host.

## Opt-in pending-choice pre-tool guard

`agent_gates.py choice-guard COMMAND [ARG ...]` provides a separate exit-2
`PreToolUse` adapter. Register it only with a host that supports this denial
protocol, and check registration, trust and actual dispatch coverage. It sends
the event JSON to the explicitly configured
checker on stdin, without a shell, in the event working directory. The checker
must exit zero and return exactly `{"status":"allow|block|unavailable",
"reason":"nonempty explanation"}` (choose one status). Only `allow` permits
the action. Blocked, unavailable, invalid, failed and timed-out checks return
exit 2 with a diagnostic on stderr; unlike the completion check, this
boundary never exhausts a retry allowance and then permits the action.
It uses the same timeout and process-group cleanup as completion checks.

For an isolated Claude experiment, add a **separate** `PreToolUse` entry with
matcher `.*` and command
`python3 /trusted/Skills/global-instructions/hooks/agent_gates.py choice-guard python3 /trusted/task_choice_check.py`.
Keep the existing bypass guard. The matcher must cover shell, edit, delegation
and connector actions too; a shell command can write files and a delegate can
perform dependent work. No registration is installed by this repository.

The trusted checker must know which decision needs a user answer and which
actions depend on it. Register only those decisions, not every question. Allow
read-only actions, independent work, routine choices and choices already settled
by the request. Record actual later user
authorization before releasing dependent actions; delivery of a question,
a recommendation, elapsed time and assistant assertions are not answers.
Unknown action semantics return `unavailable`, not an inferred permission.
Do not classify shell or nested tool actions as read-only by tool name alone.

Keep checker code and authority state outside the agent's writable workspace.
An agent-editable decision file cannot enforce the agent’s authority.
The runtime must tie the tool event to authenticated session and user events.
Serialize permission updates with dispatch so an action cannot use a stale
decision. Check delegated and connector actions too. The subprocess tests use explicit file/action contracts and
a temporary authority file controlled by the test. They test the interface, not
general action classification or integration with a runtime.

**Runtime boundary:** a Stop hook is too late to prevent dependent edits. Read
the selected host's hook contract, including its denial, continuation and
nested-tool behavior; for Codex, start with the
[official hook reference](https://learn.chatgpt.com/docs/hooks).
Review the exact definitions through the host's supported trust flow in an owned
environment before testing. Discovery and trust are separate from invocation.
Do not forge trust state or use a bypass flag.

Before claiming runtime integration, observe a denied test write, a later user
authorization that allows the write, and a failed completion check that makes
the agent continue. Cover each actual tool path: persistent `write_stdin`, hosted tools and tools that opt
out may not receive a new pre-tool event. A malformed hook can fail without
denying an action, so protocol tests are necessary but not sufficient. Direct
Codex evidence does not establish T3 invocation or resumption. T3 registration
and event coverage need their own integration tests. These examples do not
authorize global installation or product changes.

On Lestatide, the exact Desktop checkouts in `desktop_checks.py` have fallback
commands when the project provides no standard entry point. The normal trusted
path and timeout rules still apply. Fleet and personalAPI check documents and
local links. Gitlab checks Python syntax only and needs a session snapshot or Git baseline
for change tracking. Chalk runs ruler, engine, story, control and type checks
inside the hook. Run the full renderer separately with `npm run check`. A green static check cannot establish runtime behavior.

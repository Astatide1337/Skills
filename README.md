# Astatide Skills

Ten runbooks for the kinds of work agents do for one owner, and eight skills for
the tools they need. Every task starts by opening one runbook from
[follow-instructions](skills/follow-instructions/SKILL.md).

## Install

```sh
git clone --branch main --single-branch https://github.com/Astatide1337/Skills.git
cd Skills
./scripts/install.sh --list
./scripts/install.sh --all --target ~/.agents/skills
```

Use `~/.claude/skills` for Claude Code or `~/.config/opencode/skills` for OpenCode.
The legacy Codex path `~/.codex/skills` is also supported. Always choose the target
explicitly. Installation replaces selected packages, including local edits.

To install only selected skills:

```sh
./scripts/install.sh --target ~/.agents/skills \
  --skill follow-instructions --skill web-interface
```

The installer copies local files; it does not fetch sources or execute bundled
scripts.

## Use

Give the agent the task and any restrictions:

```text
Fix the search filter and verify the regression. Keep this local.
Review this PR for correctness and security. Do not change the code.
Implement the approved plan, resolve review findings and finish CI.
```

The agent names its runbook in the first line of its first message. If it chose
the wrong one, say so. If the work itself goes wrong, fix that one file.

The [global instructions](global-instructions/AGENTS.md) include personal defaults
for PR delivery and environment access. Installing skills does not install those
instructions. Review them before choosing to use them. Under those defaults,
implementation includes a scoped PR unless restricted. Work originating under
the owner's `~/Desktop/OSS/` folder and all OpenShift-related work need approval
for each merge. Other work has standing merge approval after verification. The
[delivery steps](skills/follow-instructions/shared/deliver.md) describe
the evidence and host checks. The same work needs approval for each production
deployment; other verified work is deployed without asking.

The [global delegation and review rules](global-instructions/AGENTS.md#delegation-and-review)
cover model selection, independent review and what the integrating agent owns.

## Runbooks

| When the owner wants | Runbook |
| --- | --- |
| Code or text in a repository changed | [build](skills/follow-instructions/runbooks/build.md) |
| One change, document or app judged | [review](skills/follow-instructions/runbooks/review.md) |
| A site, deploy, alert or cluster working | [live-service](skills/follow-instructions/runbooks/live-service.md) |
| Their computer, phone, TV or network working | [my-machine](skills/follow-instructions/runbooks/my-machine.md) |
| An answer, with nothing changed | [understand](skills/follow-instructions/runbooks/understand.md) |
| A decision or a plan | [plan](skills/follow-instructions/runbooks/plan.md) |
| Problems found across a whole repository or setup | [audit](skills/follow-instructions/runbooks/audit.md) |
| Something that looks or sounds right | [visual](skills/follow-instructions/runbooks/visual.md) |
| Something done in a website or account | [errand](skills/follow-instructions/runbooks/errand.md) |
| Agents that behave differently | [agents](skills/follow-instructions/runbooks/agents.md) |

Every runbook has the same parts: when to use it, what the owner gets, what to
read first, the steps, the check, what to ask first and how to reply. Shared
steps for [delivery](skills/follow-instructions/shared/deliver.md),
[picking up earlier work](skills/follow-instructions/shared/pickup.md),
[useful tests](skills/follow-instructions/shared/tests.md),
[long runs](skills/follow-instructions/shared/long-run.md) and
[workers](skills/follow-instructions/shared/worker.md) live once in `shared/`.

To tune a runbook, change one line, add or run its case in `evals/cases/`
(`runbook:` in `case.yaml` names it), and keep the change only if the results
improve. The [agent gates](global-instructions/hooks/README.md) hold an agent's
first action until it has opened a runbook.

## Skills

| Skill | Use it to |
| --- | --- |
| [follow-instructions](skills/follow-instructions/SKILL.md) | Pick the runbook for a request. |
| [verify-work](skills/verify-work/SKILL.md) | Verify claims and build project-specific checkers. |
| [security-and-hardening](skills/security-and-hardening/SKILL.md) | Find and repair reachable security failures. |
| [production-safety](skills/production-safety/SKILL.md) | Check targets, permissions and recovery before operational changes. |
| [web-interface](skills/web-interface/SKILL.md) | Build and review usable, accessible web interfaces. |
| [html-artifacts](skills/html-artifacts/SKILL.md) | Create a standalone HTML report, diagram or interactive explanation. |
| [hillclimb](skills/hillclimb/SKILL.md) | Improve a measured result through controlled experiments. |
| [unslop](skills/unslop/SKILL.md) | Write or revise clear prose without changing its meaning. |
| [skill-creator](skills/skill-creator/SKILL.md) | Create, revise and evaluate skills. |

Repository utilities have their own guides:
[delivery history](scripts/delivery-history.md), [codebase knowledge](scripts/codebase-knowledge.md),
[workspace lifecycle](scripts/workspace-lifecycle.md) and [NVIDIA model inventory](scripts/nim-models.md).
The checkpoint and workspace audit CLIs are available at
`python3 scripts/checkpoint.py --help` and `python3 scripts/workspace_audit.py --help`.

## Update existing installations

Fetch and review the desired revision, then preview a sync with the supported
Python interpreter. If you use this catalog's global instructions, resync them
with the skills so they use the current delegation policy in place of the
removed agent-selection reference:

```sh
python3 scripts/sync.py --ref HEAD --target ~/.agents/skills \
  --instructions global-instructions/AGENTS.md ~/.codex/AGENTS.md
```

Add `--apply` to make the changes. Repeat `--target` for other installations and
`--instructions` for other managed instruction files such as `~/.claude/CLAUDE.md`.
Sync updates only catalog packages already present, backs up local changes and
restores them if a write fails. Unrelated skills remain untouched. Restart agent
sessions after updating.

To verify a full installation, run `python3 scripts/sync.py --check-all --ref
<commit> --target ~/.agents/skills`. Repeat `--target` to check several
roots. The command compares every package in the selected revision, reports
missing or differing paths, and exits nonzero on a mismatch. It leaves the
installed files in place. Use the ordinary preview for a partial installation.

The runbooks replaced 19 skills. After you sync the new version, retire the old
packages, for example:

```sh
for skill in agent-contracts architect code-review-and-quality create-workflow how \
  product pull-requests self-reflect systematic-debugging teach why wizard \
  writing-for-agents principle-hold-scope principle-own-the-invariant \
  principle-preserve-meaning principle-prove-behavior \
  principle-sequence-verified-units principle-test-the-premise; do
  ./scripts/install.sh --retire "$skill" --target ~/.agents/skills
done
```

Retirement removes only a known, unchanged package. Customized copies are
preserved for manual review. Sync alone does not remove retired skills or add
new ones.

Optional sync settings:

- `--claude-settings ~/.claude/settings.json` installs versioned hooks without
  replacing unrelated settings. Read the [hook guide](global-instructions/hooks/README.md)
  before enabling them; local hooks have retry limits and failure modes.
- `--instructions /path/to/rules.md ~/.codex/AGENTS.md` updates a `skills-sync`
  block while preserving text outside it. Use your own rules when the catalog
  owner's personal defaults do not apply.

## Maintain

Keep reusable instructions in `skills/`, source attribution in
[`catalog.yaml`](catalog.yaml), and regression cases and tests in `evals/`.
One-off research, audit reports, experiment output and PR progress belong in
working artifacts or the PR, not the installed catalog. Existing history is
available in Git.

Use the runtime versions declared in [`pyproject.toml`](pyproject.toml),
[the CI workflow](.github/workflows/ci.yml) and the locked dependencies:

```sh
uv sync --frozen
uv run --frozen python skills/verify-work/scripts/setup_portable_lint.py --runtime /path/to/skills-lint
export SKILLS_LINT_RUNTIME=/path/to/skills-lint
make verify
```

Use a fresh directory outside the checkout for the lint runtime. For structural
checks alone, run `./scripts/validate-skills.sh`.

For a skill change, follow [skill-creator](skills/skill-creator/SKILL.md).
Tests and successful installation do not by themselves demonstrate better
agent behavior.

### Autonomous evals

`evals/cases/<id>/` holds realistic tasks: a `case.yaml` brief, a fixture
project in `repo/`, hidden `checks/`, and a `reference.patch` that proves the
checks accept a valid fix. `evals/run.py` gives each brief to Claude Code or
Codex in a fresh Docker container. Hidden checks run after the agent stops.
`evals/grade.py` uses a separate judge to score each run from its trace, diff
and check results, compare two catalogs blind, and write `benchmark.json`.

A case may define scripted follow-ups in `turns`. An optional `owner` mapping
holds private `facts` (a list of strings), optional `approach` text, and
`needed` (a list of facts or paraphrases the agent must establish before
editing code). Use an empty `needed` list when the brief is sufficient.
After the scripted turns, a Codex owner answers or nudges the agent for up
to `max_replies` turns (default 3). This uses the dedicated Codex login even
for a Claude agent run. The runner records the owner decisions in
`timing.json`, and grading reports A4 and the missed intake count.

Create a long-lived token with `claude setup-token` and save it to a file
outside the checkout, then:

```sh
uv run --frozen python evals/run.py --token-file /path/to/token --out ~/evals/iter-1 \
  --arm none --arm current=main --samples 3 --jobs 2
uv run --frozen python evals/grade.py --token-file /path/to/token --out ~/evals/iter-1 \
  --compare none current
```

Use `run.py --agent codex` and/or `grade.py --judge codex` to use Codex. Both
flags default to `claude`. Use `--model` to override the selected provider's
default. Set up a dedicated file-backed Codex login once:

```sh
CODEX_HOME="$HOME/.local/share/skills-evals/codex-home" \
  codex -c 'cli_auth_credentials_store="file"' login
```

Use `--codex-home PATH` on either command to select a different dedicated
directory, and use that same path for the login command. Each invocation copies
the eval login into the container's tmpfs and saves refreshes atomically to the
eval directory. If Codex reports an authentication failure, the batch stops.
Repeat the login command before resuming. Use trusted cases and catalog refs.
Use a separate `--out` when changing the agent or its model.

Claude batches run one case at a time until a usage reading arrives. They stop
starting new runs when the highest observed utilization for either window reaches
`--max-five-hour` (default `0.6`) or `--max-seven-day` (default `0.8`).
Codex 0.167.1's exec JSONL reports token counts without window utilization or
dollar cost, so Codex runs stay serial and stop once the provider reports a usage limit.
Rerunning the same command resumes unfinished runs.

Add `--hooks` to install each arm's agent gates too, as on a real machine. Then
`python evals/runbook_use.py DIR` lists which runbook each run opened, whether it
was the one the case names, and whether it came before the first edit.

A case whose right answer changes nothing sets `read_only: true`. Its hidden
checks pass on the untouched project and fail on each planted defect.

Compare a candidate branch against `main` with `--arm base=main --arm candidate=BRANCH`.
`uv run --frozen python -m unittest discover -s evals/tests` runs the offline
suite, including the runner event parsers and every case's hidden checks.

Review rules live in [AGENTS.md](AGENTS.md); `CLAUDE.md` and `REVIEW.md` import
them for their respective review tools.

### Local agent tools

For T3 timing, run `python3 -I scripts/t3_latency.py` from the installed
`follow-instructions` skill. It reads the current thread in the local v2 database
and prints tool names and elapsed seconds. When the provider omits
`T3CODE_THREAD_ID`, use `--thread THREAD_ID`. Use `--help` for column order and
`--all` for a full history scan. Calls overlap and include waits.

The Lestatide sources in `scripts/lestatide/` and `global-instructions/lestatide.md`
are host-specific. Compare them with the installed commands in `~/.local/bin`
and the local instruction suffix before replacing anything. The launchers
assume Lestatide's paths, user systemd, cache, and X11 runtime. Catalog sync
leaves them alone.

The `scripts/agent-sessions` launcher uses the system or uv-managed Python 3.14
and the installed script in `~/.agents/skills`. Install it as
`~/.local/bin/agent-sessions` after checking both paths.

### Optional headed dialog evaluation

From a checkout with Playwright, Chrome, Firefox, WebKit and the laptop launcher,
run `agent-screen --web python evals/dialog.py chrome` and repeat with `firefox`
and `webkit`. Each run uses a new display. After loading a local fixture it
disconnects the browser context, checks keyboard and touch at two widths and
challenges focus, dismissal and overflow checks with planted defects.
This covers browser engines and simulated touch, not native mobile apps or Safari.

Run `python evals/delivery.py` for a six-output brief. Give only that output to
the model. Score answers with `python evals/delivery.py answer.json`. This tests
exact constraints on small artifacts. Pair it with real project and browser tests.

Repeated `agent-sessions --count` queries reuse a private, disposable
`~/.cache/agent-session-counts.json` file containing hashes and counts. A change
to session membership, file identity, size or change time invalidates the cache.
Listing session paths always reads the headers.

Build the Android WebView reference with `bash evals/android-dialog.sh` (SDK 36,
build tools 36.0.0). Use the printed directory's `shipping.apk` on a disposable
emulator. In T3 Device open `local.evidence.dialogtest`, edit City, close and
reopen. Check focus returns to Edit and the value survives. Remove the package
and printed directory. This checks WebView, not a native Safari or Chrome app.

### Apple checks

For a Linux UIKit compatibility smoke test run `bash evals/platform/isim.sh`
with [isim 0.36.0](https://github.com/kolabs-dev/isim/releases/tag/v0.36.0)
and clang/lld 21 or newer. This compiles Objective-C, dispatches a button
action and checks the text field. It uses disposable data and no Swift install.
For actual Apple runtimes use **Actions → Apple verification → Run workflow**
on the tested Skills revision. It checks AppKit, Safari and UIKit on an iOS
Simulator. Changes under `evals/platform` also trigger it on owner PRs.
These are infrastructure checks. Test the application's own source separately.

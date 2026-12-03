# Astatide Skills

Skills for agents that develop, review and maintain software. Start with
`follow-instructions` for substantial engineering work, or choose a skill below
for a specific task.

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
  --skill systematic-debugging --skill web-interface
```

The installer copies local files; it does not fetch sources or execute bundled
scripts. It includes required helpers and refuses incompatible existing ones
unless you select them for replacement too.

## Use

Give the agent the task and any restrictions:

```text
Fix the search filter and verify the regression. Keep this local.
Review this PR for correctness and security. Do not change the code.
Implement the approved plan, resolve review findings and finish CI.
```

`follow-instructions` selects the procedure and loads other skills as needed.
Clear local corrections use a short path. Ordinary plans stay in the task
record; a separate approval artifact is needed only when the user or project
requires one.

The [global instructions](global-instructions/AGENTS.md) include personal defaults
for PR delivery and environment access. Installing skills does not install those
instructions. Review them before choosing to use them. Under those defaults,
implementation includes a scoped PR unless restricted. Work originating under
the owner's `~/Desktop/OSS/` folder and all OpenShift-related work need approval
for each merge. Other work has standing merge approval after verification. The
[PR procedure](skills/pull-requests/SKILL.md#apply-merge-authority) describes
the evidence and host checks. Deployment requires separate explicit approval.

The [global delegation and review rules](global-instructions/AGENTS.md#delegation-and-review)
cover model selection, independent review and what the integrating agent owns.

## Workflow map

Open the matching playbook from [follow-instructions](skills/follow-instructions/SKILL.md).
The coordinator loads other skills for the decisions they own. The named skills
in the catalog remain available during the migration.

| Previous coordinator entry | Use now |
| --- | --- |
| `performance` | Optimize for measured improvement, Investigate for diagnosis. |
| `migrate-operate` | Implement and, for multi-phase work, Autonomous run. Use `production-safety` for operational changes. |
| `issues` | Implement for assigned issues, Investigate for read-only triage. Follow the requested issue drafting or publication boundary. |
| `document-teach` | Investigate for explanation or teaching, Author instructions for agent-facing instructions. |
| `parallel` and durable checkpoints | Autonomous run for continuation and the worker instructions for delegated units. |
| Approved plans | Design for planning. Use `agent-contracts` for a substantial spec. |
| Delivery through review | PR delivery with Review when the governing instructions require it. |

Repository utilities live outside the installed coordinator. See the guides for
[delivery history](scripts/delivery-history.md), [codebase knowledge](scripts/codebase-knowledge.md),
[workspace lifecycle](scripts/workspace-lifecycle.md), and [NVIDIA model inventory](scripts/nim-models.md).
The checkpoint and workspace audit CLIs are available at
`python3 scripts/checkpoint.py --help` and `python3 scripts/workspace_audit.py --help`.

## Skills

| Skill | Use it to |
| --- | --- |
| [follow-instructions](skills/follow-instructions/SKILL.md) | Select a workflow and carry the task through completion. |
| [product](skills/product/SKILL.md) | Define the user problem, smallest useful scope and acceptance. |
| [architect](skills/architect/SKILL.md) | Design interfaces, ownership and state from real callers. |
| [systematic-debugging](skills/systematic-debugging/SKILL.md) | Reproduce a failure, find its cause and verify the fix. |
| [code-review-and-quality](skills/code-review-and-quality/SKILL.md) | Review code, run independent rounds and remove unnecessary code. |
| [pull-requests](skills/pull-requests/SKILL.md) | Draft, open, review or monitor PRs and MRs. |
| [verify-work](skills/verify-work/SKILL.md) | Verify claims and build project-specific checkers. |
| [security-and-hardening](skills/security-and-hardening/SKILL.md) | Find and repair reachable security failures. |
| [production-safety](skills/production-safety/SKILL.md) | Check targets, permissions and recovery before operational changes. |
| [web-interface](skills/web-interface/SKILL.md) | Build and review usable, accessible web interfaces. |
| [html-artifacts](skills/html-artifacts/SKILL.md) | Create a standalone HTML report, diagram or interactive explanation. |
| [hillclimb](skills/hillclimb/SKILL.md) | Improve a measured result through controlled experiments. |
| [how](skills/how/SKILL.md) | Trace how code works. |
| [why](skills/why/SKILL.md) | Find why a design or implementation was chosen. |
| [teach](skills/teach/SKILL.md) | Explain code so the reader can maintain it. |
| [unslop](skills/unslop/SKILL.md) | Write or revise clear prose without changing its meaning. |
| [agent-contracts](skills/agent-contracts/SKILL.md) | Full implementation specs, R/A IDs and readiness confidence; compact-task exemptions. |
| [writing-for-agents](skills/writing-for-agents/SKILL.md) | Write actionable agent instructions and runbooks. |
| [skill-creator](skills/skill-creator/SKILL.md) | Create, revise and evaluate skills. |
| [create-workflow](skills/create-workflow/SKILL.md) | Automate a recurring procedure. |
| [self-reflect](skills/self-reflect/SKILL.md) | Recover from repeated failure and propose reusable fixes. |
| [wizard](skills/wizard/SKILL.md) | Build an interactive setup script. |

The principles below are optional, named reads for a specific decision.
Their metadata disables automatic invocation.

| Skill | Use it to |
| --- | --- |
| [principle-hold-scope](skills/principle-hold-scope/SKILL.md) | Keep a finding or handoff from displacing the original goal. |
| [principle-prove-behavior](skills/principle-prove-behavior/SKILL.md) | Exercise the requested behavior when a proxy could pass. |
| [principle-test-the-premise](skills/principle-test-the-premise/SKILL.md) | Test the assumption shared by repeated failed attempts. |
| [principle-own-the-invariant](skills/principle-own-the-invariant/SKILL.md) | Enforce shared behavior at the boundary that owns it. |
| [principle-sequence-verified-units](skills/principle-sequence-verified-units/SKILL.md) | Order long work into units with independent checks. |
| [principle-preserve-meaning](skills/principle-preserve-meaning/SKILL.md) | Keep facts, commitments and uncertainty intact during a rewrite. |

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

To add the six new principles during an upgrade, select them explicitly. A
coordinator-only installation can continue with the playbook steps.

```sh
./scripts/install.sh --target ~/.agents/skills \
  --skill principle-hold-scope --skill principle-prove-behavior \
  --skill principle-test-the-premise --skill principle-own-the-invariant \
  --skill principle-sequence-verified-units --skill principle-preserve-meaning
```

To verify a full installation, run `python3 scripts/sync.py --check-all --ref
<commit> --target ~/.agents/skills`. Repeat `--target` to check several
roots. The command compares every package in the selected revision, reports
missing or differing paths, and exits nonzero on a mismatch. It leaves the
installed files in place. Use the ordinary preview for a partial installation.

When upgrading from a catalog with `grilling`, `deslop` or `better-call-sol`,
install the replacement owners first, then retire the old packages:

```sh
./scripts/install.sh --skill product --skill code-review-and-quality --target ~/.agents/skills
./scripts/install.sh --retire grilling --target ~/.agents/skills
./scripts/install.sh --retire deslop --target ~/.agents/skills
./scripts/install.sh --retire better-call-sol --target ~/.agents/skills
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
uv run --frozen python skills/code-review-and-quality/scripts/setup_portable_lint.py --runtime /path/to/skills-lint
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

Compare a candidate branch against `main` with `--arm base=main --arm candidate=BRANCH`.
`uv run --frozen python -m unittest discover -s evals/tests` runs the offline
suite, including the runner event parsers and every case's hidden checks.

Review rules live in [AGENTS.md](AGENTS.md); `CLAUDE.md` and `REVIEW.md` import
them for their respective review tools.

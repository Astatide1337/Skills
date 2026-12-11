# Session: {title}

File: ~/.local/state/agent-sessions/{repo}-{issue or slug}.md

Status: {in progress | blocked on X | pending X | done} · Phase: {1-8} · Next: {next action}

## 1. Brief

- Goal: {the outcome the owner wants, in one sentence}
- Sources: {request, issue URL and comments, owner notes, linked docs}
- Requirements:
  - R1: {one checkable ask}
  - R2: {…}
- Approach notes: {the owner's stated approach and preferences, or "none given"}
- Constraints: {project rules, compatibility, what must not change}
- Boundary: {local only | PR | merge and deploy | Rutgers OSS merge or deploy needs approval}
- Asked the owner: {the one intake question and its answer, or "nothing"}

## 2. Workspace

- Path and branch: {worktree path} on {type/issue-slug}
- Base: {default branch} @ {sha}
- Test, lint, build: {commands}
- CI and merge rules: {workflows, required checks, who merges}

- Resources: {each container, compose stack, image, volume, network, kind cluster, VM, background process, scratch path and worktree this session created, with its exact ID and `agent.task=<slug>` label, marked disposable, persistent or shared when created; at Deliver mark each disposable one removed, or kept and why}

## 3. Context

- {file:line: what it does and why it matters}
- Reproduction: {command and saved output, or why it is unavailable}

## 4. Plan

- [ ] U1 (R1): {change} -> check: {command or flow}
- [ ] U2 (R2): {…}

## 5. Build log

| Time | Decision or reflection | Reason and evidence |
|---|---|---|

## 6. Verify

| Req | Evidence (command or flow, revision) | Result |
|---|---|---|
| R1 | | |
| R2 | | |

- Original case through the real path: {command and result}
- Full test suite: {command and result}
- Diff audit: every hunk serves a requirement; why-comments only; docs the change affects updated, no new docs; no speculative abstraction
- Could still fail: {the failure these checks cannot rule out}

## 7. Deliver

- Commit and push: {branch @ sha}
- PR: {URL}, CI: {result on head}, review: {reviewer and verdict}
- Merge: {revision on target, or the pending gate}

## 8. Report

{status line, requirement trace, delivery state, decisions, unverified}

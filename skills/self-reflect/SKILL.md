---
name: self-reflect
description: "Use when an approach repeatedly fails, progress stalls or the user identifies a repeated mistake. Not a routine completion step."
---

# Self-reflect

Use this skill to choose the next action when work stalls or evidence conflicts.
Start without another user request when one of these triggers occurs:

- **Close:** before finishing, evidence still conflicts, a required check is
  unresolved, or a proposed rule needs a decision.
- **Recover:** the same approach has failed twice, a correction conflicts with
  the current plan, evidence is contradictory, or progress has stopped.
- **Checkpoint:** a declared work unit, iteration, or available runtime/budget
  threshold has been reached during a long run.

An explicit user request to reflect is also a trigger; choose the mode from the
current task state rather than asking the user to classify it first. So is a
user correction of a mistake that has happened before: use `Close` and
[learn from repeats](references/learn-from-repeats.md).

Do not add a reflection ritual to a clear one-step request. This skill does not
schedule itself: if runtime telemetry cannot expose elapsed time, iterations,
or budget, use the existing task record and observed work instead of inventing
a clock signal.

## Reconstruct the state

Read the existing task record, current source/diff, relevant command and tool
results, and the last handoff. Reconstruct only what matters:

1. the requested outcome and how to verify it;
2. constraints, authority, target revision, and finite budget;
3. actual progress since the last checkpoint;
4. unresolved assumptions, failures, corrections, and missing inputs.
For approved delivery, retain the
approved plan version and
confirmation, changes since the previous checkpoint (including uncommitted
work), failed approaches and unfinished checks. Use Autonomous run in
`skill:follow-instructions` when an interruption or stall needs a durable handoff.
Keep the active user objective and unfinished verification gates even when a
tool, branch, or context window changes. An empty task summary is not evidence
that the objective ended.

Check files, test output, tool results and remote state. Do not accept a prior
agent's claim of completion or self-assessment as proof. Do not reread an entire
transcript when the task record and artifacts answer the question; inspect the
relevant history when a decision depends on it.

Read-only authority forbids mutation, publication, and other named effects; it
does not by itself forbid inspecting files or running a local read-only check.
Honor an explicit command prohibition, but do not invent one from `do not edit`.

Before selecting the next action after a correction, failure or resume, compare
it with the original outcome. Correct obsolete assumptions and any worker briefs
that rely on them; drop optional work that no longer serves the request. Repair
necessary setup when the outcome still depends on it. Historical project
examples remain evidence unless the user requests changes to those projects.
After a correction, take the next useful action; an apology does not resolve the
problem. Keep this check internal unless communicating the changed decision
helps the user.

## Classify before acting

Choose one state from the evidence:

| State | Signal | Next move |
| --- | --- | --- |
| `complete` | Acceptance is met at the required layer and no material unknown changes the claim. | Verify the final artifact and hand off; stop polishing. |
| `progressing` | The artifact or evidence has changed meaningfully and the next action is clear and authorized. | Continue one bounded action, then reassess at the next natural checkpoint. |
| `stalled` | Repeated work changes neither the result nor the evidence, repeats a rejected premise, or exposes conflicting evidence. | Name the premise. Run the cheapest check that distinguishes the plausible causes, or replan. Do not repeat the same move. |
| `blocked` | A proven limit: the attempt, at least two other routes and the fact that rules out the rest are on record, or the user's instructions reserve the next action. | Finish everything else, then report the limit with its proof, or ask one focused question for a reserved decision. Never fill the gap with a guess. |

Treat every obstacle as solvable until you prove otherwise. A missing tool,
failed command, permission error, unreachable host or expired login is the next
task: install, configure, sign in, repair or route around it. Before choosing
blocked, try the direct fix and at least two other routes (another tool,
credential, host or approach), and record each attempt's output and what it
rules out. Continue independent work meanwhile. Never weaken a check or forge a
result to remove an obstacle. Choose blocked only when the recorded attempts
and a stated fact rule out every remaining route.

If the state is unclear, say what observation would distinguish `progressing`
from `stalled` or `blocked` and obtain that observation before changing course.
If a necessary effect is outside current authority and observation cannot
resolve that, state the exact gate. Distinguish any proposed repair from work
that is authorized to execute.

## Make the mode-specific decision

**Close.** Compare the requested result with the actual artifact and checks.
State the narrowest supported outcome and one lesson only if it changes a
future decision. When a mistake class has two real occurrences, propose a fix
with [learn from repeats](references/learn-from-repeats.md): the strongest
enforcement that works, in the right repository, proven against the past
mistake. Defer an uncertain lesson or discard one contradicted by evidence.
Reuse explicit authorization for the affected workflow; ask only for new scope
or authority. Reflection alone does not authorize a repository, skill, global
instruction or workflow edit.

**Recover.** State the current hypothesis or failed premise, the evidence that
changed its status, and one next check or replan. Continue when that move is
within authority and the acceptance target remains clear. Ask one focused
question only when a product choice or an action the user's instructions
reserve is the blocker. Do not
silently widen scope or turn a recovery reflection into unrelated cleanup.
For an approved bug fix, inspect the available check's coverage and run the
original or safe equivalent check on the unchanged current owner before editing.
A previous worker's missing-runner report or reading the check is not a current
reproduction. Reuse an earlier run only while its source, check and environment
identity remain valid. Record the command and observed failure; if no equivalent
can run, state that the original failure could not be reproduced and identify the
checks you used instead.
Keep the original acceptance unchanged and run it again on the final bytes.
When the same approach fails twice or work produces no new evidence, capture
the approved plan, failures, changes and checks, then request one fresh
debugging/review agent when tools and authority permit. Give it the actual
artifacts and raw evidence before the author's theory; seek one discriminating
next action. If independent help is unavailable, record that gate and choose a
bounded safe observation instead of looping or inventing a review. Material
discoveries follow the approved-plan revision rule before dependent work resumes.

Read-only work can recommend repair steps; it does not authorize executing
them. Keep recommendations distinct from observed results and permitted actions.

**Checkpoint.** Report progress since the last checkpoint, remaining budget or
telemetry when available, and whether to continue, replan, or stop. A
checkpoint is not an automatic stop: continue when progress is real and the
next action is bounded; stop or replan when the run is looping, consuming a
finite budget without evidence, or approaching an authority boundary.

## Return a useful handoff

Explain what changed the assessment and the useful next move or exact blocker.
Match the requested format and depth. Keep state classifications and working
notes internal unless they help the user understand the result. Include a
lesson only when it changes a future decision; a separate reflection report is
not required.

## Boundaries

- Use reflection to choose the next useful move, then continue authorized work.
  Do not loop on reflection or create a second coordinator.
- Reuse the existing task record and applicable playbook. Do not create a
  transcript database, scheduler, mandatory subagent fan-out, or model ensemble.
- Keep fixing, publishing, merging, deploying, and editing catalog rules
  separate. This skill can identify a needed decision; it does not authorize those actions.
- Preserve authority and evidence gates from `follow-instructions`. Self-review
  cannot prove runtime behavior, source comprehension, or a successful external
  write without the corresponding observation.

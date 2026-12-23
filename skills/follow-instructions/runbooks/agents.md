# Agents

**Use when** the owner wants agents to behave differently: skills, runbooks, global instructions, prompts, hooks, bots or agent tools.
**Not when** an agent only needs to finish its current task better. Correct it there.
**The owner gets** one targeted change and evidence that behavior improved.

## Read first
- The sessions where the behavior went wrong. Read what the agent did, not only what it said.
- The runbook it was using. Decide whether it was missing, ignored or wrong.

## Steps
1. Write the failure in one sentence with its session: "said done without opening the page".
2. Choose the lowest place that prevents it: a test, lint, hook or default first; then one line in one runbook; then the shared rules; a new skill last.
3. Reproduce it with a small eval case that fails today.
4. Make one change. Sharpen or replace an existing line before you add one. When you add a line, look for one to remove.
5. Run the case at least three times with and without the change, on the models the owner uses. Run the runbook's other cases too.
6. Keep the change only if the failure rate drops and nothing else gets worse.
7. When copying someone else's idea, name the failure of ours it fixes. If there is none, leave it out.
8. Follow `../shared/deliver.md`, install the merged version on every machine that uses it, and see it work in a fresh session of the app the owner uses.

## Check
Before and after results from the same cases. The installed copy on each machine matches the merged one.

## Ask first
Before widening what agents may do without approval.

## Reply
The failure, the changed line, the before and after numbers, and where it is installed.

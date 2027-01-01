---
name: follow-instructions
description: "Picks the runbook for a request. Use at the start of every task: code, reviews, servers, computers and phones, questions, plans, audits, visuals, errands and agent changes."
---

# Follow instructions

Pick one runbook and follow it in order. Open it unless the unchanged file is already loaded this turn. Name it in the first line of your first message, like "Runbook: build", so the owner can correct the choice.

| What the owner wants in the end | Runbook |
|---|---|
| Agents that work or behave better, also in one repository: skills, runbooks, `AGENTS.md`, prompts, hooks, bots, agent tools. Includes research, audits and reviews about agents | [agents](runbooks/agents.md) |
| Something done in a website or account: job applications, resume, email, forms, courses, bookings, rewards | [errand](runbooks/errand.md) |
| Their own laptop, desktop app, phone, TV or home network working the way they want. Includes "what is using my disk?" | [my-machine](runbooks/my-machine.md) |
| A site, login, deploy, alert, cluster, bot host or VM that works, moves or is set up | [live-service](runbooks/live-service.md) |
| Something judged by eye or ear: page design, video, GIF, sound, image, icon, 3D model. Also when the file belongs in a repository | [visual](runbooks/visual.md) |
| A verdict on one change, document or app that already exists | [review](runbooks/review.md) |
| A list of what is wrong across a whole repository or product, or a cleanup of it | [audit](runbooks/audit.md) |
| Changed code or text in a repository: feature, bug fix, issue, refactor, new project. Includes "plan it and build it" | [build](runbooks/build.md) |
| Only a plan or a decision, for something that is not to be built yet | [plan](runbooks/plan.md) |
| Only an answer, with nothing to fix or change: "is issue 12 really fixed?", "how does this work?" | [understand](runbooks/understand.md) |

Choose by the result, not by the first verb. "Look into why login fails" ends in a working login, so it is live-service. But a question that ends in a decision or a message to someone is understand, whatever system it is about. When two rows fit, take the higher one. When the request moves on to a different result, open that runbook and name it.

## Rules in every runbook

For self-contained answers with all facts supplied, check each output directly. Skip redundant lookups. Keep required runbook and implementation checks.

1. **List what was asked.** Write the goal in one sentence and number each thing asked for, including asides. Later messages add to the list. It is the whole job: do all of it and nothing beside it.
2. **Decide instead of asking.** Look it up, or take the option that is easiest to undo and say so in the reply. Ask only for the items under the runbook's "Ask first", all in one message, and keep working on the rest.
3. **Try the risky part first.** Before a long build, download or batch, prove on one small real piece that the approach works.
4. **Keep going.** A failing command, a missing tool or an expired login is the next step. After two failures of the same approach, test the assumption behind it before a third try.
5. **Check the real thing before you say it works.** Run, open, click or call it the way the owner will, after the last change. Tests, a 200 response and reading code are supporting evidence. Say "running", "sent" or "fixed" only about something you looked at just now, and call a cause a guess until a check has shown it. Measure against the number the owner gave, if they gave one.
6. **Do the smallest thing that fully works.** No extra files, options, layers, documents or review rounds.

## Reply

Start with the result in one plain sentence. Then how you checked it, what is still open, and choices you made for the owner. Under 200 words unless the runbook says otherwise. Explain any term the owner has not used.

## Shared steps

- [Pick up](shared/pickup.md): when continuing earlier work. For local Codex counts, run `agent-sessions --count DIR ...` once with all roots. Check row order and 0 ≤ compressed ≤ total. If missing, try `~/.local/bin/agent-sessions`. No home search or per-root recount.
- [Deliver](shared/deliver.md): when code or configuration ships through a PR or MR.
- [Tests](shared/tests.md): when you add, change or delete tests.
- [Break rules](scripts/break_rules.py): lists the mistakes in Python code that no test would notice. The tests page says how to run it.
- [Look](scripts/look.py): `python <this path> <URL, HTML file or video>` takes pictures at phone and desktop width and lists what is broken, covered or cut off. Use it before you call any page or video done.
- [Long run](shared/long-run.md): when the work lasts over 30 minutes, runs unattended or uses workers.
- [Worker](shared/worker.md): when another agent gave you this task. Follow it instead of a runbook.

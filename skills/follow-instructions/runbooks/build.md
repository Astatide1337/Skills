# Build

**Use when** code in a repository should change: a feature, a bug fix, a refactor, an assigned issue or a new project.
**Not when** a running service is failing for an unknown reason. Start with live-service.
**The owner gets** a change that works when they try it, in a PR.

## Read first
- The issue with its comments, and the repository's `AGENTS.md`.
- The code that already does something similar, and who calls the code you will change.
- Open branches and PRs for the same work.

## Steps
1. Use project code, tests and a primary reference to choose a measurable quality bar. Write each acceptance check as something a person does and sees: "remove the third link and its field clears".
2. For a bug, make it happen and save the output. For a feature, run the current flow once. For a refactor, record what must stay the same.
3. Find the place that owns the behavior. For a bug, say why it happens, and look for the same mistake in the neighboring code.
4. Choose the smallest change that passes the acceptance check. Use what the repository and its libraries already offer. Keep existing dependencies and features unless the request says to remove them.
5. Build one complete path through real code first, then the rest. Add a test that fails without the change, and follow `../shared/tests.md` to show it is useful.
6. Start the app and do the acceptance check yourself. Use the path the owner uses: their screen size, their device, a real conversation or file. For UI, run `look.py` on the page, open its pictures, and use the changed controls in a browser. Try one bad input and the closest neighboring feature. Say which parts used test data or could not be tried.
7. Run the repository's own tests, lint and type checks.
8. Read your diff and remove what no request item needs. Then follow `../shared/deliver.md`.

## Check
The acceptance check passes in the running app on the final commit, and the repository's tests pass.

## Ask first
Nothing. Settle product choices from the issue, code and history, take the option that is easy to undo, and report it.

## Reply
What works now, how you tried it, the PR link, and anything you left out.

# Review

**Use when** the owner wants a branch, MR, design document or finished app checked, whoever made it.
**Not when** they want problems found across a whole repository. Use audit.
**The owner gets** a merge verdict they can defend, with findings a coworker can act on.

## Read first
- The issue, the MR description and every existing comment.
- The full diff against its real target branch, freshly fetched.
- The code around the diff, enough to know who calls it.

## Steps
1. List what the change is supposed to do. Check each claim in the description against the code.
2. Check out the branch in its own worktree and start the app on a free port with local test data.
3. Use every changed feature, with `look.py` on changed pages: the normal path, one bad input, and one user without permission where access matters. Then use the features next to it.
4. Read the diff for wrong results, lost data, missing permission checks, races, and callers that break.
5. Make each suspected bug happen. If you cannot, drop it or label it unconfirmed.
6. Look for work the issue asked for that is missing, for tests that could not fail, and for code more complex than the problem.
7. Report every finding in one pass, each tied to a line: what breaks, how to see it, and a small fix.
8. On a second look, start with the earlier findings, then only what changed since. Keep the owner's stated criteria from the first round.
9. Stop the app and remove the worktree, containers and test data you created.

## Check
Every bug has steps that reproduce it. Every feature in the description was tried or is listed as not tried.

## Ask first
Before changing or pushing to a coworker's branch. Post comments only when the request asks for that. Start each with `> <model>, responding on behalf of Soham.`, then look at how it appears on the page.

## Reply
Merge, merge after fixes, or do not merge. Then the findings that must be fixed, then what you tried. Leave out style points and anything CI already covers.

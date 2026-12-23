# Audit

**Use when** the owner wants problems found across a whole repository, product or setup, or wants it cleaned up.
**Not when** the target is one change. Use review.
**The owner gets** a short ranked list of real problems, then the cleanup they asked for.

## Read first
- What the thing is for and who uses it, so you can tell a problem from a preference.
- Earlier audits, open issues and decisions, so you do not report settled things.

## Steps
1. Write down what counts as a problem here: broken behavior, wasted money or time, risk, or clutter. Fix the list of areas and do not widen it later.
2. Use the product as a user before reading its code.
3. Work through every area to the end, and say which you skipped. Before a check that runs over many items, try it on three.
4. Prove each problem: reproduce it, measure it, or show that nothing uses it. Search other repositories, scheduled jobs and running systems before calling something unused.
5. Drop findings that do not matter for the way this system is actually used.
6. Rank by effect on the owner or their users. Merge findings with the same cause.
7. If they asked for cleanup, delete before you rewrite. Remove one kind of thing per commit and run the checks after each. A test that covers only deleted code goes with it; name it in the reply. Follow `../shared/deliver.md`.

## Check
Each finding has evidence. After a cleanup, the main user flows still work and the total size went down.

## Ask first
Before deleting anything that git or a backup cannot restore.

## Reply
The top five at most, worst first, each with its effect and the fix. Say how many more there are. After a cleanup, give before and after numbers.

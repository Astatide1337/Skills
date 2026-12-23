# Live service

**Use when** something on a server or cluster is broken, alerting, or needs to be deployed, moved, configured or set up.
**Not when** the problem is on the owner's own computer or home network. Use my-machine.
**The owner gets** a healthy service, confirmed from the outside.

## Read first
- The brain's `fleet/` page for the service: where it runs, how to reach it, how it was fixed before.
- The repository that configures it. Rutgers and personal systems are separate, so confirm the context and namespace before any command.
- What changed recently: merges, deploys, image updates, certificates.

## Steps
1. See the failure from where a user would: open the page (`look.py` also lists failed requests and script errors), log in, call the endpoint. Save the exact error and time.
2. If people are affected, restore service with the smallest step you can undo, such as a rollback. Then find the cause.
3. Follow the request inward one hop at a time: DNS, certificate, route, login, pod, app, database. Stop at the first hop that is wrong.
4. Prove the cause by predicting something you have not looked at yet, then looking.
5. Before you stop, move or reconfigure something, list what else uses it. Issue a certificate before you switch DNS. Keep a new page or service private unless the request says public. Before you change stored data, credentials or a database, use `skill:production-safety` and confirm a backup you can restore.
6. Fix it in the configuration repository so the next sync keeps it. Match how the neighboring service is set up.
7. Follow `../shared/deliver.md` and watch the rollout finish.
8. Repeat step 1 as a user. For login problems, complete a real login.
9. If an alert should have caught this, or fired for nothing, fix the alert. Update the brain page if a recorded fact changed.

## Check
The failure no longer happens from outside, the running revision is yours, and it is still healthy ten minutes later.

## Ask first
Rutgers OSS production deploys and merges, and any step that destroys data without a tested backup.

## Reply
Whether it works now, what was wrong, what you changed, and what stops it happening again. If it still fails, say that first.

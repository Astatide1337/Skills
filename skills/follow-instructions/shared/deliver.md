# Deliver

1. Work on a branch in its own worktree from the freshly fetched default branch. With no remote, leave a local commit where the owner looks.
2. Where `verified-push` is installed, its successful run counts as the matching regression check for that exact revision. Reuse it while inputs stay unchanged. Before each push, read the whole diff and the workflows the push will start. If one deploys or changes something live, treat the push as that action. Remove what no request item needs, and check for secrets and AI co-author trailers.
3. Open one PR to the branch this repository merges into, assign it to Soham and link the issue. Check first that one does not exist.
4. Write the description for a reviewer: the problem, what changed, how you saw it work. No file-by-file list. Add before and after images for UI.
5. If the governing instructions require independent review, start a different model in a fresh context with the request, the exact revision and the raw check output. Fix what a user would hit. One round, plus one for a non-trivial repair.
6. Wait for CI on the current head with the host's wait tool. Fix failures at their cause. Never loosen, skip or delete a check to pass it.
7. A completed stop or integrity check alone proves no behavior. Require the final revision’s passing checks and an observed result for each request. If no trusted runner exists, mark it unverified and do not merge. Merge and deploy when the owner's rules allow it, only on the head you checked, never with auto-merge. Rutgers OSS work (`~/Desktop/OSS` and all OpenShift) waits for the owner's approval.
8. Check the merged or deployed result itself. Then remove what you created, by exact name: containers, worktrees, processes, test data.

Start each comment you post on a PR or MR with `> <model>, responding on behalf of Soham.`

# Long run

1. Write one file, `~/.local/state/agent-sessions/<repo>-<slug>.md`: a status line, the numbered requests, decisions with reasons, evidence for each request, and everything you created with its exact name.
2. Write the finish line as something you can check, and a time limit for each part. Keep them. If a part passes its limit, say what is blocking it and change the approach.
3. Order the work so each unit ends in a check. Prove the riskiest unit first.
4. Give a worker one unit: the goal, the exact files or revision, what it may change, and the check that proves it. Tell it to follow `shared/worker.md`. Read its result and rerun its check yourself before you accept it.
5. Run jobs that take minutes in the background with the host's wait tool, and do other units meanwhile. Limit how many run at once so the machine keeps working.
6. Before you report that something is running, look at the process and its latest output.
7. After an interruption or a context summary, reread the file and the owner's latest messages, then continue at the next unfinished unit.
8. Finish when every request has evidence, or when a limit is proven: the attempt and its output, two other routes tried, and the fact that rules out the rest.

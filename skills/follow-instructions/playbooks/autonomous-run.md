# Autonomous run

**You own the exit predicate and the next action while it remains unmet.**

1. State a checkable predicate before iterating. Record the goal, authority, constraints, current artifact, predicate, and next action in the existing task record. Keep one decision log there or in a private file outside the checkout. Use one append-only row per material decision or iteration with time, decision, reason, evidence pointer, and predicate state. Keep a one-line status above it: done, in progress, next, blocked.
2. Split the work into units that each end in a check, and work every unit of a backlog, not only the first. Give independent units that touch different files to parallel workers in separate worktrees with the coordinator's worker instructions when the host supports it, then verify and integrate each. Otherwise pick the smallest unit that can advance the predicate. Verify it before the next unit. Keep verified advances. Revert failed experiments you own. When two attempts share a failing premise, test it directly with `skill:principle-test-the-premise`. A plateau calls for a different probe or approach.
3. When progress depends on an event, use the attached host's wait or watch. Record the trigger and the next action. A note alone schedules nothing. Follow host handback and cancellation rules. On pickup or after compaction, reread the goal, decisions and predicate and verify current state before acting.
4. Resolve in-scope setbacks without a new prompt. Never end on a question or offer while an authorized unit remains. Follow the coordinator's authority boundary and do independent work while a gate is pending. **Exit:** evidence satisfies the original predicate at the current artifact. Never relax it to call the run done. If no authorized next action can advance it, report the exact unresolved predicate and blocker.

**Reply:** Goal and predicate, verified result, material pivots with log link, and any unresolved gate.

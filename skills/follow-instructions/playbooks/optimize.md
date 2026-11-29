# Optimize

**You own a measured improvement that preserves the required behavior.**

1. State the target, representative workload, ruler, noise and non-regression gates. Measure the unchanged baseline. Freeze the ruler and gates and reserve untouched confirmation cases. Use `skill:verify-work` if the instrument itself is in scope.
2. Change one meaningful variable per attempt and replay the same measurement. Record the hypothesis, result, gate status and decision in the long-run log. Keep candidates only when improvement exceeds noise and gates pass. Pivot when a premise fails.
3. Run the retained candidate on the untouched cases once. If it fails, keep the last independently validated state and use fresh untouched cases for any authorized continuation. Keep instrument repairs separate from candidate gains.
4. **Exit:** the target is measured at the selected revision with all required gates green, or the explicitly agreed experiment budget ends with the best verified outcome and target status recorded.

**Reply:** Goal, baseline and final measurement with workload, gates, and the target's observed status.

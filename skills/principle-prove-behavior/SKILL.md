---
name: principle-prove-behavior
description: Checks requested behavior when a proxy or self-report could hide failure.
disable-model-invocation: true
---

# Prove behavior

Name the observable result and the entry point the user actually uses. Exercise that path on the exact candidate and inspect the raw result. For a fix, keep the original failing case and a valid control that still succeeds. If the check itself is in scope, verify it accepts a valid alternative and rejects the targeted defect. Describe any gap between what ran and what the task requires.

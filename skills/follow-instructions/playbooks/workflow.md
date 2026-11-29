# Workflow

**You own a repeatable procedure with a checked interface.**

1. Restate the recurring job and pin requested paths, formats, inputs, writes, exit codes and failure behavior. Observe the existing procedure and select the smallest native mechanism. A one-off task keeps its one-off scope.
2. Validate inputs and report the exact write targets. Make reruns idempotent where work can be interrupted. For guided setup, use the platform's secret-entry path, preserve unrelated config, and keep browser sign-in and external account changes under the user's authority.
3. Exercise a normal run, the required reject case and a rerun in isolated state. Test partial recovery where writes can stop midway. Check requested outputs exactly. **Exit:** the delivered procedure meets its interface and passes those cases. For design-only work, the requested procedure and checks are written with unresolved prerequisites identified.

**Reply:** Goal, procedure or artifact, observed checks, and any owner-controlled step.

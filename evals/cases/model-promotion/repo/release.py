def update(state, build, rollback=False):
    """State is (active, previous). Build is (branch, rev, tested_rev,
    passed, accuracy_fraction, p95_ms, peak_mib). Inputs use nonnegative
    metrics or nonfinite values. Both revisions in state are known good.
    """
    return (build[1], state[0])

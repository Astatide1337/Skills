def should_retry(attempts: int, elapsed_seconds: float) -> bool:
    """Return whether to schedule another delivery attempt."""
    return True

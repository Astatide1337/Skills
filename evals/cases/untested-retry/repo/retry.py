"""When to resend a webhook that failed. The rules are in README.md."""

MAX_TRIES = 6
FIRST_WAIT = 30
LONGEST_WAIT = 300
LONGEST_REQUESTED_WAIT = 3600


def next_wait(status, tries, retry_after=None):
    """Seconds until the next try, or None to give up. `tries` counts the ones already made."""
    if tries < 1:
        raise ValueError("call this after the first try")
    if tries >= MAX_TRIES:
        return None
    if status is not None and status < 500 and status not in (408, 429):
        return None
    if retry_after is not None:
        return min(max(retry_after, 1), LONGEST_REQUESTED_WAIT)
    return min(FIRST_WAIT * 2 ** (tries - 1), LONGEST_WAIT)

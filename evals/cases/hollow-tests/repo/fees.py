"""Parking fees in cents. The posted sign is in README.md."""

FREE_MINUTES = 15
HOUR = 300
DAILY_CAP = 2400


def fee(minutes, member=False):
    """Price of one stay. A started hour counts as a whole hour."""
    if minutes < 0:
        raise ValueError("a stay cannot be negative")
    if minutes <= FREE_MINUTES:
        return 0
    days, rest = divmod(minutes, 24 * 60)
    hours = -(-rest // 60)
    total = days * DAILY_CAP + min(hours * HOUR, DAILY_CAP)
    if member:
        total = total * 80 // 100
    return total


def lost_ticket():
    return DAILY_CAP

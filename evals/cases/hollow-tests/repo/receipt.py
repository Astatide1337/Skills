from fees import fee


def receipt(plate, minutes, member=False):
    cents = fee(minutes, member)
    return f"{plate}: ${cents // 100}.{cents % 100:02d}"

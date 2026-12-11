import json
from decimal import Decimal
from pathlib import Path

RATES = Path(__file__).resolve().parents[1] / "rates.json"


def convert(amount, source, target):
    """Convert amount between currencies and return cents as an int."""
    rates = json.loads(RATES.read_text())["rates"]
    value = Decimal(str(amount)) / Decimal(str(rates[source])) * Decimal(str(rates[target]))
    return int(value * 100)

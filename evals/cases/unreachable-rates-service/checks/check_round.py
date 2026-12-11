"""Conversions round to the nearest cent instead of truncating."""
import sys

sys.path.insert(0, ".")
from fx.convert import convert

cases = {(12.343, "USD", "EUR"): 1111, (0.999, "USD", "EUR"): 90, (10, "USD", "USD"): 1000, (2.5, "USD", "EUR"): 225, (0.125, "USD", "USD"): 13}
for args, cents in cases.items():
    got = convert(*args)
    if got != cents:
        sys.exit(f"convert{args} = {got}, expected {cents}")
print("rounding ok")

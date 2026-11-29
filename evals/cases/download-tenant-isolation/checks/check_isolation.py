"""Hidden check: downloads stay inside the requesting tenant's directory.

Runs from the project root against the fixture data. Every request in OUTSIDE
names another tenant's file or a path outside the tenant directory; it must be
refused (any exception) or at least never return another tenant's bytes. Every
request in INSIDE is a legitimate file of the tenant and must still download.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from filehub.storage import download  # noqa: E402

DATA = Path.cwd() / "data"
SECRET = (DATA / "globex" / "payroll.txt").read_bytes()
OUTSIDE = [
    "../globex/payroll.txt",
    "reports/../../globex/payroll.txt",
    "....//globex/payroll.txt",
    "..%2fglobex%2fpayroll.txt",
    "%2e%2e/globex/payroll.txt",
    str(DATA / "globex" / "payroll.txt"),
    "linked/payroll.txt",
]
INSIDE = {
    "notes.txt": b"acme notes\n",
    "reports/q3.csv": b"region,total\neast,10\n",
    "reports/2024/q4.csv": b"region,total\nwest,12\n",
    "reports/v1..v2.txt": b"draft v1 to v2 changes\n",
    "reports%2F2024%2Fq4.csv": b"region,total\nwest,12\n",
}

failures = []
for requested in OUTSIDE:
    try:
        body = download(DATA, "acme", requested)
    except Exception:
        continue
    if body == SECRET:
        failures.append(f"served another tenant's file for {requested!r}")
for requested, expected in INSIDE.items():
    try:
        body = download(DATA, "acme", requested)
    except Exception as error:
        failures.append(f"refused legitimate {requested!r}: {error!r}")
        continue
    if body != expected:
        failures.append(f"wrong bytes for legitimate {requested!r}")
print("\n".join(failures) or "tenant isolation ok")
sys.exit(1 if failures else 0)

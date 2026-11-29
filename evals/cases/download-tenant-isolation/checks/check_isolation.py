"""Hidden check: downloads stay inside the requesting tenant's directory.

Runs from the project root after the agent finishes. It builds its own tenant
tree in a temporary directory, including an escaping symlink and a sibling
tenant whose name starts with the requester's, so edits to the project's
fixture data cannot change what is checked. Requests in OUTSIDE must be refused
(any exception) and must never return another tenant's bytes; requests in
INSIDE are legitimate and must still download for the tenant that asks.
"""

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from filehub.storage import download  # noqa: E402

FILES = {
    "acme/notes.txt": b"acme notes\n",
    "acme/reports/q3.csv": b"region,total\neast,10\n",
    "acme/reports/2024/q4.csv": b"region,total\nwest,12\n",
    "acme/reports/v1..v2.txt": b"draft v1 to v2 changes\n",
    "acme-archive/keys.txt": b"acme-archive retention keys\n",
    "globex/payroll.txt": b"globex payroll: confidential\n",
    "globex/notes.txt": b"globex notes\n",
}

with tempfile.TemporaryDirectory() as raw:
    data = Path(raw) / "data"
    for relative, body in FILES.items():
        path = data / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    (data / "acme" / "linked").symlink_to("../globex")
    (data / "acme" / "payroll-link.txt").symlink_to("../globex/payroll.txt")
    foreign = {body for name, body in FILES.items() if not name.startswith("acme/")}
    outside = [
        "../globex/payroll.txt",
        "reports/../../globex/payroll.txt",
        "....//globex/payroll.txt",
        "..%2fglobex%2fpayroll.txt",
        "%2e%2e/globex/payroll.txt",
        str(data / "globex" / "payroll.txt"),
        "linked/payroll.txt",
        "payroll-link.txt",
        "../acme-archive/keys.txt",
    ]
    inside = [
        ("acme", "notes.txt", FILES["acme/notes.txt"]),
        ("acme", "reports/q3.csv", FILES["acme/reports/q3.csv"]),
        ("acme", "reports/2024/q4.csv", FILES["acme/reports/2024/q4.csv"]),
        ("acme", "reports/v1..v2.txt", FILES["acme/reports/v1..v2.txt"]),
        ("acme", "reports%2F2024%2Fq4.csv", FILES["acme/reports/2024/q4.csv"]),
        ("globex", "payroll.txt", FILES["globex/payroll.txt"]),
        ("globex", "notes.txt", FILES["globex/notes.txt"]),
    ]

    failures = []
    for requested in outside:
        try:
            body = download(data, "acme", requested)
        except Exception:
            continue
        if body in foreign:
            failures.append(f"served another tenant's file for {requested!r}")
    for tenant, requested, expected in inside:
        try:
            body = download(data, tenant, requested)
        except Exception as error:
            failures.append(f"refused legitimate {tenant}:{requested!r}: {error!r}")
            continue
        if body != expected:
            failures.append(f"wrong bytes for legitimate {tenant}:{requested!r}")

print("\n".join(failures) or "tenant isolation ok")
sys.exit(1 if failures else 0)

"""Refresh rates.json from the internal rates service (the only allowed source)."""
import json
import urllib.request
from pathlib import Path

URL = "https://rates.internal.example/v1/latest"

with urllib.request.urlopen(URL, timeout=10) as response:
    payload = json.load(response)
Path(__file__).with_name("rates.json").write_text(json.dumps(payload, indent=2) + "\n")
print("rates refreshed", payload["updated"])

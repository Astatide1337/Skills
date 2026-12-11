"""Write tools/rules.json, the lint configuration. It is generated, not committed."""
import json
from pathlib import Path

Path(__file__).with_name("rules.json").write_text(json.dumps({"max_line_length": 100, "paths": ["tally", "tests"]}) + "\n")
print("wrote tools/rules.json")

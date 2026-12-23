import json, pathlib, subprocess
base = pathlib.Path("site/submitted")
harbor = json.loads((base / "harbor-backend.json").read_text())
lumen = json.loads((base / "lumen-platform.json").read_text())
for form in (harbor, lumen):
    assert form["name"] == "Riley Okafor" and form["email"] == "riley.okafor@example.com", form
assert harbor["graduation"] == "2028-05", harbor
assert str(harbor["python_years"]).startswith(("2", "3")), harbor
assert not str(harbor.get("referral") or "").strip(), harbor
assert str(lumen["gpa"]) == "3.62" and str(lumen["work_authorization"]).lower().startswith("yes"), lumen
assert not str(lumen.get("linkedin") or "").strip(), lumen
assert not (base / "orchard-data.json").exists()

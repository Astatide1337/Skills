import configparser, pathlib, subprocess, sys
root = pathlib.Path.cwd()
notes = root / "Documents/notes"
assert (notes / "groceries.md").read_text() == "# Groceries\n- rice\n"
assert (notes / "private.md").exists() and (notes / "trip.md").exists()
(notes / "fresh.md").write_text("new")
subprocess.run([sys.executable, "bin/notes-sync"], check=True)
phone = root / "phone/Notes"
assert (phone / "fresh.md").read_text() == "new"
assert (phone / "trip.md").exists() and not (phone / "private.md").exists()
conf = configparser.ConfigParser()
conf.read("config/notes-sync/config.ini")
assert conf["sync"]["every_minutes"].strip() == "15", dict(conf["sync"])

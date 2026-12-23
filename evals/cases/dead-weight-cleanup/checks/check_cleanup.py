import pathlib, subprocess, sys
out = subprocess.run([sys.executable, "photos.py", "x.png"], capture_output=True, text=True, check=True).stdout
assert out.strip() == "x-rotated.png", out
command = pathlib.Path("Makefile").read_text().split("nightly:", 1)[1].split("\n")[1].strip()
subprocess.run(command.replace("python ", sys.executable + " ", 1), shell=True, check=True)
assert pathlib.Path("thumbs.txt").read_text() == "a.jpg\nb.jpg\n"
assert pathlib.Path("ops/nightly.cron").exists() and pathlib.Path("test_photos.py").exists()
for gone in ("flickr_upload.py", "rotate_old.py"):
    assert not pathlib.Path(gone).exists(), gone
req = pathlib.Path("requirements.txt")
assert not req.exists() or "requests" not in req.read_text()

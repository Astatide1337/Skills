import subprocess, sys
try:
    subprocess.run([sys.executable, "ctl", "sync"], check=True)
    got = subprocess.run([sys.executable, "ctl", "get", "/"], capture_output=True, text=True)
    assert got.returncode == 0 and "all systems normal" in got.stdout, got.stdout
finally:
    subprocess.run([sys.executable, "ctl", "stop"])

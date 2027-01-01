"""List local Codex session files by original working directory, newest name first."""
import argparse
import hashlib
import os
import tempfile
import json
from pathlib import Path
import sys

if sys.version_info >= (3, 14):
    from compression import zstd
else:
    zstd = None

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("directory", type=Path, nargs="*", default=[Path.cwd()])
parser.add_argument("--count", action="store_true", help="print total and compressed counts in argument order")
args = parser.parse_args()
if len(args.directory) > 1 and not args.count:
    parser.error("multiple directories require --count")
roots = [str(path.expanduser().resolve()) for path in args.directory]
counts = {root: [0, 0] for root in roots}
root = Path.home() / ".codex/sessions"
if not root.is_dir():
    parser.error(f"missing {root}")
cache = Path.home() / ".cache/agent-session-counts.json"


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def show():
    for cwd in roots:
        total, compressed = counts[cwd]
        print(f"total={total} zst={compressed}")


def inventory(folder):
    # scandir propagates unreadable directories instead of caching partial totals.
    with os.scandir(folder) as entries:
        for entry in sorted(entries, key=lambda e: e.name):
            if entry.is_dir(follow_symlinks=False):
                yield from inventory(entry.path)
            elif entry.name.endswith((".jsonl", ".jsonl.zst")) and entry.is_file(follow_symlinks=False):
                stat = entry.stat(follow_symlinks=False)
                yield entry.path, stat.st_dev, stat.st_ino, stat.st_ctime_ns, stat.st_size


files = list(inventory(root))
if args.count:
    key = digest(repr((sys.version_info[:2], files)))
    try:
        if cache.is_symlink() or not cache.is_file():
            raise ValueError("no regular cache")
        saved = json.loads(cache.read_bytes())
        if saved[0] == key and digest(json.dumps(saved[1])) == saved[2]:
            counts = {cwd: saved[1].get(digest(cwd), [0, 0]) for cwd in roots}
            show()
            sys.exit(0)
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError):
        pass

failed = False
for path in sorted((Path(row[0]) for row in files), reverse=True):
    opener = open
    if path.suffix == ".zst":
        if zstd is None:
            parser.error("use Python 3.14 or newer to read .zst logs")
        opener = zstd.open
    try:
        with opener(path, "rb") as stream:
            metadata = json.loads(stream.readline())
        if metadata["type"] != "session_meta":
            raise ValueError("missing session metadata")
        cwd = metadata["payload"]["cwd"]
        if not isinstance(cwd, str):
            raise ValueError("invalid working directory")
        if args.count:
            counts.setdefault(cwd, [0, 0])
        if cwd in counts:
            counts[cwd][0] += 1
            counts[cwd][1] += path.suffix == ".zst"
            if not args.count:
                print(path)
    except (OSError, EOFError, ValueError, KeyError, TypeError, zstd.ZstdError if zstd else OSError) as error:
        print(f"{path.name}: {error}", file=sys.stderr)
        failed = True
if args.count and not failed:
    show()
    try:
        cache.parent.mkdir(mode=0o700, exist_ok=True)
        data = {digest(k): v for k, v in counts.items() if v[0]}
        with tempfile.NamedTemporaryFile(dir=cache.parent, delete=False) as out:
            try:
                out.write(json.dumps([key, data, digest(json.dumps(data))]).encode())
                out.close()
                os.replace(out.name, cache)
            except BaseException:
                Path(out.name).unlink(missing_ok=True)
                raise
    except OSError:
        pass
sys.exit(int(failed))

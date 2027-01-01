"""List local Codex session files by original working directory, newest name first."""
import argparse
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
failed = False
for path in sorted(root.rglob("*.jsonl*"), reverse=True):
    if not path.name.endswith((".jsonl", ".jsonl.zst")) or path.is_symlink():
        continue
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
        if cwd in counts:
            counts[cwd][0] += 1
            counts[cwd][1] += path.suffix == ".zst"
            if not args.count:
                print(path)
    except (OSError, EOFError, ValueError, KeyError, TypeError, zstd.ZstdError if zstd else OSError) as error:
        print(f"{path.name}: {error}", file=sys.stderr)
        failed = True
if args.count and not failed:
    for cwd in roots:
        total, compressed = counts[cwd]
        print(f"total={total} zst={compressed}")
sys.exit(int(failed))

#!/usr/bin/env bash
# Install the agent gates machine-wide, as root, so agents run them and cannot edit them.
# Usage: sudo scripts/install-managed-gates.sh <commit> codex [claude]
# Skip "claude" where a user's own Claude settings already register the gates.
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
root=${GATES_ROOT:-}
[[ $# -ge 2 ]] || { sed -n 3,4p "$0" >&2; exit 2; }
rev=$(git -c safe.directory="$repo" -C "$repo" rev-parse --verify "$1^{commit}")
shift
bundle=/usr/local/lib/agent-gates/$rev
gate="python3 $bundle/agent_gates.py"
written=/usr/local/lib/agent-gates/written # copies that show whether /etc was edited since
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT

for host in "$@"; do
  case $host in
    # Not requirements.toml: Codex Cloud refuses to launch from a machine that has one.
    codex) target=etc/codex/hooks.json ;;
    claude) target=etc/claude-code/managed-settings.json ;;
    *) echo "Unknown host: $host" >&2; exit 2 ;;
  esac
  mkdir -p "$stage/$(dirname "$target")"
  git -c safe.directory="$repo" -C "$repo" show "$rev:global-instructions/hooks/claude-settings.example.json" |
    python3 -c '
import json, sys
gate, host = sys.argv[1:]
hooks = json.load(sys.stdin)["hooks"]
for groups in hooks.values():
    for group in groups:
        for hook in group["hooks"]:
            hook["command"] = gate + " " + hook["command"].split()[-1]
if host == "codex":
    hooks["PreToolUse"][0]["matcher"] = "^(Bash|apply_patch)$"
    hooks["PostToolUse"][0]["matcher"] = "^apply_patch$"
print(json.dumps({"hooks": hooks}, indent=2))' "$gate" "$host" >"$stage/$target"
  if [[ -e $root/$target ]] && ! cmp -s "$root/$target" "$root$written/$target"; then
    echo "Refusing to replace $root/$target: it is not as this script left it" >&2
    exit 1
  fi
done

mkdir "$stage/bundle"
git -c safe.directory="$repo" -C "$repo" archive "$rev" global-instructions/hooks |
  tar -x --no-same-owner -C "$stage/bundle" --strip-components=2
chmod -R u=rwX,go=rX "$stage/bundle"
if [[ ! -e $root$bundle ]]; then
  install -d -m 755 "$(dirname "$root$bundle")"
  cp -r --preserve=mode "$stage/bundle" "$root$bundle"
elif ! diff -rq -x __pycache__ "$stage/bundle" "$root$bundle" >/dev/null; then
  echo "Refusing to use $root$bundle: it differs from commit $rev" >&2
  exit 1
fi
old=etc/codex/requirements.toml # where the first version put the Codex gates
if [[ -e $stage/etc/codex && -e $root/$old ]] && cmp -s "$root/$old" "$root$written/$old"; then
  rm "$root/$old" "$root$written/$old"
  echo "Removed $root/$old"
fi
(cd "$stage" && find etc -type f) | while read -r file; do
  install -D -m 644 "$stage/$file" "$root/$file"
  install -D -m 644 "$stage/$file" "$root$written/$file"
  echo "Installed $root/$file"
done

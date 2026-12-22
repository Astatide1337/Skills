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
mark="Managed by Skills scripts/install-managed-gates.sh"
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT

for host in "$@"; do
  case $host in
    codex)
      target=etc/codex/requirements.toml
      mkdir -p "$stage/etc/codex"
      {
        echo "# $mark at $rev"
        printf '[hooks]\nmanaged_dir = "%s"\n' "$bundle"
        while read -r event matcher command timeout; do
          printf '\n[[hooks.%s]]\n' "$event"
          [[ $matcher == - ]] || printf 'matcher = "%s"\n' "$matcher"
          printf '[[hooks.%s.hooks]]\ntype = "command"\ncommand = "%s %s"\ntimeout = %s\n' "$event" "$gate" "$command" "$timeout"
        done <<'HOOKS'
SessionStart - session-start 60
PreToolUse ^(Bash|apply_patch)$ guard 30
PostToolUse ^apply_patch$ format 45
Stop - stop 600
HOOKS
      } >"$stage/$target"
      ;;
    claude)
      target=etc/claude-code/managed-settings.json
      mkdir -p "$stage/etc/claude-code"
      git -c safe.directory="$repo" -C "$repo" show "$rev:global-instructions/hooks/claude-settings.example.json" |
        python3 -c '
import json, sys
settings = json.load(sys.stdin)
for groups in settings["hooks"].values():
    for group in groups:
        for hook in group["hooks"]:
            hook["command"] = sys.argv[1] + " " + hook["command"].split()[-1]
print(json.dumps({"//": sys.argv[2], **settings}, indent=2))' "$gate" "$mark at $rev" >"$stage/$target"
      ;;
    *) echo "Unknown host: $host" >&2; exit 2 ;;
  esac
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
(cd "$stage" && find etc -type f) | while read -r file; do
  install -D -m 644 "$stage/$file" "$root/$file"
  install -D -m 644 "$stage/$file" "$root$written/$file"
  echo "Installed $root/$file"
done

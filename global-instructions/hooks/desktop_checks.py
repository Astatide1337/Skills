"""Fallbacks for the owner's existing checkouts. Never infer a command from a basename alone."""
import ast
import os
from pathlib import Path
import re
import sys

DESKTOP = Path("/home/sohamb/Desktop")
CHECKS = {
    "Midas": "cd tools && TMPDIR=/tmp ../.venv/bin/python -B -m unittest discover -s tests && ../.venv/bin/python -B main.py --help",
    "Portfolio": "npm run lint && npm run typecheck && npm test",
    "agent-clis": "npm test",
    "astatide-wiki": "npm run typecheck && npm test",
    "audelle": "npm --prefix web test && cd server && uv run --frozen python -m pytest -q",
    "brain": "python3 scripts/check.py . && python3 scripts/test_check.py && python3 scripts/test_check_pr.py",
    "chalk": "node tools/checks/ruler.mjs && node tools/checks/engine.mjs && node tools/checks/stories.mjs && node tools/checks/controls.mjs && node_modules/.bin/tsc --noEmit",
    "engineering-workflow-bench": "python3 -B -m unittest discover -s tests",
    "faceless": "FACELESS_CHROMIUM_EXECUTABLE_PATH=/usr/bin/google-chrome-stable npm test",
    "ohmyzen": 'z="$HOME/.local/opt/ohmyzen-zen"; cmp src/config.js "$z/config.js" && '
                'cmp src/governor.js "$z/ohmyzen/governor.js" && agent-screen bash tests/smoke.sh "$z/zen-bin"',
}


def fallback(root):
    if (sys.platform != "linux" or os.uname().nodename != "lestatide"
            or root.parent != DESKTOP or root.resolve() != root):
        return None
    if root.name in {"Fleet", "personalAPI", "Gitlab"}:
        return [sys.executable, "-I", str(Path(__file__).resolve()), root.name]
    return CHECKS.get(root.name)


def static_checks(root, project):
    if project == "Gitlab":
        for name in ("export.py", "main.py"):
            ast.parse((root / name).read_bytes(), name)
        return "Python syntax only; no exports or account access"
    if project not in {"Fleet", "personalAPI"}:
        raise ValueError("unknown static profile")
    paths = [root / "README.md"]
    if project == "Fleet":
        paths.extend(sorted(root.glob("*/*.md")))
    for path in paths:
        content = path.read_text()
        if not content.strip():
            raise ValueError(f"empty document: {path}")
        for link in re.findall(r"\]\(([^) #]+)(?:#[^)]*)?\)", content):
            if ":" not in link and not (path.parent / link).exists():
                raise ValueError(f"missing local link: {path} -> {link}")
    return f"{len(paths)} documents: content and local link checks only"


if __name__ == "__main__":
    print(static_checks(Path.cwd(), sys.argv[1]))

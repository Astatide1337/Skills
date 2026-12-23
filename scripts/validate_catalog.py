#!/usr/bin/env python3
"""Deterministic catalog and skill structure validation."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter
from collections.abc import Hashable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, NoReturn
from urllib.parse import unquote

import yaml
from markdown_it import MarkdownIt
from markdown_it.common.utils import unescapeAll
from markdown_it.rules_inline import StateInline

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
FRONTMATTER = re.compile(r"\A---\r?\n(.*?)^---[ \t]*(?:\r?\n|$)", re.DOTALL | re.MULTILINE)
LOCAL_AUTOLINK = re.compile(r"<([^<>\s`]+)>")
URI_SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
DEBT_KINDS = ("escape", "chain", "missing")
BUNDLE_DIRS = ("references", "playbooks", "scripts", "assets")
# The initial audit introduces the allowlist. The old base workflow checks out
# only the PR head, so pin the reviewed initial fingerprints for that base.
BOOTSTRAP_BASE = "a68cd446784d3645e8887b18aacefe3e5553a5b6"
BOOTSTRAP_DEBT_SHA256 = "df112dbd9da30203a7f98fa89dc7818660030c505671b61e92bf0f080a97832c"
# Local routing budget (harness limit is 1,024). Room for what + when + key
# terms while keeping always-visible catalog metadata compact.
MAX_DESCRIPTION_CHARS = 200
RUNBOOK_NAMES = {
    "agents.md",
    "audit.md",
    "build.md",
    "errand.md",
    "live-service.md",
    "my-machine.md",
    "plan.md",
    "review.md",
    "understand.md",
    "visual.md",
}
SHARED_NAMES = {"deliver.md", "long-run.md", "pickup.md", "tests.md", "worker.md"}
MAX_RUNBOOK_CHARS = 2_600
RUNBOOK_OPENING = ("**Use when**", "**Not when**", "**The owner gets**")
RUNBOOK_SECTIONS = ("Read first", "Steps", "Check", "Ask first", "Reply")


def strict_graph(name: str) -> bool:
    return name == "follow-instructions"


def fail(message: str) -> NoReturn:
    raise ValueError(message)


def validate_description(name: str, description: object) -> None:
    if (not isinstance(description, str) or not description.strip()
            or len(description) > MAX_DESCRIPTION_CHARS
            or description.splitlines() != [description]):
        fail(
            f"description for {name} must be a non-empty, single-line trigger "
            f"of at most {MAX_DESCRIPTION_CHARS} characters"
        )


class UniqueKeyLoader(yaml.SafeLoader):
    def __init__(self, stream):
        super().__init__(stream)
        self.flattened = set()

    def flatten_mapping(self, node):
        if node in self.flattened:
            return
        keys = set()
        for key_node, _ in node.value:
            if key_node.tag == "tag:yaml.org,2002:merge":
                key = (key_node.tag,)
            elif key_node.tag == "tag:yaml.org,2002:value":
                key = key_node.value
            else:
                key = self.construct_object(key_node)
            if not isinstance(key, Hashable):
                raise yaml.constructor.ConstructorError(
                    None, None, "unhashable YAML key", key_node.start_mark
                )
            if key in keys:
                raise yaml.constructor.ConstructorError(
                    None, None, "duplicate YAML key in mapping", key_node.start_mark
                )
            keys.add(key)
        super().flatten_mapping(node)
        self.flattened.add(node)


# The harnesses' YAML booleans are true/false. PyYAML also resolves YAML 1.1
# spellings such as yes/no, which can leave a flag ineffective at runtime.
BOOL_TAG = "tag:yaml.org,2002:bool"
UniqueKeyLoader.yaml_implicit_resolvers = {
    key: [(tag, pattern) for tag, pattern in resolvers if tag != BOOL_TAG]
    for key, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
UniqueKeyLoader.add_implicit_resolver(
    BOOL_TAG, re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$"), "tTfF",
)


def load_yaml(text: str, path: Path):
    try:
        return yaml.load(text, Loader=UniqueKeyLoader)
    except yaml.YAMLError as exc:
        fail(f"{path}: {exc}")


def validate_skill(path: Path, names: set[str]) -> str:
    if path.parent.is_symlink() or not path.resolve().is_relative_to(path.parent.resolve()):
        fail(f"{path}: exported skill resolves outside its package")
    try:
        text = path.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        fail(f"skill file is not UTF-8: {path}")
    match = FRONTMATTER.match(text)
    if not match:
        fail(f"missing YAML frontmatter: {path}")
    data = load_yaml(match[1], path)
    if not isinstance(data, dict):
        fail(f"frontmatter is not a YAML mapping: {path}")
    name = data.get("name")
    if (not isinstance(name, str) or not NAME.fullmatch(name) or len(name) > 64
            or "anthropic" in name or "claude" in name):
        fail(f"invalid skill name in {path}")
    if name != path.parent.name or name in names:
        fail(f"duplicate or mismatched skill name: {name} in {path}")
    validate_description(name, data.get("description"))
    if "compatibility" in data:
        value = data["compatibility"]
        if not isinstance(value, str) or not value.strip() or len(value) > 500:
            fail(f"compatibility for {name} must be a nonblank string of at most 500 characters")
    if "metadata" in data:
        value = data["metadata"]
        if not isinstance(value, dict) or any(
            not isinstance(key, str) or not isinstance(item, str) for key, item in value.items()
        ):
            fail(f"metadata for {name} must map strings to strings")

    body = text[match.end():]
    if len(body) >= 20_000 or len(body.splitlines()) >= 500:
        fail(f"body in {path} must be under 20,000 characters and under 500 lines")
    validate_invocation(path, data, body)
    names.add(name)
    return body


def validate_invocation(path: Path, data: dict, body: str) -> None:
    if data.get("disable-model-invocation", False) is not False:
        fail(f"{path}: disable-model-invocation must be false")

    agent = path.parent / "agents/openai.yaml"
    if agent.exists() or agent.is_symlink():
        if not agent.resolve().is_relative_to(path.parent.resolve()):
            fail(f"{agent}: agent metadata resolves outside its package")
        metadata = load_yaml(agent.read_text(encoding="utf-8"), agent)
        policy = metadata.get("policy", {}) if isinstance(metadata, dict) else None
        implicit = policy.get("allow_implicit_invocation", True) if isinstance(policy, dict) else None
        if implicit is not True:
            fail(f"{agent}: policy.allow_implicit_invocation must be true")


def validate_catalog(catalog: object, exported: set[str]) -> None:
    if not isinstance(catalog, dict) or not isinstance(catalog.get("skills"), list):
        fail("catalog.yaml needs a skills list")
    profiles = catalog.get("profiles")
    if not isinstance(profiles, dict):
        fail("catalog.yaml needs a profiles mapping")

    paths: dict[str, str] = {}
    for entry in catalog["skills"]:
        if not isinstance(entry, dict):
            fail("catalog.yaml skill entries must be mappings")
        path, profile = entry.get("exported_path"), entry.get("profile")
        if not isinstance(path, str) or not isinstance(profile, str):
            fail("catalog.yaml skill entries need string exported_path and profile fields")
        if path in paths:
            fail(f"duplicate catalog entry: {path}")
        paths[path] = profile
    if paths.keys() != exported:
        fail(f"catalog entry mismatch: missing {sorted(exported - paths.keys())}; "
             f"unexpected {sorted(paths.keys() - exported)}")

    memberships: dict[str, str] = {}
    for profile, members in profiles.items():
        if not isinstance(profile, str) or not isinstance(members, list):
            fail("catalog.yaml profiles must map names to lists")
        for name in members:
            if not isinstance(name, str) or not NAME.fullmatch(name):
                fail(f"invalid profile member in {profile}: {name!r}")
            path = f"skills/{name}/SKILL.md"
            if path in memberships:
                fail(f"duplicate profile membership: {name}")
            memberships[path] = profile
    if memberships != paths:
        mismatch = sorted(path for path in memberships.keys() | paths.keys()
                          if memberships.get(path) != paths.get(path))
        fail(f"catalog profile membership mismatch: {', '.join(mismatch)}")


def local_autolink(state: StateInline, silent: bool) -> bool:
    """Recognize the catalog's path-shaped angle links within inline Markdown."""
    match = LOCAL_AUTOLINK.match(state.src, state.pos, state.posMax)
    if match is None or URI_SCHEME.match(match[1]):
        return False
    target = match[1]
    path = re.split(r"[?#]", target, maxsplit=1)[0]
    if "/" not in path.lstrip("/") and ("." not in path or "@" in path):
        return False
    if not silent:
        token = state.push("local_autolink", "", 0)
        token.content = unescapeAll(target)
    state.pos = match.end()
    return True


MARKDOWN = MarkdownIt("commonmark")
MARKDOWN.inline.ruler.after("html_inline", "local_autolink", local_autolink)
# Keep destinations as written (entities decoded, no percent-encoding or trimming);
# the graph decodes them once, so `&#32;` and `%20` reach the filesystem check alike.
MARKDOWN.normalizeLink = lambda url: url


def destinations(markdown: str) -> Iterator[tuple[str, Literal["code", "link", "image"]]]:
    """Extract links, images and candidate code paths from markdown-it-py CommonMark.

    The catalog also accepts path-shaped angle links such as <references/guide.md>.
    """
    for block in MARKDOWN.parse(markdown):
        if block.type != "inline":
            continue
        in_link = 0  # angle text inside a link label is label text, not a destination
        for token in block.children or ():
            if token.type in ("link_open", "link_close"):
                in_link += 1 if token.type == "link_open" else -1
            if token.type == "code_inline":
                if re.fullmatch(r"[^\s`]+", code := token.content.strip(" ")):
                    yield code, "code"
            elif token.type == "local_autolink" and not in_link:
                yield token.content, "link"
            elif token.type == "link_open" and (href := token.attrGet("href")):
                yield href, "link"
            elif token.type == "image" and (src := token.attrGet("src")):
                yield src, "image"


@dataclass(frozen=True)
class FileLink:
    target: Path
    escapes: bool
    markdown_link: bool


@dataclass
class SkillGraph:
    files: dict[Path, set[FileLink]]
    routes: dict[Path, set[str]]


def skill_links(skill_dir: Path, body: str) -> SkillGraph:
    owner = skill_dir.resolve()
    paths = sorted(skill_dir.rglob("*"))
    for path in paths:
        if path.is_symlink() and not path.resolve().is_relative_to(owner):
            fail(f"{path}: bundled path resolves outside its package")

    graph = SkillGraph({}, {})
    entry = skill_dir / "SKILL.md"
    for path in paths:
        if path.suffix != ".md" or not path.is_file():
            continue
        markdown = body if path == entry else path.read_text(encoding="utf-8")
        targets = set()
        for raw, kind in destinations(markdown):
            inline_code = kind == "code"
            if raw.startswith("skill:"):
                graph.routes.setdefault(path, set()).add(raw.removeprefix("skill:"))
                continue
            if raw.startswith("//") or URI_SCHEME.match(raw):
                continue
            path_text = raw if inline_code else re.split(r"[?#]", raw, maxsplit=1)[0]
            if not path_text or (inline_code and re.search(r"[*?\[<>{}]", path_text)):
                continue
            local = unquote(path_text)
            local_path = Path(local)
            candidate = path.parent / local_path
            if inline_code:
                explicit = local.startswith(("./", "../")) or (
                    local_path.is_absolute() and bool(local_path.suffix)
                )
                prefix = local.split("/", 1)[0]
                in_local_dir = bool(prefix) and "/" in local and (path.parent / prefix).is_dir()
                # A bare bundle path can be relative to the skill entry.
                if "/" in local and prefix in BUNDLE_DIRS and not in_local_dir:
                    bundled = owner / local_path
                    if path == entry or bundled.is_file() or prefix in ("scripts", "assets"):
                        candidate = bundled
                        explicit = True
                if not (explicit or in_local_dir or candidate.is_file()):
                    continue
            target = candidate.resolve()
            targets.add(FileLink(target, local_path.is_absolute() or not target.is_relative_to(owner),
                                 kind == "link"))
        graph.files[path] = targets
    return graph


def validate_reference_routes(skill_dir: Path, graph: SkillGraph) -> None:
    """Every bundled Markdown reference needs a route from its skill entry."""
    owner = skill_dir.resolve()
    pending = [(owner / "SKILL.md").resolve()]
    reached: set[Path] = set()
    routes = {path.resolve(): targets for path, targets in graph.files.items()}
    while pending:
        path = pending.pop()
        if path in reached:
            continue
        reached.add(path)
        for link in routes.get(path, ()):
            if not link.escapes and link.target in routes:
                pending.append(link.target)
    missing = routes.keys() - reached
    if missing:
        fail(f"unreachable Markdown in {owner.name}: "
             + ", ".join(str(path.relative_to(owner)) for path in sorted(missing)))


def missing_direct_references(skill: Path, graph: SkillGraph) -> set[Path]:
    entry = skill / "SKILL.md"
    linked = {link.target for link in graph.files[entry] if not link.escapes and link.markdown_link}
    return {path for path in graph.files.keys() - {entry} if path.resolve() not in linked}


def runbook_to_shared(skill: Path, path: Path, target: Path) -> bool:
    """A runbook may send the agent to a shared step list, and nowhere else."""
    return path.parent == skill / "runbooks" and target.parent == (skill / "shared").resolve()


def validate_strict_files(skill: Path, graph: SkillGraph) -> None:
    for path, targets in graph.files.items():
        for link in sorted(targets, key=lambda link: link.target):
            if link.escapes:
                fail(f"{path}: destination escapes its package or uses an absolute path: {link.target}")
            if not link.target.exists():
                fail(f"{path}: missing target: {link.target}")
            if path != skill / "SKILL.md" and not runbook_to_shared(skill, path, link.target):
                fail(f"{path}: reference must have no local file destinations: {link.target}")
    for path in sorted(missing_direct_references(skill, graph)):
        fail(f"{skill / 'SKILL.md'}: no direct Markdown link to {path.relative_to(skill)}")


def report_route_debt(root: Path, packages: dict[Path, SkillGraph]) -> None:
    direct = []
    named = []
    routes = {skill.name: {name for targets in graph.routes.values() for name in targets}
              for skill, graph in packages.items()}

    def reaches(source: str, destination: str) -> bool:
        pending = [source]
        visited = set()
        while pending:
            name = pending.pop()
            if name == destination:
                return True
            if name not in visited:
                visited.add(name)
                pending.extend(routes.get(name, ()))
        return False

    for skill, graph in packages.items():
        entry = skill / "SKILL.md"
        for path in missing_direct_references(skill, graph):
            direct.append(f"no direct Markdown link: {entry.relative_to(root)} -> {path.relative_to(root)}")
        for path, targets in graph.routes.items():
            for name in sorted(targets):
                if name not in routes:
                    issue = "unknown"
                elif name == skill.name:
                    issue = "self"
                elif reaches(name, skill.name):
                    issue = "cyclic"
                else:
                    continue
                detail = f"{issue} skill route: {path.relative_to(root)} -> skill:{name}"
                if strict_graph(skill.name):
                    fail(detail)
                named.append(detail)

    print(f"Route debt (report only): {len(direct)} without direct Markdown links, {len(named)} invalid skill routes")
    for detail in sorted(direct + named):
        print(f"  {detail}")


def debt_fingerprints(text: str, source: Path | str) -> set[tuple[str, str, str]]:
    entries = json.loads(text)
    if not isinstance(entries, list) or any(
        not isinstance(entry, list) or len(entry) != 3
        or any(not isinstance(value, str) for value in entry)
        or entry[0] not in ("escape", "chain") for entry in entries
    ):
        fail(f"invalid graph debt allowlist: {source}")
    fingerprints = {tuple(entry) for entry in entries}
    if len(fingerprints) != len(entries):
        fail(f"duplicate graph debt fingerprint: {source}")
    return fingerprints


def base_debt(root: Path, allowlist: Path, base_ref: str,
              allowed: set[tuple[str, str, str]]) -> set[tuple[str, str, str]]:
    def git(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)

    revision = git("rev-parse", "--verify", "--end-of-options", f"{base_ref}^{{commit}}")
    if base_ref in (BOOTSTRAP_BASE, "0" * 40) or revision.stdout.strip() == BOOTSTRAP_BASE:
        # Hash normalized rows so reformatting the baseline does not change its identity.
        digest = hashlib.sha256(json.dumps(sorted(allowed)).encode()).hexdigest()
        if digest != BOOTSTRAP_DEBT_SHA256:
            fail("graph debt allowlist differs from the pinned initial audit baseline")
        return allowed
    if revision.returncode:
        fail(f"cannot resolve graph debt base {base_ref!r}: {revision.stderr.strip()}")
    base_path = f"{revision.stdout.strip()}:{allowlist.relative_to(root).as_posix()}"
    baseline = git("show", base_path)
    if baseline.returncode:
        fail(f"cannot read graph debt allowlist from {base_ref!r}: {baseline.stderr.strip()}")
    return debt_fingerprints(baseline.stdout, base_path)


def validate_graph_debt(
    root: Path, packages: dict[Path, SkillGraph], allowlist: Path, *, base_ref: str | None = None,
) -> None:
    seen = set()
    totals = Counter()
    details = []
    for skill, graph in packages.items():
        if strict_graph(skill.name):
            validate_strict_files(skill, graph)
        issues = set()
        for path, targets in graph.files.items():
            source = path.relative_to(root).as_posix()
            for link in targets:
                target = link.target
                destination = os.path.relpath(target, root)
                if link.escapes:
                    issues.add(("escape", source, destination))
                if not target.exists():
                    issues.add(("missing", source, destination))
                elif (path != skill / "SKILL.md" and target.is_file() and target != path.resolve()
                      and not runbook_to_shared(skill, path, target)):
                    issues.add(("chain", source, destination))
        counts = Counter(kind for kind, _, _ in issues)
        totals.update(counts)
        details.append(f"  {skill.name}: " + ", ".join(
            f"{counts[kind]} {kind}" for kind in DEBT_KINDS
        ))
        seen.update(issues)

    print("Graph debt: " + ", ".join(f"{totals[kind]} {kind}" for kind in DEBT_KINDS))
    for detail in details:
        print(detail)
    report_route_debt(root, packages)

    allowed = debt_fingerprints(allowlist.read_text(encoding="utf-8"), allowlist)
    added = allowed - base_debt(root, allowlist, base_ref, allowed) if base_ref is not None else set()
    debt = {item for item in seen if item[0] != "missing"}
    errors = []
    for message, issues in (
        ("added graph debt fingerprint", added),
        ("new graph debt", debt - allowed),
        ("stale graph debt entry", allowed - debt),
        ("missing target", seen - debt),
    ):
        for kind, source, destination in sorted(issues):
            errors.append(f"{message} ({kind}): {source} -> {destination}")
    if errors:
        fail("\n".join(errors))


def validate_numbered_steps(path: Path, tokens: list, lines: list[str]) -> None:
    lists = [token for token in tokens if token.type == "ordered_list_open" and token.level == 0]
    if len(lists) != 1:
        fail(f"{path}: needs exactly one numbered list of steps")
    steps = [token for token in tokens if token.type == "list_item_open" and token.level == 1
             and lists[0].map[0] <= token.map[0] < lists[0].map[1]]
    for number, step in enumerate(steps, 1):
        text = "\n".join(lines[slice(*step.map)])
        if step.info != str(number) or not re.sub(r"^\s*\d+[.)]", "", text).strip():
            fail(f"{path}: steps must be numbered from 1 without gaps or empty steps")


def validate_runbook(path: Path) -> None:
    """Every runbook has the same parts in the same order, so one can be tuned alone."""
    body = path.read_bytes().decode("utf-8")
    if len(body) > MAX_RUNBOOK_CHARS:
        fail(f"{path}: runbook must be at most {MAX_RUNBOOK_CHARS:,} characters")
    tokens = MARKDOWN.parse(body)
    lines = body.splitlines()
    headings = [(token.tag, tokens[i + 1].content, token.map[0])
                for i, token in enumerate(tokens) if token.type == "heading_open"]
    if not headings or headings[0][0] != "h1" or [h[0] for h in headings].count("h1") != 1:
        fail(f"{path}: runbook needs one title first")
    sections = [title for _, title, _ in headings[1:] if title != "Notes"]
    if sections != list(RUNBOOK_SECTIONS) or any(tag != "h2" for tag, _, _ in headings[1:]):
        fail(f"{path}: runbook sections must be {list(RUNBOOK_SECTIONS)}, found {sections}")
    opening = [line for line in lines[1:headings[1][2]] if line.strip()]
    if len(opening) != 3 or any(
        not line.startswith(label) or len(line) <= len(label) + 1
        for line, label in zip(opening, RUNBOOK_OPENING)
    ):
        fail(f"{path}: runbook must open with {', '.join(RUNBOOK_OPENING)}")
    starts = [line for _, _, line in headings[1:]] + [len(lines)]
    for (_, title, start), end in zip(headings[1:], starts[1:]):
        if not any(line.strip() for line in lines[start + 1:end]):
            fail(f"{path}: runbook section {title!r} is empty")
    validate_numbered_steps(path, tokens, lines)


def validate_coordinator(skill: Path, body: str) -> None:
    if len(body) > 10_000:
        fail(f"{skill / 'SKILL.md'}: coordinator body must be at most 10,000 characters")
    for folder, expected in (("runbooks", RUNBOOK_NAMES), ("shared", SHARED_NAMES)):
        directory = skill / folder
        found = {path.name for path in directory.iterdir()} if directory.is_dir() else set()
        if found != expected:
            fail(f"{directory}: files must be exactly {sorted(expected)}, found {sorted(found)}")
    rows = [line for line in (skill / "SKILL.md").read_text(encoding="utf-8").splitlines()
            if line.startswith("|")]
    for name in sorted(RUNBOOK_NAMES):
        validate_runbook(skill / "runbooks" / name)
        if sum(f"(runbooks/{name})" in row for row in rows) != 1:
            fail(f"{skill}/SKILL.md: the table needs exactly one row for runbooks/{name}")
    for path in [*(skill / "runbooks").iterdir(), *(skill / "shared").iterdir()]:
        for folder, name in re.findall(r"\b(runbooks|shared)/([a-z-]+\.md)", path.read_text(encoding="utf-8")):
            if name not in (RUNBOOK_NAMES if folder == "runbooks" else SHARED_NAMES):
                fail(f"{path}: names {folder}/{name}, which does not exist")
    for name in sorted(SHARED_NAMES):
        path = skill / "shared" / name
        text = path.read_bytes().decode("utf-8")
        if len(text) > MAX_RUNBOOK_CHARS:
            fail(f"{path}: shared steps must be at most {MAX_RUNBOOK_CHARS:,} characters")
        validate_numbered_steps(path, MARKDOWN.parse(text), text.splitlines())


def default_base_ref() -> str:
    if os.environ.get("GITHUB_EVENT_NAME") in ("pull_request", "pull_request_target"):
        event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
        base = event["pull_request"]["base"]["sha"]
        if not re.fullmatch(r"[0-9a-f]{40}", base):
            fail("invalid pull request base SHA")
        return base
    return "origin/main"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-ref", help="Git revision with the previous graph debt allowlist")
    args = parser.parse_args()
    catalog_path = ROOT / "catalog.yaml"
    catalog = load_yaml(catalog_path.read_text(encoding="utf-8"), catalog_path)
    skill_files = sorted(SKILLS.glob("*/SKILL.md"))
    validate_catalog(catalog, {path.relative_to(ROOT).as_posix() for path in skill_files})
    names: set[str] = set()
    packages = {}
    for path in skill_files:
        body = validate_skill(path, names)
        packages[path.parent] = skill_links(path.parent, body)
        if path.parent.name == "follow-instructions":
            validate_coordinator(path.parent, body)
    validate_graph_debt(ROOT, packages, ROOT / "scripts/catalog-graph-debt.json",
                        base_ref=args.base_ref if args.base_ref is not None else default_base_ref())
    for skill, links in packages.items():
        if not strict_graph(skill.name):
            validate_reference_routes(skill, links)

    print(f"validated {len(skill_files)} skills")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, yaml.YAMLError) as exc:
        print(exc, file=sys.stderr)
        raise SystemExit(1)

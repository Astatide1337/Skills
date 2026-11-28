"""Exercise the catalog's metadata, package budgets, and graph debt baseline."""

import io
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from scripts.validate_catalog import (
    MAX_DESCRIPTION_CHARS,
    PLAYBOOK_NAMES,
    base_debt,
    destinations,
    load_yaml,
    skill_links,
    validate_catalog,
    validate_coordinator,
    validate_description,
    validate_graph_debt,
    validate_leaf_markdown,
    validate_playbook,
    validate_reference_routes,
    validate_skill,
)

ROOT = Path(__file__).resolve().parents[2]


class CatalogWorkflowTests(unittest.TestCase):
    def test_debt_base_uses_pr_base_or_tip_before_push(self):
        path = ROOT / ".github/workflows/ci.yml"
        steps = load_yaml(path.read_text(), path)["jobs"]["checks"]["steps"]
        validate = next(step for step in steps if "scripts/validate_catalog.py" in step.get("run", ""))
        self.assertEqual(
            validate["env"]["BASE_REF"],
            "${{ github.event.pull_request.base.sha || github.event.before || github.sha }}",
        )


class DescriptionBudgetTests(unittest.TestCase):
    def test_exact_budget_is_accepted_but_overflow_is_rejected(self):
        validate_description("example", "x" * MAX_DESCRIPTION_CHARS)
        with self.assertRaisesRegex(ValueError, "at most 200 characters"):
            validate_description("example", "x" * (MAX_DESCRIPTION_CHARS + 1))

    def test_empty_or_non_string_trigger_is_rejected(self):
        for description in (None, 1, "", "   "):
            with self.subTest(description=description), self.assertRaises(ValueError):
                validate_description("example", description)

    def test_multiline_trigger_is_rejected_even_under_budget(self):
        for description in ("When reviewing\ncode.", "When reviewing\rcode.", "Review code\u2028"):
            with self.subTest(description=description), self.assertRaisesRegex(
                ValueError, "single-line trigger"
            ):
                validate_description("example", description)


class SkillMetadataTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def write_skill(self, header, body="", name="example"):
        path = self.root / name / "SKILL.md"
        path.parent.mkdir(exist_ok=True)
        path.write_text(f"---\n{header}\n---\n{body}", encoding="utf-8")
        return path

    def test_frontmatter_requires_utf8_and_yaml_mapping(self):
        for header in ("[name, description]", "", "plain"):
            with self.subTest(header=header), self.assertRaisesRegex(ValueError, "YAML mapping"):
                validate_skill(self.write_skill(header), set())
        path = self.write_skill("name: example\ndescription: Trigger")
        path.write_bytes(path.read_bytes() + b"\xff")
        with self.assertRaisesRegex(ValueError, "not UTF-8"):
            validate_skill(path, set())
        path.write_text("# No frontmatter")
        with self.assertRaisesRegex(ValueError, "missing YAML frontmatter"):
            validate_skill(path, set())

    def test_duplicate_keys_fail_at_any_mapping_depth(self):
        for duplicate in ("name: other", "metadata: {owner: first, owner: second}"):
            path = self.write_skill(f"name: example\ndescription: Trigger\n{duplicate}")
            with self.subTest(duplicate=duplicate), self.assertRaisesRegex(
                ValueError, "duplicate YAML key"
            ):
                validate_skill(path, set())
        with self.assertRaisesRegex(ValueError, "catalog.yaml:.*duplicate YAML key"):
            load_yaml("profiles: {work: [one], work: [two]}", Path("catalog.yaml"))

    def test_duplicate_literal_yaml_merge_keys_fail_even_with_distinct_members(self):
        with self.assertRaisesRegex(ValueError, "duplicate YAML key"):
            load_yaml("metadata: {<<: {first: a}, <<: {second: b}}", Path("skill.yaml"))

    def test_yaml_merge_can_override_an_inherited_value(self):
        data = load_yaml(
            "defaults: &values {owner: first, other: value}\n"
            "metadata: {<<: *values, owner: second}\n"
            "fallback: {<<: [*values, {owner: third}]}",
            Path("skill.yaml"),
        )
        self.assertEqual(data["metadata"], {"owner": "second", "other": "value"})
        self.assertEqual(data["fallback"]["owner"], "first")

    def test_exported_skill_cannot_read_frontmatter_through_an_escaping_symlink(self):
        path = self.write_skill("name: example\ndescription: Trigger")
        outside = self.root / "outside.md"
        path.rename(outside)
        path.symlink_to(outside)
        with self.assertRaisesRegex(ValueError, "outside.*package"):
            validate_skill(path, set())

    def test_name_includes_length_endpoints_and_rejects_invalid_names(self):
        for name in ("a", "a" * 64, "0-agent-9"):
            path = self.write_skill(f"name: {name}\ndescription: Trigger", name=name)
            validate_skill(path, set())
        for name in ("a" * 65, "Upper", "a_b", "a--b", "-a", "a-", "é", "xanthropicy", "my-claude"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "invalid skill name"):
                validate_skill(self.write_skill(f"name: {name}\ndescription: Trigger", name=name), set())
        for name_field in ("", "name: 42\n", "name: ''\n"):
            with self.subTest(field=name_field), self.assertRaisesRegex(ValueError, "invalid skill name"):
                validate_skill(self.write_skill(f"{name_field}description: Trigger"), set())

    def test_names_must_match_parent_and_be_unique(self):
        path = self.write_skill("name: example\ndescription: Trigger")
        names = set()
        validate_skill(path, names)
        for candidate in (path, self.write_skill("name: other\ndescription: Trigger")):
            with self.assertRaisesRegex(ValueError, "duplicate or mismatched skill name"):
                validate_skill(candidate, names)

    def test_optional_metadata_and_compatibility(self):
        base = "name: example\ndescription: Trigger\n"
        valid = f"compatibility: {'x' * 500}\nmetadata: {{owner: someone, version: '1'}}"
        validate_skill(self.write_skill(base + valid), set())
        for invalid in (
            "compatibility: 3", "compatibility: '  '", "compatibility: " + "x" * 501,
            "metadata: []", "metadata: {1: value}", "metadata: {key: 1}", "metadata: null",
        ):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, invalid.split(":")[0]):
                validate_skill(self.write_skill(base + invalid), set())

    def test_description_required_in_frontmatter(self):
        with self.assertRaisesRegex(ValueError, "description for example"):
            validate_skill(self.write_skill("name: example"), set())

    def test_body_caps_count_unicode_characters_and_lines_after_frontmatter(self):
        header = "name: example\ndescription: Trigger"
        for body in ("é" * 19_999, "x\n" * 499):
            with self.subTest(length=len(body)):
                self.assertEqual(validate_skill(self.write_skill(header, body), set()), body)
        for body in ("é" * 20_000, "x\n" * 500):
            with self.subTest(length=len(body)), self.assertRaisesRegex(ValueError, "body in"):
                validate_skill(self.write_skill(header, body), set())

    def test_pull_requests_checks_workflows_before_every_push_within_body_cap(self):
        path = Path(__file__).resolve().parents[2] / "skills/pull-requests/SKILL.md"
        body = validate_skill(path, set())
        self.assertIn(
            "Before every authorized push, inspect workflows for deployments or other "
            "actions outside the request.",
            " ".join(body.split()),
        )


class CatalogBijectionTests(unittest.TestCase):
    def test_entries_and_memberships_match_each_export(self):
        first, second = "skills/one/SKILL.md", "skills/two/SKILL.md"
        one = {"exported_path": first, "profile": "work"}
        two = {"exported_path": second, "profile": "other"}
        profiles = {"work": ["one"], "other": ["two"]}
        exported = {first, second}
        validate_catalog({"skills": [one, two], "profiles": profiles}, exported)
        for entries, declared_profiles, rule in (
            ([one, one], profiles, "duplicate catalog entry"),
            ([one], profiles, "catalog entry mismatch"),
            ([one, {**two, "exported_path": "skills/absent/SKILL.md"}], profiles, "catalog entry mismatch"),
            ([one, two], {"work": ["one", "one"], "other": ["two"]}, "duplicate profile membership"),
            ([one, two], {"work": ["one"], "other": ["one", "two"]}, "duplicate profile membership"),
            ([one, two], {"work": ["one"]}, "profile membership mismatch"),
            ([one, two], {"work": ["two"], "other": ["one"]}, "profile membership mismatch"),
            ([one, two], {**profiles, "extra": ["absent"]}, "profile membership mismatch"),
        ):
            with self.subTest(entries=entries, profiles=declared_profiles), self.assertRaisesRegex(
                ValueError, rule
            ):
                validate_catalog({"skills": entries, "profiles": declared_profiles}, exported)


class MarkdownDestinationTests(unittest.TestCase):
    def test_list_fences_ignore_examples_and_end_with_the_list_item(self):
        for markdown in (
            "- ```md\n  [example](missing.md)\n  ```\n\n[real](present.md)",
            "10. ~~~md\n    [example](missing.md)\n    ~~~\n\n[real](present.md)",
            "- ```md\n  [example](missing.md)\n- [real](present.md)",
        ):
            with self.subTest(markdown=markdown):
                self.assertEqual(list(destinations(markdown)), [("present.md", "link")])

    def test_link_label_can_continue_without_list_indentation(self):
        markdown = "- Read [the\nmanual](missing.md)"
        self.assertEqual(list(destinations(markdown)), [("missing.md", "link")])

    def test_tab_after_a_list_marker_opens_a_fence(self):
        markdown = "-\t```md\n\n\t[example](missing.md)\n\n\t```\n\n[real](present.md)"
        self.assertEqual(list(destinations(markdown)), [("present.md", "link")])

    def test_tab_after_a_nested_list_marker_opens_a_fence(self):
        markdown = "- parent\n  -\t~~~md\n    [sample](missing.md)\n    ~~~\n\n[real](present.md)"
        self.assertEqual(list(destinations(markdown)), [("present.md", "link")])

    def test_indented_code_is_ignored_including_inside_lists(self):
        markdown = "    [example](missing.md)\n\n- Item\n\n      [hidden](missing.md)\n\n[real](present.md)"
        self.assertEqual(list(destinations(markdown)), [("present.md", "link")])

    def test_reference_definitions_on_a_list_marker_or_continuation(self):
        markdown = (
            "[first] [second]\n\n"
            "- [first]: first.md\n\n"
            "10. A list item.\n\n    [second]: second.md"
        )
        self.assertEqual(list(destinations(markdown)), [("first.md", "link"), ("second.md", "link")])

    def test_image_destination_inside_link_is_extracted(self):
        self.assertCountEqual(
            destinations("[![p](missing.png)](https://x)"),
            [("missing.png", "image"), ("https://x", "link")],
        )

    def test_inline_and_reference_links_with_titles(self):
        markdown = """[inline](docs/item_(old).md "inline title")
[angle](<docs/with spaces.md#section> 'angle title')
[explicit][The Ref] [collapsed][] [shortcut]
[empty]( ) [unrecognized][undefined]

[the   ref]: docs/ref.md?view=1#heading "title"
[collapsed]:
  <docs/collapsed.md>
[shortcut]: docs/shortcut.md
[empty]: unused.md
[never referenced]: also-unused.md
"""
        self.assertEqual(list(destinations(markdown)), [
            ("docs/item_(old).md", "link"),
            ("docs/with spaces.md#section", "link"),
            ("docs/ref.md?view=1#heading", "link"),
            ("docs/collapsed.md", "link"),
            ("docs/shortcut.md", "link"),
        ])

    def test_fences_and_command_examples_are_ignored(self):
        markdown = """````markdown
[hidden](missing.md)
```
`references/hidden.md`
`````
~~~text
[ref]: missing.md
~~~
> ```
> [hidden](quoted-fence.md)
> ```
[shown](present.md) [ref] ``references/shown.md``
`read references/command.md` `references/<placeholder>.md`
`[fake](missing.md)`
"""
        self.assertEqual(list(destinations(markdown)), [
            ("present.md", "link"), ("references/shown.md", "code"),
            ("references/<placeholder>.md", "code"), ("[fake](missing.md)", "code"),
        ])

    def test_code_spans_do_not_cross_paragraphs(self):
        markdown = "A stray `\n\n[real](present.md)\n\nAnother stray `"
        self.assertEqual(list(destinations(markdown)), [("present.md", "link")])

    def test_escaped_angle_links_and_html_are_ignored(self):
        markdown = r"Read \<missing.md>, &lt;missing.md&gt;, or <br/>. See <present.md>."
        self.assertEqual(list(destinations(markdown)), [("present.md", "link")])

    def test_skill_scheme_is_kept_in_inline_and_reference_links(self):
        markdown = "[one](skill:one) [two]\n\n[two]: skill:two"
        self.assertEqual(list(destinations(markdown)), [("skill:one", "link"), ("skill:two", "link")])


class GraphDebtTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.skill = self.root / "skills/one"
        self.skill.mkdir(parents=True)
        self.outside = self.root / "skills/two/SKILL.md"
        self.outside.parent.mkdir()
        self.outside.touch()
        self.allowlist = self.root / "debt.json"
        self.stdout = self.enterContext(redirect_stdout(io.StringIO()))

    def verify_graph(self, body, allowed=(), **options):
        (self.skill / "SKILL.md").write_text(body)
        self.allowlist.write_text(json.dumps(allowed))
        validate_graph_debt(
            self.root, {self.skill: skill_links(self.skill, body)}, self.allowlist, **options
        )

    def test_baseline_allows_normalized_escape_and_chain(self):
        (self.skill / "detail.md").write_text("[next][nested]\n\n[nested]: nested.md")
        (self.skill / "nested.md").write_text("[same](#heading)")
        body = (
            "[outside](%2e%2e/two/./SKILL.md?view=raw#top) "
            "[again](../two/SKILL.md) `detail.md` [web](https://example.test/missing.md)"
            " [email](mailto:maintainer@example.test)"
        )
        self.verify_graph(body, [
            ["escape", "skills/one/SKILL.md", "skills/two/SKILL.md"],
            ["chain", "skills/one/detail.md", "skills/one/nested.md"],
        ])
        self.assertIn("one: 1 escape, 1 chain, 0 missing", self.stdout.getvalue())

    def test_only_literal_inline_code_paths_are_checked(self):
        (self.skill / "a&amp;b.md").touch()
        self.verify_graph(
            "`./a&amp;b.md` `[fake](missing.md)` `read ./missing.md` "
            "`references/<placeholder>.md` `scripts/${name}.py` `/v1/models` "
            "`./scripts/missing.py --help`\n\n~~~\n[example](missing.md)\n~~~"
        )

    def test_non_markdown_inline_paths_are_checked_from_the_source_and_package(self):
        scripts = self.skill / "scripts"
        scripts.mkdir()
        (scripts / "checkpoint.py").touch()
        (self.outside.parent / "present.py").touch()
        refs = self.skill / "references"
        refs.mkdir()
        (refs / "detail.md").write_text("Use `scripts/checkpoint.py`.")
        for body, error in (
            ("`./scripts/missing.py`", r"missing target.*scripts/missing.py"),
            ("`../two/present.py`", r"new graph debt \(escape\)"),
            ("[details](references/detail.md)", r"new graph debt \(chain\).*scripts/checkpoint.py"),
        ):
            with self.subTest(body=body), self.assertRaisesRegex(ValueError, error):
                self.verify_graph(body)

    def test_urls_require_the_file_without_query_or_fragment(self):
        target = self.skill / "missing-tool"
        for body in ("[t](./missing-tool?x=1)", "![t](./missing-tool?x=1#top)", "See <./missing-tool?x=1#top>."):
            with self.subTest(body=body):
                target.touch()
                self.verify_graph(body)
                target.unlink()
                with self.assertRaisesRegex(ValueError, r"missing target.* -> skills/one/missing-tool$"):
                    self.verify_graph(body)

    def test_inline_fragment_character_is_part_of_the_filename(self):
        (self.skill / "tool").touch()
        target = self.skill / "tool#section"
        target.touch()
        self.verify_graph("`./tool#section`")
        target.unlink()
        with self.assertRaisesRegex(ValueError, r"missing target.*tool#section"):
            self.verify_graph("`./tool#section`")

    def test_reference_reports_literal_paths_even_without_bundle_directories(self):
        detail = self.skill / "detail.md"
        for path in ("scripts/missing.py", "assets/missing.png"):
            detail.write_text(f"Read `{path}`.")
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "missing target.*" + path):
                self.verify_graph("[details](detail.md)")

    def test_dollar_sign_is_not_an_example_marker(self):
        with self.assertRaisesRegex(ValueError, r"missing target.*price\$5\.md"):
            self.verify_graph("`./price$5.md`")

    def test_inline_bundle_globs_and_placeholders_are_examples(self):
        assets = self.skill / "assets"
        assets.mkdir()
        (assets / "frame-01.png").touch()
        self.verify_graph("`./missing-tool?.png`")
        (self.skill / "missing-tool").touch()
        self.assertFalse(skill_links(self.skill, "`./missing-tool?.png`").files[self.skill / "SKILL.md"])
        detail = self.skill / "detail.md"
        for pattern in ("*.png", "icon?.png", "[ab].png", "<name>.png", "{name}.png", "frame-??.png"):
            with self.subTest(pattern=pattern):
                detail.write_text(f"Example: `assets/{pattern}`.")
                self.verify_graph("[details](detail.md)")

    def test_unlinked_resource_cannot_escape_its_package(self):
        (self.skill / "resource.py").symlink_to(self.outside)
        with self.assertRaisesRegex(ValueError, "outside.*package"):
            self.verify_graph("# Entry")

    def test_missing_nested_image_fails_even_when_outer_link_is_external(self):
        with self.assertRaisesRegex(ValueError, r"missing target.*missing.png"):
            self.verify_graph("[![p](missing.png)](https://x)")

    def test_reports_inline_only_references_and_unknown_self_and_cyclic_routes(self):
        (self.skill / "detail.md").touch()
        self.outside.write_text("Use `skill:one`.")
        body = "Use `detail.md` and `skill:missing`, `skill:one`, or `skill:two`."
        (self.skill / "SKILL.md").write_text(body)
        self.allowlist.write_text("[]")
        validate_graph_debt(self.root, {
            self.skill: skill_links(self.skill, body),
            self.outside.parent: skill_links(self.outside.parent, self.outside.read_text()),
        }, self.allowlist)
        report = self.stdout.getvalue()
        self.assertIn("no direct Markdown link: skills/one/SKILL.md -> skills/one/detail.md", report)
        self.assertIn("unknown skill route: skills/one/SKILL.md -> skill:missing", report)
        self.assertIn("self skill route: skills/one/SKILL.md -> skill:one", report)
        self.assertIn("cyclic skill route: skills/two/SKILL.md -> skill:one", report)

    def test_autolinks_report_named_routes_and_check_local_targets(self):
        self.verify_graph("Use <skill:unknown> or <skill:one> and ignore `<skill:example>`.")
        report = self.stdout.getvalue()
        self.assertIn("unknown skill route: skills/one/SKILL.md -> skill:unknown", report)
        self.assertIn("self skill route: skills/one/SKILL.md -> skill:one", report)
        self.assertNotIn("skill:example", report)
        with self.assertRaisesRegex(ValueError, r"missing target.*missing\.md"):
            self.verify_graph("Read <missing.md>.")

    def test_autolinks_inside_bracketed_text_still_count(self):
        with self.assertRaisesRegex(ValueError, r"missing target.*missing\.md"):
            self.verify_graph("[See <skill:unknown> and <missing.md>.]")
        self.assertIn("unknown skill route: skills/one/SKILL.md -> skill:unknown", self.stdout.getvalue())

    def test_angle_text_inside_a_link_label_is_not_a_destination(self):
        (self.skill / "detail.md").write_text("# Detail\n")
        self.verify_graph("Read [<missing.md>](detail.md).")  # label text, real target exists
        with self.assertRaisesRegex(ValueError, "unreachable Markdown.*detail.md"):
            validate_reference_routes(self.skill, skill_links(self.skill, "[<detail.md>](https://example.org)"))

    def test_entity_and_percent_encoded_trailing_space_both_reach_the_file_check(self):
        (self.skill / "detail.md").write_text("# Detail\n")
        for body in ("[go](<detail.md&#32;>)", "[go](<detail.md%20>)"):
            with self.subTest(body=body), self.assertRaisesRegex(ValueError, "missing target"):
                self.verify_graph(body)

    def test_new_branch_uses_pinned_baseline_when_there_is_no_previous_tip(self):
        with self.assertRaisesRegex(ValueError, "differs from the pinned initial audit baseline"):
            base_debt(self.root, self.allowlist, "0" * 40, {("chain", "a", "b")})

    def test_base_ref_rejects_growing_baseline_but_permits_removing_resolved_debt(self):
        entry = ["escape", "skills/one/SKILL.md", "skills/two/SKILL.md"]
        self.allowlist.write_text(json.dumps([entry]))
        for args in (
            ("init",), ("add", self.allowlist.name),
            ("-c", "user.name=Fixture", "-c", "user.email=fixture@example.test",
             "commit", "-m", "Initial debt"),
        ):
            subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True)
        self.verify_graph("[old](../two/SKILL.md)", [entry], base_ref="HEAD")
        self.verify_graph("# Resolved", base_ref="HEAD")

        extra = self.outside.with_name("extra.md")
        extra.touch()
        added = ["escape", "skills/one/SKILL.md", "skills/two/extra.md"]
        with self.assertRaisesRegex(ValueError, r"added graph debt fingerprint.*extra.md"):
            self.verify_graph(
                "[old](../two/SKILL.md) [new](../two/extra.md)", [entry, added], base_ref="HEAD"
            )

    def test_new_escapes_include_absolute_paths_and_symlinks(self):
        for body in (f"[absolute](<{self.outside}>)", "`../two/SKILL.md`"):
            with self.subTest(body=body), self.assertRaisesRegex(
                ValueError, r"new graph debt \(escape\): skills/one/SKILL.md -> skills/two/SKILL.md"
            ):
                self.verify_graph(body)
        (self.skill / "detail.md").touch()
        with self.assertRaisesRegex(ValueError, r"new graph debt \(escape\)"):
            self.verify_graph(f"[absolute inside package](<{self.skill / 'detail.md'}>)")
        (self.skill / "alias.md").symlink_to(self.outside)
        with self.assertRaisesRegex(ValueError, "outside.*package"):
            self.verify_graph("[alias](alias.md)")

    def test_new_chain_includes_inline_code_from_a_reference(self):
        (self.skill / "detail.md").write_text("Read `nested.md` before continuing.")
        (self.skill / "nested.md").touch()
        with self.assertRaisesRegex(ValueError, r"new graph debt \(chain\)"):
            self.verify_graph("[details](detail.md)")

    def test_missing_targets_fail_without_allowlist_exception(self):
        (self.skill / "docs").mkdir()
        for body in ("[missing](absent.md)", "[missing][ref]\n\n[ref]: absent.md",
                     "`./absent.md`", "`references/absent.md`", "`docs/absent.md`"):
            with self.subTest(body=body), self.assertRaisesRegex(ValueError, "missing target"):
                self.verify_graph(body)
        with self.assertRaisesRegex(ValueError, "invalid graph debt allowlist"):
            self.verify_graph("[missing](absent.md)", [
                ["missing", "skills/one/SKILL.md", "skills/one/absent.md"],
            ])

    def test_resolved_fingerprints_fail_until_removed(self):
        with self.assertRaisesRegex(ValueError, "stale graph debt entry"):
            self.verify_graph("# Entry", [
                ["escape", "skills/one/SKILL.md", "skills/two/SKILL.md"],
            ])
        self.verify_graph("# Entry")


class StrictRouteTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.skill = self.root / "follow-instructions"
        self.skill.mkdir()
        self.entry = self.skill / "SKILL.md"
        self.entry.touch()
        self.reference = self.skill / "worker.md"
        self.reference.touch()
        self.allowlist = self.root / "debt.json"
        self.allowlist.write_text("[]")

    def verify(self, body, **other_packages):
        packages = {self.skill: skill_links(self.skill, body)}
        for name, text in other_packages.items():
            package = self.root / name
            package.mkdir(exist_ok=True)
            (package / "SKILL.md").touch()
            packages[package] = skill_links(package, text)
        with redirect_stdout(io.StringIO()):
            validate_graph_debt(self.root, packages, self.allowlist)

    def test_only_markdown_links_make_references_direct(self):
        self.reference.write_text("# Worker\n\n[anchor](#worker) [web](https://example.org)")
        for route in ("[Worker](worker.md)", "[Worker][ref]\n\n[ref]: %77orker.md#worker"):
            self.verify(route)
        for route in ("", "`worker.md`", "![image](worker.md)", "[web](https://example.org/worker.md)"):
            with self.subTest(route=route), self.assertRaisesRegex(ValueError, "no direct Markdown link.*worker.md"):
                self.verify(route)

    def test_multi_hop_routing_and_reference_resource_routes_fail(self):
        (self.skill / "detail.md").touch()
        (self.skill / "script.py").touch()
        for route in ("[detail](detail.md)", "`script.py`", "[self](worker.md#worker)", "[directory](./)"):
            self.reference.write_text(route)
            with self.subTest(route=route), self.assertRaisesRegex(ValueError, "no local file destinations"):
                self.verify("[worker](worker.md) [detail](detail.md)")

    def test_inline_reference_paths_are_checked_and_globs_are_examples(self):
        agents = self.skill / "agents"
        agents.mkdir()
        for path in ("./SKILL.md", "agents/openai.yaml", "./guide"):
            for suffix in ("", "#section"):
                (self.skill / f"{path}{suffix}").touch()
                self.reference.write_text(f"`{path}{suffix}`")
                with self.subTest(path=path, suffix=suffix), self.assertRaisesRegex(
                    ValueError, "no local file destinations"
                ):
                    self.verify("[worker](worker.md)")
            for suffix in ("?view=1", "?view=[1]#section", "?{view}", "?.png"):
                with self.subTest(path=path, suffix=suffix):
                    self.reference.write_text(f"`{path}{suffix}`")
                    self.verify("[worker](worker.md)")

    def test_invalid_destinations_cannot_use_legacy_debt(self):
        outside = self.root / "external.md"
        outside.touch()
        self.allowlist.write_text(json.dumps([["escape", "follow-instructions/SKILL.md", "external.md"]]))
        for route in ("[escape](%2e%2e/external.md)", f"[absolute]({self.reference})"):
            with self.subTest(route=route), self.assertRaisesRegex(ValueError, "escapes its package"):
                self.verify(route)
        with self.assertRaisesRegex(ValueError, "missing target"):
            self.verify("[missing](./absent.md)")
        (self.skill / "shortcut.md").symlink_to(outside)
        with self.assertRaisesRegex(ValueError, "outside its package"):
            self.verify("[worker](worker.md) [shortcut](shortcut.md)")

    def test_strict_named_routes_reject_unknown_self_and_cycles(self):
        entry = "[worker](worker.md)"
        self.verify(f"{entry} `skill:domain`", domain="`skill:other`", other="# Other")
        for target, issue in (("absent", "unknown"), ("follow-instructions", "self")):
            with self.subTest(target=target), self.assertRaisesRegex(ValueError, f"{issue} skill route"):
                self.verify(f"{entry} `skill:{target}`")
        with self.assertRaisesRegex(ValueError, "cyclic skill route"):
            self.verify(f"{entry} `skill:domain`", domain="`skill:other`",
                        other="`skill:follow-instructions`")

    def test_leaf_has_no_local_or_named_routes(self):
        entry = "[worker](worker.md) `skill:principle-example`"
        self.verify(entry, **{"principle-example": "[web](https://example.org) [anchor](#leaf)"})
        agents = self.root / "principle-example/agents"
        agents.mkdir()
        (agents / "openai.yaml").touch()
        with self.assertRaisesRegex(ValueError, "principle must have no outgoing"):
            self.verify(entry, **{"principle-example": "[self](./SKILL.md#leaf)"})
        # Exact rule: a principle contains no inline code at all, so any path-like
        # token (decorated, globbed or bare) is rejected without guessing.
        (self.root / "principle-example/Makefile").touch()
        for token in (
            "skill:follow-instructions", "./SKILL.md", "./SKILL.md?view=1",
            "agents/openai.yaml?view=1", "./x*.md", "./SKILL.md#leaf", "./<name>.md",
            "./{name}.md", "Makefile", "Makefile?view=1", "Makefile#section", "Make*",
            "Make", "Make*z", "[M]akefile", "../absent?view", "./" + "x" * 256 + "?view",
        ):
            with self.subTest(token=token[:40]):
                with self.assertRaisesRegex(ValueError, "principle must not contain inline code") as error:
                    self.verify(entry, **{"principle-example": f"`{token}`"})
                self.assertTrue(str(error.exception).endswith(f"`{token}`"), error.exception)

    def test_leaf_markdown_rule_is_checked_on_every_token(self):
        path = Path("principle-example/SKILL.md")
        for markdown in (
            "Plain prose with [web](https://example.org/x) and [anchor](#leaf).",
            "<https://example.org/auto> keeps an external autolink.",
        ):
            with self.subTest(markdown=markdown):
                validate_leaf_markdown(path, markdown)
        for markdown, message in (
            ("Use `two words` here.", "inline code"),
            ("Use `` a ` tick `` here.", "inline code"),
            ("![`one`](https://example.org/i)", "inline code"),
            ("```md\nexample\n```", "inline code"),
            ("    indented code", "inline code"),
            ("[next](?view=1)", "outgoing routes"),
            ("![preview](?view=1)", "outgoing routes"),
            ("[here]()", "outgoing routes"),
            ("[anchor](#)", "outgoing routes"),
            ("[route](skill:other)", "outgoing routes"),
            ("<./detail.md>", "outgoing routes"),
        ):
            with self.subTest(markdown=markdown), self.assertRaisesRegex(
                ValueError, "principle must (not contain|have no) " + message
            ):
                validate_leaf_markdown(path, markdown)
        with self.assertRaisesRegex(ValueError, "principle must not contain inline code"):
            self.verify("[worker](worker.md) `skill:principle-example`",
                        **{"principle-example": "Use `two words` here."})

class ReferenceRouteTests(unittest.TestCase):
    def validate_routes(self, root):
        validate_reference_routes(root, skill_links(root, (root / "SKILL.md").read_text()))

    def test_reference_cycle_does_not_make_unrouted_files_reachable(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (root / "SKILL.md").write_text("# Skill\n")
            (root / "a.md").write_text("[b](b.md)")
            (root / "b.md").write_text("[a](a.md)")
            with self.assertRaisesRegex(ValueError, "unreachable Markdown.*a.md, b.md"):
                self.validate_routes(root)

    def test_external_or_other_skill_reference_does_not_route_local_orphan(self):
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            skill = root / "skill"
            skill.mkdir()
            (root / "detail.md").write_text("External owner")
            (skill / "detail.md").write_text("Local orphan")
            (skill / "SKILL.md").write_text(
                "[other](../detail.md) [web](https://example.invalid/detail.md)")
            with self.assertRaisesRegex(ValueError, "unreachable Markdown.*detail.md"):
                self.validate_routes(skill)


class CoordinatorShapeTests(unittest.TestCase):
    PLAYBOOK = (
        "# Example\n\n**You own the result.**\n\n"
        "1. Check the input.\n2. **Exit:** the result passes.\n\n**Reply:** Report the result.\n"
    )
    NAMES = frozenset((
        "implement.md", "investigate.md", "autonomous-run.md", "pr-delivery.md", "review.md",
        "design.md", "workflow.md", "optimize.md", "author-instructions.md",
    ))

    def setUp(self):
        self.skill = Path(self.enterContext(tempfile.TemporaryDirectory())) / "follow-instructions"
        self.playbooks = self.skill / "playbooks"
        self.playbooks.mkdir(parents=True)
        self.worker = self.skill / "worker.md"
        self.worker.touch()
        self.path = self.playbooks / "implement.md"
        for name in self.NAMES:
            (self.playbooks / name).write_text(self.PLAYBOOK)

    def test_coordinator_body_budget_and_required_files(self):
        self.assertEqual(PLAYBOOK_NAMES, self.NAMES)
        validate_coordinator(self.skill, "é" * 10_000)
        with self.assertRaisesRegex(ValueError, "at most 10,000"):
            validate_coordinator(self.skill, "é" * 10_001)
        self.worker.unlink()
        with self.assertRaisesRegex(ValueError, "requires worker.md"):
            validate_coordinator(self.skill, "")
        self.worker.touch()
        extra = self.playbooks / "parallel.md"
        self.path.rename(extra)
        with self.assertRaisesRegex(ValueError, "playbooks must be exactly"):
            validate_coordinator(self.skill, "")
        self.path.write_text(self.PLAYBOOK)
        with self.assertRaisesRegex(ValueError, "playbooks must be exactly"):
            validate_coordinator(self.skill, "")
        extra.unlink()
        self.path.unlink()
        with self.assertRaisesRegex(ValueError, "playbooks must be exactly"):
            validate_coordinator(self.skill, "")

    def test_playbook_budget_counts_whole_utf8_document(self):
        body = self.PLAYBOOK.rstrip("\n") + "é" * (2_401 - len(self.PLAYBOOK))
        self.assertEqual(len(body), 2_400)
        self.path.write_text(body)
        validate_playbook(self.path)
        self.path.write_text(body + "\n")
        with self.assertRaisesRegex(ValueError, "at most 2,400"):
            validate_playbook(self.path)

    def test_playbook_shape_uses_markdown_structure(self):
        for old, new, message in (
            ("# Example", "## Wrong level", "one title"),
            ("# Example", "# One\n\n# Two", "one title"),
            ("1. Check the input.", "1. # Hidden title", "one title"),
            ("1. Check the input.", "1. > Hidden title\n   > ===", "one title"),
            ("**You own the result.**", "You own the result.", "bold opening"),
            ("**You own the result.**", "**You own this.** **And this.**", "bold opening"),
            ("**You own the result.**", "**You own this. Check the result.**", "bold opening"),
            ("**You own the result.**", "**_Check the inputs._ Record the result.**", "bold opening"),
            ("**You own the result.**", "**Check the inputs? 2 checks remain.**", "bold opening"),
            ("**You own the result.**", "**Check the inputs.<br>Record the result.**", "bold opening"),
            ("**You own the result.**", "**Check the inputs.\nRecord the result.**", "bold opening"),
            ("**You own the result.**", "**Check the\ninputs.**", "bold opening"),
            ("**You own the result.**", "**Check the inputs. <em>Record</em> the result.**", "bold opening"),
            ("**You own the result.**", "**You own *the result.***", "bold opening"),
            ("**You own the result.**", "**You own " + "x" * 150 + " result.**", "bold opening"),
            ("1. Check", "2. Check", "numbered steps"),
            ("2. **Exit", "3. **Exit", "numbered steps"),
            ("2. **Exit:** the result passes.", "2.", "numbered steps"),
            ("**Exit:**", "`**Exit:**`", "inside a step"),
            ("**Exit:**", "Exit:", "inside a step"),
            ("1. Check the input.", "1. **Exit:** Check the input.", "inside a step"),
            ("2. **Exit:**", "2. Check output.\n\n**Exit:**", "one title"),
            ("**Reply:**", "Reply:", "final nonblank line"),
            ("**Reply:** Report the result.", "**Reply:** one\n**Reply:** two", "final nonblank line"),
            ("**Reply:** Report the result.", "**Reply:** Report.\nExtra text.", "final nonblank line"),
            ("**Reply:** Report the result.",
             "**Reply:** Report the result.\n\n[ref]: https://example.org", "final nonblank line"),
        ):
            with self.subTest(new=new), self.assertRaisesRegex(ValueError, message):
                self.path.write_text(self.PLAYBOOK.replace(old, new))
                validate_playbook(self.path)

    def test_playbook_allows_dotted_tokens_and_trailing_blank_lines(self):
        for opening in ("You own version 1.2 of the result.", "You own the U.S. release."):
            with self.subTest(opening=opening):
                self.path.write_text(self.PLAYBOOK.replace("You own the result.", opening) + "\n \t\n")
                validate_playbook(self.path)


class LeafMetadataTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def write_skill(self, *, name="principle-fixture", size=120,
                    flag="disable-model-invocation: true\n",
                    metadata="policy: {allow_implicit_invocation: false}\n"):
        package = self.root / name
        entry = package / "SKILL.md"
        agent = package / "agents/openai.yaml"
        agent.parent.mkdir(parents=True, exist_ok=True)
        agent.write_text(metadata)
        entry.write_text(f"---\nname: {name}\ndescription: Trigger\n{flag}---\n" + "é" * size)
        return entry, agent

    def test_leaf_body_size_and_exact_paths(self):
        for size in (120, 1_120):
            entry, _ = self.write_skill(size=size)
            validate_skill(entry, set())
        for size in (119, 1_121):
            entry, _ = self.write_skill(size=size)
            with self.subTest(size=size), self.assertRaisesRegex(ValueError, "120–1,120"):
                validate_skill(entry, set())
        entry, agent = self.write_skill()
        (entry.parent / "extra.md").touch()
        with self.assertRaisesRegex(ValueError, "exactly SKILL.md and agents/openai.yaml"):
            validate_skill(entry, set())
        (entry.parent / "extra.md").unlink()
        agent.unlink()
        with self.assertRaisesRegex(ValueError, "exactly SKILL.md and agents/openai.yaml"):
            validate_skill(entry, set())

    def test_leaf_flags_are_explicit_booleans(self):
        for flag in ("", "disable-model-invocation: false\n", "disable-model-invocation: yes\n",
                     "disable-model-invocation: 'true'\n", "disable-model-invocation: 1\n"):
            entry, _ = self.write_skill(flag=flag)
            with self.subTest(flag=flag), self.assertRaisesRegex(ValueError, "disable-model-invocation"):
                validate_skill(entry, set())
        for metadata in ("{}", "policy: null", "policy: {allow_implicit_invocation: true}",
                         "policy: {allow_implicit_invocation: 'false'}",
                         "policy: {allow_implicit_invocation: 0}",
                         "policy: {allow_implicit_invocation: no}"):
            entry, _ = self.write_skill(metadata=metadata)
            with self.subTest(metadata=metadata), self.assertRaisesRegex(ValueError, "allow_implicit_invocation"):
                validate_skill(entry, set())

    def test_other_skills_leave_automatic_selection_enabled(self):
        entry, agent = self.write_skill(name="domain", flag="", metadata="{}")
        validate_skill(entry, set())
        self.write_skill(name="domain", flag="disable-model-invocation: false\n",
                         metadata="policy: {allow_implicit_invocation: true}")
        validate_skill(entry, set())
        agent.write_text("policy: {allow_implicit_invocation: false}")
        with self.assertRaisesRegex(ValueError, "allow_implicit_invocation must be true"):
            validate_skill(entry, set())
        self.write_skill(name="domain", metadata="{}")
        with self.assertRaisesRegex(ValueError, "disable-model-invocation must be false"):
            validate_skill(entry, set())

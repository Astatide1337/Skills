import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "global-instructions/hooks"))
from evals.delivery import EXPECTED, grade
import desktop_checks as desktop
import agent_gates


class Delivery(unittest.TestCase):
    def test_alternate_order_and_seeded_errors(self):
        alternative = dict(reversed(list(EXPECTED.items())))
        self.assertEqual(grade(alternative), [])
        self.assertEqual(grade([]), ["format"])
        self.assertEqual(grade(dict(EXPECTED, unverified=True)), ["unverified"])
        for key, value in dict(copy="Apply now!", ui=[[16, 0, 164, 48], [188, 0, 164, 48]],
                               api=[403, 401, 404, 201], inference="B",
                               architecture=["green", "blue"], ci=[1, 0, 0, 0]).items():
            omitted = EXPECTED.copy()
            del omitted[key]
            self.assertEqual(grade(omitted), [key])
            self.assertEqual(grade(dict(EXPECTED, **{key: value})), [key])

    def test_checkout_scope_and_priority(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(desktop.os, "uname") as uname:
            uname.return_value.nodename = "lestatide"
            base = Path(tmp).resolve()
            with patch.object(desktop, "DESKTOP", base):
                project = base / "faceless"
                project.mkdir()
                self.assertIn("npm test", agent_gates.verify_command(project))
                self.assertIsNone(desktop.fallback(project / "faceless"))
                self.assertIsNone(desktop.fallback(base / "other"))
                link = base / "chalk"
                link.symlink_to(project)
                self.assertIsNone(desktop.fallback(link))
                (project / "package.json").write_text(json.dumps({"scripts": {"verify": "run"}}))
                self.assertEqual(agent_gates.verify_command(project), ["npm", "run", "verify"])
                uname.return_value.nodename = "other"
                self.assertIsNone(desktop.fallback(project))

    def test_static_boundaries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            readme = root / "README.md"
            readme.write_text("[missing](no.md)")
            with self.assertRaises(ValueError):
                desktop.static_checks(root, "Fleet")
            readme.write_text("")
            with self.assertRaises(ValueError):
                desktop.static_checks(root, "personalAPI")
            readme.write_text("# Sample")
            self.assertIn("1 documents", desktop.static_checks(root, "personalAPI"))
            for file in ["main.py", "export.py"]:
                (root / file).write_text("raise Exception")
            self.assertIn("syntax only", desktop.static_checks(root, "Gitlab"))
            (root / "main.py").write_text("x =")
            with self.assertRaises(SyntaxError):
                desktop.static_checks(root, "Gitlab")

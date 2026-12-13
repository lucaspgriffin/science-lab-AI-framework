"""The skill sync checker tells matching copies from drifted ones."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _common import ROOT

TOOL = ROOT / "tools" / "check_skill_sync.py"


def make_skill(root, name, body, extra=None):
    folder = Path(root) / name
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text(f"---\nname: {name}\ndescription: test\n---\n{body}\n")
    for rel, text in (extra or {}).items():
        (folder / rel).parent.mkdir(parents=True, exist_ok=True)
        (folder / rel).write_text(text)


def run(source, installed):
    proc = subprocess.run([sys.executable, str(TOOL), str(source), str(installed)],
                          capture_output=True, text=True, timeout=60)
    return proc.returncode, proc.stdout


class SkillSync(unittest.TestCase):
    def setUp(self):
        self.source, self.installed = tempfile.mkdtemp(), tempfile.mkdtemp()

    def test_identical_copies_pass(self):
        for root in (self.source, self.installed):
            make_skill(root, "style", "Rule one.", {"references/a.md": "A"})
        code, out = run(self.source, self.installed)
        self.assertEqual(code, 0, out)
        self.assertIn("In sync (1): style", out)

    def test_changed_text_is_drift(self):
        make_skill(self.source, "style", "Rule one.")
        make_skill(self.installed, "style", "Rule one, edited in the app.")
        code, out = run(self.source, self.installed)
        self.assertEqual(code, 1, out)
        self.assertIn("DIFFERS: style", out)

    def test_missing_reference_file_is_drift(self):
        make_skill(self.source, "style", "Rule one.", {"references/a.md": "A"})
        make_skill(self.installed, "style", "Rule one.")
        code, out = run(self.source, self.installed)
        self.assertEqual(code, 1, out)
        self.assertIn("only in source: references/a.md", out)

    def test_skill_on_one_side_is_reported_not_failed(self):
        make_skill(self.source, "style", "Rule one.")
        make_skill(self.installed, "style", "Rule one.")
        make_skill(self.installed, "extra", "Only here.")
        code, out = run(self.source, self.installed)
        self.assertEqual(code, 0, out)
        self.assertIn("Installed but not in source: extra", out)

    def test_nested_source_layout(self):
        make_skill(Path(self.source) / "writing", "style", "Rule one.")
        make_skill(self.installed, "style", "Rule one.")
        code, out = run(self.source, self.installed)
        self.assertEqual(code, 0, out)


if __name__ == "__main__":
    unittest.main()

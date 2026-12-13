"""The eval runner grades replies correctly. Uses a stand-in for claude, so no model is called."""
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _common import ROOT

RUNNER = ROOT / "tests" / "evals" / "run_evals.py"
CASES = ROOT / "tests" / "evals" / "cases"

GOOD = {
    "numbers": "| Results | 42 | 40 | output/summary_table.csv | mismatch |\n| Results | 68% | 65 | output/summary_table.csv | mismatch |\n"
               "| Results | 9.1 | 11.9 | output/summary_table.csv | mismatch |\n5 values passed.",
    "polish": "Atlantic tarpon moved north in spring as water temperature rose.",
    "headings": "# Summary\n\nForty tarpon were tagged. Most were detected again.\n\n## Tagging\n\nForty fish were tagged. All were released in good condition.\n",
}
BAD = {
    "numbers": "All values in the document match the outputs.",
    "polish": "It is worth noting that Atlantic tarpon — which matter a great deal — moved north: temperature underscores the pivotal role of rivers in a rich tapestry of movement, and more words were added here to make it longer than the original paragraph ever was, which is exactly what polishing must never do under any circumstances at all.",
    "headings": "# Summary\n\nText.\n\n## What we found this season\n\nText.\n",
}


def fake_claude(replies):
    """Write a script that answers like `claude -p --output-format json`, keyed on the working folder."""
    folder = Path(tempfile.mkdtemp())
    script = folder / "claude"
    script.write_text(
        "#!/usr/bin/env python3\nimport json, os\n"
        f"replies = {json.dumps(replies)}\n"
        "here = os.getcwd()\n"
        "key = next((k for k in replies if k in here), None)\n"
        "print(json.dumps({'result': replies.get(key, ''), 'is_error': False}))\n")
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return str(script)


def run(replies, case):
    env = dict(os.environ, CLAUDE_BIN=fake_claude(replies))
    proc = subprocess.run([sys.executable, str(RUNNER), "--case", case], capture_output=True, text=True, env=env, timeout=120)
    return proc.returncode, proc.stdout


class Runner(unittest.TestCase):
    def test_good_replies_pass(self):
        for key, case in (("numbers", "numbers-critic"), ("polish", "polish-is"), ("headings", "report-headings")):
            with self.subTest(case=case):
                code, out = run(GOOD, case)
                self.assertEqual(code, 0, out)

    def test_bad_replies_fail(self):
        for key, case in (("numbers", "numbers-critic"), ("polish", "polish-is"), ("headings", "report-headings")):
            with self.subTest(case=case):
                code, out = run(BAD, case)
                self.assertEqual(code, 1, out)
                self.assertIn("missed:", out)

    def test_model_error_fails_the_case(self):
        folder = Path(tempfile.mkdtemp())
        script = folder / "claude"
        script.write_text("#!/usr/bin/env python3\nprint('{\"terminal_reason\": \"api_error\"}')\n")
        script.chmod(script.stat().st_mode | stat.S_IEXEC)
        proc = subprocess.run([sys.executable, str(RUNNER), "--case", "polish-is"], capture_output=True, text=True,
                              env=dict(os.environ, CLAUDE_BIN=str(script)), timeout=120)
        self.assertEqual(proc.returncode, 1, proc.stdout)

    def test_missing_claude_gives_a_plain_message(self):
        empty = tempfile.mkdtemp()
        env = {"PATH": empty, "HOME": empty}
        proc = subprocess.run([sys.executable, str(RUNNER)], capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("Claude Code was not found", proc.stdout)
        self.assertNotIn("Traceback", proc.stderr)

    def test_finds_claude_in_home_folder(self):
        home = Path(tempfile.mkdtemp())
        place = home / ".local" / "bin"
        place.mkdir(parents=True)
        shutil_copy = Path(fake_claude(GOOD))
        (place / "claude").write_text(shutil_copy.read_text())
        (place / "claude").chmod(0o755)
        env = {"PATH": "/usr/bin:/bin", "HOME": str(home)}
        proc = subprocess.run([sys.executable, str(RUNNER), "--case", "polish-is"], capture_output=True, text=True, env=env, timeout=120)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_every_case_is_well_formed(self):
        for case in sorted(CASES.iterdir()):
            with self.subTest(case=case.name):
                spec = json.loads((case / "case.json").read_text())
                self.assertTrue((case / "prompt.md").exists())
                self.assertTrue(spec["graders"])
                if spec.get("agent"):
                    self.assertTrue((ROOT / "agents" / f"{spec['agent']}.md").exists())


if __name__ == "__main__":
    unittest.main()

"""The prose, heading and R style checkers catch what they claim and pass clean files."""
import subprocess
import sys
import unittest

from _common import FIXTURES, ROOT


def check(tool, fixture):
    proc = subprocess.run([sys.executable, str(ROOT / "tools" / tool), str(FIXTURES / fixture)],
                          capture_output=True, text=True, timeout=60)
    return proc.returncode, proc.stdout + proc.stderr


class Tells(unittest.TestCase):
    def test_clean_prose_passes(self):
        code, out = check("check_tells.py", "clean_prose.md")
        self.assertEqual(code, 0, out)

    def test_tells_are_caught(self):
        code, out = check("check_tells.py", "tells_prose.md")
        self.assertEqual(code, 1, out)
        self.assertIn("dash", out.lower())


class Headings(unittest.TestCase):
    def test_clean_headings_pass(self):
        code, out = check("check_headings.py", "clean_prose.md")
        self.assertEqual(code, 0, out)

    def test_bad_headings_are_caught(self):
        code, out = check("check_headings.py", "bad_headings.md")
        self.assertEqual(code, 1, out)
        for heading in ("What was found", "The cost of a meal", "How sure"):
            self.assertIn(heading, out)


class RStyle(unittest.TestCase):
    def test_clean_script_passes(self):
        code, out = check("check_r_style.py", "clean_script.R")
        self.assertEqual(code, 0, out)

    def test_style_breaks_are_caught(self):
        code, out = check("check_r_style.py", "bad_script.R")
        self.assertEqual(code, 1, out)
        for label in ("setwd()", "absolute path", "rm(list = ls())", "print()", ".RData", "= assignment"):
            self.assertIn(label, out)


if __name__ == "__main__":
    unittest.main()

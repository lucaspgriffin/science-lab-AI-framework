"""The project health check reads git state, conventions and style hits correctly."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _common import ROOT

TOOL = ROOT / "tools" / "check_projects.py"
GIT = ["git", "-c", "user.name=test", "-c", "user.email=test@example.org", "-c", "init.defaultBranch=main"]


def git(folder, *args):
    subprocess.run([*GIT, "-C", str(folder), *args], check=True, capture_output=True)


def make_project(root, name, files, commit=True):
    folder = Path(root) / name
    folder.mkdir()
    for rel, text in files.items():
        (folder / rel).parent.mkdir(parents=True, exist_ok=True)
        (folder / rel).write_text(text)
    if commit:
        git(folder, "init", "-q")
        git(folder, "add", "-A")
        git(folder, "commit", "-q", "-m", "first")
    return folder


def run(root, *args):
    proc = subprocess.run([sys.executable, str(TOOL), str(root), *args], capture_output=True, text=True, timeout=120)
    return proc.returncode, proc.stdout


def by_name(root, *args):
    _, out = run(root, "--json", *args)
    return {p["name"]: p for p in json.loads(out)}


class ProjectHealth(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()

    def test_folder_outside_git_is_exposed(self):
        make_project(self.root, "loose", {"notes.txt": "x"}, commit=False)
        self.assertEqual(by_name(self.root)["loose"]["backup_problem"], "not under git")

    def test_repo_without_remote_is_exposed(self):
        make_project(self.root, "local", {"README.md": "# x"})
        self.assertEqual(by_name(self.root)["local"]["backup_problem"], "no remote")

    def test_pushed_repo_is_safe_and_unpushed_is_not(self):
        bare = Path(tempfile.mkdtemp()) / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
        folder = make_project(self.root, "tracked", {"README.md": "# x"})
        git(folder, "remote", "add", "origin", str(bare))
        git(folder, "push", "-q", "-u", "origin", "main")
        self.assertIsNone(by_name(self.root)["tracked"]["backup_problem"])
        (folder / "new.txt").write_text("y")
        git(folder, "add", "-A")
        git(folder, "commit", "-q", "-m", "second")
        self.assertEqual(by_name(self.root)["tracked"]["backup_problem"], "1 unpushed commit")

    def test_conventions(self):
        make_project(self.root, "full", {"README.md": "# x", "full.Rproj": "", "data/raw/MANIFEST.md": "m",
                                         "scripts/11_checks.R": "x <- 1\n"})
        make_project(self.root, "bare", {"data/raw/fish.csv": "a\n"})
        found = by_name(self.root)
        self.assertTrue(all(found["full"][k] for k in ("readme", "rproj", "manifest", "checks_script")))
        self.assertTrue(found["bare"]["raw_data"])
        self.assertFalse(found["bare"]["manifest"] or found["bare"]["readme"])

    def test_style_hits_split_by_rule_date(self):
        make_project(self.root, "code", {"scripts/01_old.R": 'setwd("x")\n', "scripts/02_clean.R": "x <- 1\n"})
        new = by_name(self.root, "--rule-date", "2000-01-01")["code"]
        old = by_name(self.root, "--rule-date", "2037-01-01")["code"]
        self.assertEqual([i["file"] for i in new["new"]], ["scripts/01_old.R"])
        self.assertEqual(new["backlog"], {})
        self.assertEqual(old["new"], [])
        self.assertEqual(old["backlog"], {"setwd()": 1})

    def test_uncommitted_edits_are_marked(self):
        folder = make_project(self.root, "code", {"scripts/a.R": "x <- 1\n"})
        (folder / "scripts" / "a.R").write_text('setwd("x")\n')
        item = by_name(self.root, "--rule-date", "2037-01-01")["code"]["new"][0]
        self.assertTrue(item["uncommitted"])

    def test_archived_code_is_skipped(self):
        make_project(self.root, "code", {"archive/old.R": 'setwd("x")\n', "scripts/a.R": "x <- 1\n"})
        self.assertEqual(by_name(self.root)["code"]["r_files"], 1)

    def test_report_and_strict(self):
        make_project(self.root, "loose", {"a.R": "x <- 1\n"}, commit=False)
        code, out = run(self.root)
        self.assertEqual(code, 0)
        for heading in ("# Project health", "## Backup", "## Active projects", "## New style hits"):
            self.assertIn(heading, out)
        self.assertIn("| loose | not under git |", out)
        self.assertEqual(run(self.root, "--strict")[0], 1)

    def test_projects_are_never_changed(self):
        folder = make_project(self.root, "code", {"scripts/a.R": 'setwd("x")\n'})
        before = sorted((str(p), p.stat().st_mtime_ns) for p in folder.rglob("*") if ".git" not in p.parts)
        run(self.root)
        after = sorted((str(p), p.stat().st_mtime_ns) for p in folder.rglob("*") if ".git" not in p.parts)
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()

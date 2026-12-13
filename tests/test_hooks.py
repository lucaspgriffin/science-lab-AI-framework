"""The hooks do what CLAUDE.md says they do, on real payloads."""
import json
import re
import tempfile
import unittest
from pathlib import Path

from _common import ROOT, read, run_hook


def bash(command):
    return {"tool_name": "Bash", "tool_input": {"command": command}}


def decision(result):
    return ((result or {}).get("hookSpecificOutput") or {}).get("permissionDecision")


def context(result):
    return ((result or {}).get("hookSpecificOutput") or {}).get("additionalContext", "")


class GuardGit(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()

    def test_blocks_attribution_in_commit(self):
        for message in ("Co-Authored-By: Claude <noreply@anthropic.com>", "Generated with [Claude Code]"):
            with self.subTest(message=message):
                _, out, _ = run_hook("hooks/guard-git.sh", bash(f'git commit -m "Fix join\n\n{message}"'), self.home)
                self.assertEqual(decision(out), "deny")

    def test_blocks_attribution_in_pull_request(self):
        _, out, _ = run_hook("hooks/guard-git.sh",
                             bash('gh pr create --title x --body "Co-Authored-By: Claude"'), self.home)
        self.assertEqual(decision(out), "deny")

    def test_blocks_push_to_upstream(self):
        _, out, _ = run_hook("hooks/guard-git.sh", bash("git push upstream main"), self.home)
        self.assertEqual(decision(out), "deny")

    def test_allows_ordinary_git(self):
        for command in ('git commit -m "Refit the residency model"', "git push origin main",
                        "git fetch upstream", "git status"):
            with self.subTest(command=command):
                code, out, _ = run_hook("hooks/guard-git.sh", bash(command), self.home)
                self.assertEqual(code, 0)
                self.assertIsNone(decision(out))

    def test_ignores_other_tools(self):
        code, out, _ = run_hook("hooks/guard-git.sh", {"tool_name": "Read", "tool_input": {}}, self.home)
        self.assertEqual((code, out), (0, None))


class InjectConventions(unittest.TestCase):
    CASES = [
        ("polish this paragraph of the discussion", ["conventions/voice.md"]),
        ("draft the abstract for the manuscript", ["conventions/voice.md", "conventions/manuscript-format.md"]),
        ("reply to the reviewer comments", ["conventions/reply-format.md"]),
        ("fix the ggplot figure", ["conventions/figure-format.md", "conventions/code-format.md"]),
        ("verify the citations in the reference list", ["conventions/research.md"]),
        ("estimate detection efficiency for the receiver array",
         ["agents/acoustic-telemetry-specialist.md", "agents/quantitative-scientist.md"]),
        ("fit a MixSIAR model to the stable isotope data",
         ["agents/stable-isotope-and-trophic-ecology-specialist.md"]),
        ("write a memo for the funder", ["conventions/deliverables.md"]),
    ]

    def setUp(self):
        self.home = tempfile.mkdtemp()

    def test_routes_prompts(self):
        for prompt, expected in self.CASES:
            with self.subTest(prompt=prompt):
                code, out, err = run_hook("hooks/inject-conventions.sh", {"prompt": prompt}, self.home)
                self.assertEqual(code, 0, err)
                text = context(out)
                for name in expected:
                    self.assertIn(name, text)

    def test_named_files_exist(self):
        for prompt, _ in self.CASES:
            _, out, _ = run_hook("hooks/inject-conventions.sh", {"prompt": prompt}, self.home)
            for ref in set(re.findall(r"((?:conventions|agents|knowledge_base)/[\w./-]+\.md)", context(out))):
                with self.subTest(prompt=prompt, path=ref):
                    self.assertTrue((ROOT / ref).exists())

    def test_quiet_on_small_talk(self):
        code, out, _ = run_hook("hooks/inject-conventions.sh", {"prompt": "thanks, see you tomorrow"}, self.home)
        self.assertEqual(code, 0)
        self.assertNotIn("conventions/voice.md", context(out))


class SessionContext(unittest.TestCase):
    def test_silent_without_private_folder(self):
        code, out, _ = run_hook("hooks/session-context.sh", {}, tempfile.mkdtemp())
        self.assertEqual((code, out), (0, None))

    def test_loads_private_files(self):
        home = Path(tempfile.mkdtemp())
        folder = home / ".claude" / "griffin-lab"
        folder.mkdir(parents=True)
        (folder / "projects.md").write_text("Roster line for the test.")
        _, out, _ = run_hook("hooks/session-context.sh", {}, home)
        self.assertIn("Roster line for the test.", context(out))


class Settings(unittest.TestCase):
    def setUp(self):
        self.settings = json.loads(read(ROOT / "hooks" / "example-settings.json"))

    def commands(self):
        for groups in self.settings["hooks"].values():
            for group in groups:
                for hook in group["hooks"]:
                    yield hook["command"]

    def test_every_registered_hook_exists(self):
        for command in self.commands():
            name = re.search(r"([\w-]+\.(?:sh|py))", command).group(1)
            with self.subTest(hook=name):
                self.assertTrue((ROOT / "hooks" / name).exists() or (ROOT / "tools" / name).exists())

    def test_installer_links_every_registered_hook(self):
        installer = read(ROOT / "hooks" / "install.sh")
        for command in self.commands():
            match = re.search(r"\.claude/hooks/([\w-]+\.sh)", command)
            if match:
                with self.subTest(hook=match.group(1)):
                    self.assertIn(match.group(1), installer)

    def test_no_attribution(self):
        self.assertEqual(self.settings.get("attribution"), {"commit": "", "pr": ""})


if __name__ == "__main__":
    unittest.main()

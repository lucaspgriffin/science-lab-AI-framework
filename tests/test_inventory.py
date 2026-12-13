"""Skills and agents are well formed, uniquely named, and match what CLAUDE.md lists."""
import re
import unittest

from _common import ROOT, agent_files, frontmatter, read, skill_files

MAX_AGENT_LINES = 220      # agents/README.md asks for under 200; a little slack for frontmatter
MAX_DESCRIPTION = 1024     # the limit the skill format sets on a description
READ_ONLY_AGENTS = {"manuscript-critic", "numbers-critic", "review-adjudicator"}


class Skills(unittest.TestCase):
    def test_frontmatter(self):
        for path in skill_files():
            with self.subTest(skill=str(path.relative_to(ROOT))):
                fields = frontmatter(path)
                self.assertIsNotNone(fields, "no YAML frontmatter")
                self.assertEqual(fields.get("name"), path.parent.name, "name must match its folder")
                self.assertTrue(fields.get("description"), "description is empty")
                self.assertLessEqual(len(fields["description"]), MAX_DESCRIPTION, "description too long")

    def test_names_are_unique(self):
        names = [frontmatter(p)["name"] for p in skill_files()]
        self.assertEqual(len(names), len(set(names)))

    def test_claude_md_lists_every_skill(self):
        listed = set(re.findall(r"`(skills/(?:simple|workflows)/[\w-]+/SKILL\.md)`", read(ROOT / "CLAUDE.md")))
        present = {str(p.relative_to(ROOT)) for p in skill_files()}
        self.assertEqual(listed - present, set(), "CLAUDE.md lists skills that do not exist")
        self.assertEqual(present - listed, set(), "skills missing from the CLAUDE.md routing table")


class Agents(unittest.TestCase):
    def test_frontmatter(self):
        for path in agent_files():
            with self.subTest(agent=path.name):
                fields = frontmatter(path)
                self.assertIsNotNone(fields, "no YAML frontmatter")
                self.assertEqual(fields.get("name"), path.stem, "name must match the file name")
                self.assertTrue(fields.get("description"), "description is empty")

    def test_length(self):
        for path in agent_files():
            with self.subTest(agent=path.name):
                self.assertLessEqual(len(read(path).splitlines()), MAX_AGENT_LINES)

    def test_claude_md_lists_every_agent(self):
        listed = set(re.findall(r"`(agents/[\w-]+\.md)`", read(ROOT / "CLAUDE.md")))
        listed = {a for a in listed if not a.split("/")[1].startswith("_")}
        present = {str(p.relative_to(ROOT)) for p in agent_files()}
        self.assertEqual(listed - present, set(), "CLAUDE.md lists agents that do not exist")
        self.assertEqual(present - listed, set(), "agents missing from the CLAUDE.md roster")

    def test_critics_cannot_edit(self):
        """An agent that judges work must not be able to change it."""
        for path in agent_files():
            fields = frontmatter(path) or {}
            if not (path.stem.endswith("-critic") or path.stem == "review-adjudicator"):
                continue
            with self.subTest(agent=path.name):
                tools = {t.strip() for t in fields.get("tools", "").split(",") if t.strip()}
                self.assertTrue(tools, "a critic must declare an explicit tools list")
                self.assertFalse(tools & {"Write", "Edit", "Bash", "NotebookEdit"},
                                 "a critic must be read-only")


    def test_review_agents_exist(self):
        present = {p.stem for p in agent_files()}
        self.assertEqual(READ_ONLY_AGENTS - present, set(), "a read-only review agent is missing")


class Routing(unittest.TestCase):
    def test_hook_points_at_existing_files(self):
        text = read(ROOT / "hooks" / "inject-conventions.sh")
        for ref in set(re.findall(r"\"((?:conventions|agents|knowledge_base|skills)/[\w./-]+\.md)\"", text)):
            with self.subTest(path=ref):
                self.assertTrue((ROOT / ref).exists(), "inject-conventions.sh names a missing file")


if __name__ == "__main__":
    unittest.main()

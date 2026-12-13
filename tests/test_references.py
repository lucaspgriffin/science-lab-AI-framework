"""Every framework path named in a framework file must exist.

A skill that tells the model to load a file that is not there fails silently: the
model carries on without the convention. This test finds those references.
"""
import re
import unittest

from _common import ROOT, TOP_FOLDERS, read

PATH = re.compile(r"`((?:%s)/[A-Za-z0-9_./\-]+?\.(?:md|py|sh|js|json|html))`" % "|".join(TOP_FOLDERS))
# Paths written as patterns or as examples of what an adopter might create.
PLACEHOLDER = re.compile(r"[<>*]|/_topic\.template/|example|your-|<agent>|<role>")

# Files the framework names but nobody has written yet. Each entry is a decision
# waiting for the lab: write the file, or remove the reference. Keep this list short.
KNOWN_GAPS = {
    "conventions/topic-format.md": "science-writer and topic-writing expect a format file for syntheses and briefs",
    "conventions/topic-format.template.md": "same file, template form",
    "conventions/supporting/sentence-patterns.md": "optional in topic-writing, marked 'if available'",
}


def scanned_files():
    files = [ROOT / "CLAUDE.md"]
    for folder in ("conventions", "agents", "skills", "hooks", "tools", "setup"):
        files += sorted((ROOT / folder).rglob("*.md"))
    files.append(ROOT / "knowledge_base" / "SKILL.md")
    return [f for f in files if f.exists()]


def broken_references():
    broken = []
    for path in scanned_files():
        # READMEs and templates teach by example and name files an adopter would create.
        if path.name == "README.md" or path.name.endswith(".template.md"):
            continue
        for number, line in enumerate(read(path).splitlines(), 1):
            for ref in PATH.findall(line):
                if PLACEHOLDER.search(ref) or ref in KNOWN_GAPS:
                    continue
                if not (ROOT / ref).exists():
                    broken.append((str(path.relative_to(ROOT)), number, ref))
    return broken


def stale_template_references():
    """A file that points at X.template.md when the lab has already written X.md."""
    stale = []
    for path in scanned_files():
        rel = str(path.relative_to(ROOT))
        if rel.startswith(("setup/", "conventions/README")) or path.name.endswith(".template.md"):
            continue
        for number, line in enumerate(read(path).splitlines(), 1):
            for ref in PATH.findall(line):
                if not ref.endswith(".template.md") or "falls back" in line or "or template" in line:
                    continue
                populated = ROOT / ref.replace(".template.md", ".md")
                if populated.exists():
                    stale.append((rel, number, ref))
    return stale


class References(unittest.TestCase):
    def test_referenced_files_exist(self):
        broken = broken_references()
        report = "\n".join(f"  {f}:{n} names {r}" for f, n, r in broken)
        self.assertFalse(broken, f"{len(broken)} references to files that do not exist:\n{report}")

    def test_known_gaps_are_still_gaps(self):
        closed = [ref for ref in KNOWN_GAPS if (ROOT / ref).exists()]
        self.assertFalse(closed, f"These files now exist; remove them from KNOWN_GAPS: {closed}")

    def test_populated_conventions_are_loaded(self):
        stale = stale_template_references()
        report = "\n".join(f"  {f}:{n} loads {r}" for f, n, r in stale)
        self.assertFalse(stale, f"{len(stale)} places load a template although the lab file exists:\n{report}")


if __name__ == "__main__":
    unittest.main()

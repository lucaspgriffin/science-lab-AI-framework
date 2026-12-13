#!/usr/bin/env python3
"""Report skills that differ between two places they are kept.

The lab's skills live in more than one place: the claude_skills repository, the
copies Claude Code loads from ~/.claude/skills, and the copies saved in the Claude
apps. Edits made in one place do not reach the others, so the copies drift. This
tool compares two folders of skills and says which skills match, which differ, and
which exist on one side only.

Usage:
  check_skill_sync.py SOURCE INSTALLED     Compare two folders. Exit 1 on any drift.
  check_skill_sync.py                      Compare ~/github/claude_skills/writing with
                                           ~/.claude/skills.
  check_skill_sync.py --json ...           Print the result as JSON.

A skill is any folder that holds a SKILL.md, found at any depth. Skills are matched
by the name in their frontmatter, falling back to the folder name.
"""
import hashlib
import json
import os
import re
import sys
from pathlib import Path

DEFAULT_SOURCE = "~/github/claude_skills/writing"
DEFAULT_INSTALLED = "~/.claude/skills"
IGNORED = {".DS_Store"}


def skill_name(skill_md):
    text = skill_md.read_text(encoding="utf8", errors="replace")
    match = re.search(r"^name:\s*[\"']?([\w-]+)", text, re.M)
    return match.group(1) if match else skill_md.parent.name


def find_skills(root):
    """Map skill name to its folder. Follows symlinks, because installs are often links."""
    found = {}
    for current, folders, files in os.walk(root, followlinks=True):
        folders[:] = [f for f in folders if not f.startswith(".")]
        if "SKILL.md" in files:
            folder = Path(current)
            found.setdefault(skill_name(folder / "SKILL.md"), folder)
            folders[:] = []
    return found


def fingerprint(folder):
    """Map each file's relative path to a hash of its contents, ignoring line endings."""
    files = {}
    for path in sorted(folder.rglob("*")):
        if path.is_file() and path.name not in IGNORED:
            data = path.read_bytes().replace(b"\r\n", b"\n").rstrip() + b"\n"
            files[str(path.relative_to(folder))] = hashlib.sha256(data).hexdigest()
    return files


def compare(source_root, installed_root):
    source, installed = find_skills(source_root), find_skills(installed_root)
    result = {"match": [], "differ": [], "only_source": [], "only_installed": []}
    for name in sorted(set(source) | set(installed)):
        if name not in installed:
            result["only_source"].append(name)
        elif name not in source:
            result["only_installed"].append(name)
        else:
            a, b = fingerprint(source[name]), fingerprint(installed[name])
            if a == b:
                result["match"].append(name)
            else:
                changed = sorted(f for f in set(a) & set(b) if a[f] != b[f])
                result["differ"].append({
                    "skill": name,
                    "changed": changed,
                    "missing_from_installed": sorted(set(a) - set(b)),
                    "missing_from_source": sorted(set(b) - set(a)),
                })
    return result


def report(result, source_root, installed_root):
    lines = [f"Source:    {source_root}", f"Installed: {installed_root}", ""]
    lines.append(f"In sync ({len(result['match'])}): " + (", ".join(result["match"]) or "none"))
    for item in result["differ"]:
        lines.append(f"DIFFERS: {item['skill']}")
        for label, key in (("changed", "changed"), ("only in source", "missing_from_installed"),
                           ("only in installed", "missing_from_source")):
            if item[key]:
                lines.append(f"    {label}: " + ", ".join(item[key]))
    if result["only_source"]:
        lines.append("Not installed: " + ", ".join(result["only_source"]))
    if result["only_installed"]:
        lines.append("Installed but not in source: " + ", ".join(result["only_installed"]))
    return "\n".join(lines)


def main(argv):
    as_json = "--json" in argv
    paths = [a for a in argv if not a.startswith("--")]
    if len(paths) not in (0, 2):
        print(__doc__)
        return 2
    source_root, installed_root = (Path(os.path.expanduser(p)) for p in (paths or [DEFAULT_SOURCE, DEFAULT_INSTALLED]))
    for root in (source_root, installed_root):
        if not root.is_dir():
            print(f"Not a folder: {root}")
            return 2
    result = compare(source_root, installed_root)
    print(json.dumps(result, indent=2) if as_json else report(result, source_root, installed_root))
    # A skill installed only on one side is not drift on its own. Differing content is.
    return 1 if result["differ"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

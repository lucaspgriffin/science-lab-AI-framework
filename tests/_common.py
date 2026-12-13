"""Shared helpers for the framework test suite. Standard library only."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures"
TOP_FOLDERS = ("conventions", "agents", "skills", "tools", "hooks", "knowledge_base", "setup", "tests")


def read(path):
    return Path(path).read_text(encoding="utf8", errors="replace")


def frontmatter(path):
    """Return the YAML frontmatter of a Markdown file as a flat dict of strings."""
    text = read(path)
    match = re.match(r"---\s*\n(.*?)\n---\s*\n", text, re.S)
    if not match:
        return None
    fields, key = {}, None
    for line in match.group(1).splitlines():
        top = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if top:
            key = top.group(1)
            fields[key] = top.group(2).strip().strip("|>").strip().strip("\"'")
        elif key and line.strip():
            fields[key] = (fields[key] + " " + line.strip()).strip()
    return fields


def skill_files():
    return sorted(ROOT.glob("skills/*/*/SKILL.md"))


def agent_files():
    return sorted(p for p in ROOT.glob("agents/*.md")
                  if p.name != "README.md" and not p.name.startswith("_"))


def run_hook(script, payload, home):
    """Run a hook script with a JSON payload on stdin and a throwaway HOME."""
    env = dict(os.environ, HOME=str(home))
    env.pop("SLAF_FRAMEWORK_ROOT", None)
    proc = subprocess.run([sys.executable, str(ROOT / script)], input=json.dumps(payload),
                          capture_output=True, text=True, env=env, timeout=60)
    out = proc.stdout.strip()
    parsed = json.loads(out) if out else None
    return proc.returncode, parsed, proc.stderr

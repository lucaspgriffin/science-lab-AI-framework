#!/usr/bin/env python3
"""Health check across the lab's project folders.

Walks every folder under a root (default ~/github) and reports, per project, whether the
work is backed up, whether it carries the files the lab conventions ask for, and where its
R code breaks the style rules. It reads only. It never changes a project.

Usage:
  check_projects.py                      Report on ~/github as Markdown.
  check_projects.py ROOT                 Report on another root.
  check_projects.py --since 2026-09-01   Detail only projects with a commit on or after this date.
  check_projects.py --rule-date DATE     Style hits in files committed on or after DATE, or with
                                         uncommitted changes, count as new and are listed by file.
                                         Older files count as backlog. Default 2026-11-25, the day
                                         the R style checker was added.
  check_projects.py --out FILE           Write the report to FILE as well as printing it.
  check_projects.py --json               Print the raw results as JSON.
  check_projects.py --strict             Exit 1 if any work is not backed up or any new style hit exists.

The report names private projects, so keep it out of public repositories.
"""
import collections
import datetime
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_r_style  # noqa: E402  (the same rules the edit hook applies)

DEFAULT_ROOT = "~/github"
DEFAULT_RULE_DATE = "2026-11-25"
SKIP_FOLDERS = {".git", "renv", "node_modules", "packrat", ".Rproj.user", "rsconnect"}
SKIP_PREFIXES = ("archive", "old", "_archive", "deprecated")
R_SUFFIXES = {".r", ".rmd", ".qmd"}
MAX_FILES = 400     # per project, so one huge folder cannot stall the run


def git(folder, *args):
    """Run a read-only git command. Return its output, or None when it fails."""
    command = ["git", "-c", "safe.directory=*", "-c", "core.fileMode=false", "-C", str(folder), *args]
    try:
        proc = subprocess.run(command, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return proc.stdout.strip() if proc.returncode == 0 else None


def r_files(folder):
    found = []
    for current, folders, files in os.walk(folder):
        folders[:] = [f for f in folders
                      if f not in SKIP_FOLDERS and not f.lower().startswith(SKIP_PREFIXES)]
        for name in files:
            if Path(name).suffix.lower() in R_SUFFIXES:
                found.append(Path(current) / name)
                if len(found) >= MAX_FILES:
                    return found
    return found


def git_state(folder):
    state = {"git": (folder / ".git").exists(), "last_commit": None, "uncommitted": 0,
             "remote": False, "upstream": False, "unpushed": 0}
    if not state["git"]:
        return state
    state["last_commit"] = git(folder, "log", "-1", "--format=%ad", "--date=short") or None
    status = git(folder, "status", "--porcelain")
    state["uncommitted"] = len(status.splitlines()) if status else 0
    state["remote"] = bool(git(folder, "remote"))
    ahead = git(folder, "rev-list", "--count", "@{u}..HEAD")
    state["upstream"] = ahead is not None
    state["unpushed"] = int(ahead) if ahead and ahead.isdigit() else 0
    return state


def backup_problem(state):
    """Say why work in this folder could be lost with the laptop, or return None."""
    if not state["git"]:
        return "not under git"
    if not state["remote"]:
        return "no remote"
    if not state["upstream"]:
        return "branch does not track a remote"
    if state["unpushed"]:
        return f"{state['unpushed']} unpushed commit" + ("s" if state["unpushed"] > 1 else "")
    return None


def style(folder, state, rule_date):
    """Count style hits, split into files changed since the rule date and older files."""
    files = r_files(folder)
    committed, uncommitted = set(), set()
    if state["git"]:
        changed = git(folder, "log", f"--since={rule_date}", "--name-only", "--format=")
        committed = {line for line in (changed or "").splitlines() if line}
        status = git(folder, "status", "--porcelain") or ""
        # Each line is a one or two letter state, then the path; a rename shows "old -> new".
        uncommitted = {line.split(None, 1)[-1].split(" -> ")[-1].strip().strip('"')
                       for line in status.splitlines() if line.strip()}
    new, backlog = [], collections.Counter()
    for path in files:
        try:
            found = check_r_style.hits(path)
        except Exception:
            continue
        if not found:
            continue
        rel = str(path.relative_to(folder))
        labels = collections.Counter(label for _, label, _ in found)
        if rel in committed or rel in uncommitted:
            new.append({"file": rel, "rules": dict(labels), "uncommitted": rel in uncommitted})
        else:
            backlog.update(labels)
    return {"r_files": len(files), "new": new, "backlog": dict(backlog)}


def conventions(folder):
    names = {p.name for p in folder.iterdir()}
    scripts = folder / "scripts"
    checks = sorted(p.name for p in scripts.glob("*check*")) if scripts.is_dir() else []
    return {
        "readme": "README.md" in names,
        "rproj": any(n.endswith(".Rproj") for n in names),
        "raw_data": (folder / "data" / "raw").is_dir(),
        "manifest": (folder / "data" / "raw" / "MANIFEST.md").is_file(),
        "checks_script": bool(checks),
        "output_folders": sorted(n for n in names if n in {"output", "outputs"}),
    }


def survey(root, rule_date):
    projects = []
    for folder in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith(".")):
        state = git_state(folder)
        entry = {"name": folder.name, **state, **conventions(folder),
                 **style(folder, state, rule_date)}
        entry["backup_problem"] = backup_problem(state)
        projects.append(entry)
    return projects


def mark(value):
    return "yes" if value else "no"


def report(projects, since, rule_date):
    r_projects = [p for p in projects if p["r_files"]]
    exposed = [p for p in projects if p["backup_problem"]]
    new_hits = [(p["name"], item) for p in projects for item in p["new"]]
    backlog = collections.Counter()
    for p in projects:
        backlog.update(p["backlog"])
    active = [p for p in projects if p["last_commit"] and p["last_commit"] >= since]
    lines = [
        "# Project health", "",
        f"{len(projects)} folders checked on {datetime.date.today().isoformat()}. "
        f"Projects with a commit since {since} are listed in detail.", "",
        "## Summary", "",
        "| Check | Result |", "|---|---|",
        f"| Work not fully backed up | {len(exposed)} folders |",
        f"| Folders with uncommitted changes | {sum(1 for p in projects if p['uncommitted'])} |",
        f"| R projects with a README | {sum(p['readme'] for p in r_projects)} of {len(r_projects)} |",
        f"| Projects with raw data and a manifest | "
        f"{sum(p['manifest'] for p in projects if p['raw_data'])} of {sum(p['raw_data'] for p in projects)} |",
        f"| Style hits in files committed since {rule_date} | "
        f"{sum(sum(i['rules'].values()) for _, i in new_hits if not i['uncommitted'])} "
        f"in {sum(1 for _, i in new_hits if not i['uncommitted'])} files |",
        f"| Style hits in files with uncommitted changes | "
        f"{sum(sum(i['rules'].values()) for _, i in new_hits if i['uncommitted'])} "
        f"in {sum(1 for _, i in new_hits if i['uncommitted'])} files |",
        f"| Style hits in older files | {sum(backlog.values())} |", "",
        "## Backup", "",
    ]
    if exposed:
        lines += ["| Folder | Problem | Uncommitted files |", "|---|---|---|"]
        lines += [f"| {p['name']} | {p['backup_problem']} | {p['uncommitted']} |" for p in exposed]
    else:
        lines.append("Every folder is under git, tracks a remote and has no unpushed commits.")
    lines += ["", "## Active projects", "",
              "| Project | Last commit | Uncommitted | README | Manifest | Checks script | New hits | Older hits |",
              "|---|---|---|---|---|---|---|---|"]
    for p in sorted(active, key=lambda p: p["last_commit"], reverse=True):
        manifest = mark(p["manifest"]) if p["raw_data"] else "no raw data"
        lines.append(f"| {p['name']} | {p['last_commit']} | {p['uncommitted']} | {mark(p['readme'])} | "
                     f"{manifest} | {mark(p['checks_script'])} | "
                     f"{sum(sum(i['rules'].values()) for i in p['new'])} | {sum(p['backlog'].values())} |")
    lines += ["", "## New style hits", ""]
    if new_hits:
        lines += ["| Project | File | State | Rules |", "|---|---|---|---|"]
        for name, item in sorted(new_hits, key=lambda pair: (pair[1]["uncommitted"], pair[0])):
            rules = ", ".join(f"{label} {count}" for label, count in sorted(item["rules"].items()))
            where = "uncommitted" if item["uncommitted"] else "committed"
            lines.append(f"| {name} | {item['file']} | {where} | {rules} |")
    else:
        lines.append(f"No file changed since {rule_date} breaks a style rule.")
    lines += ["", "## Older hits", ""]
    if backlog:
        lines += ["| Rule | Hits | Projects |", "|---|---|---|"]
        for label, count in backlog.most_common():
            lines.append(f"| {label} | {count} | {sum(1 for p in projects if p['backlog'].get(label))} |")
    else:
        lines.append("None.")
    both = [p["name"] for p in projects if len(p["output_folders"]) == 2]
    if both:
        lines += ["", "## Folder names", "",
                  "These projects have both `output/` and `outputs/`: " + ", ".join(both) + "."]
    return "\n".join(lines) + "\n"


def main(argv):
    def option(name, default):
        return argv[argv.index(name) + 1] if name in argv else default
    with_values = {"--since", "--rule-date", "--out"}
    positional = [a for i, a in enumerate(argv)
                  if not a.startswith("--") and (i == 0 or argv[i - 1] not in with_values)]
    root = Path(os.path.expanduser(positional[0] if positional else DEFAULT_ROOT))
    if not root.is_dir():
        print(f"Not a folder: {root}")
        return 2
    rule_date = option("--rule-date", DEFAULT_RULE_DATE)
    default_since = (datetime.date.today() - datetime.timedelta(days=120)).isoformat()
    since = option("--since", default_since)
    projects = survey(root, rule_date)
    text = json.dumps(projects, indent=2) if "--json" in argv else report(projects, since, rule_date)
    print(text)
    if "--out" in argv:
        Path(os.path.expanduser(option("--out", ""))).write_text(text, encoding="utf8")
    if "--strict" in argv and any(p["backup_problem"] or p["new"] for p in projects):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

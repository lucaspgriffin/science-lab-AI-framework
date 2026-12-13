#!/usr/bin/env python3
"""Behaviour checks that need a model. Each case sends one prompt to Claude Code and grades the reply.

Usage:
  python3 tests/evals/run_evals.py                 Run every case once.
  python3 tests/evals/run_evals.py --runs 3        Run each case three times and report the pass rate.
  python3 tests/evals/run_evals.py --case numbers  Run cases whose name contains "numbers".
  python3 tests/evals/run_evals.py --record        Also append the scores to tests/evals/history.csv.

Run it from a machine where `claude` is logged in. Each run costs model usage. The
deterministic suite in tests/run.py costs nothing and should pass first.

A case is a folder under tests/evals/cases/ holding:
  case.json    name of the agent whose instructions and tools to use (optional) and the graders
  prompt.md    the prompt
  project/     files the case can read (optional); the run starts in this folder

Graders, all computed from the reply text with no second model call:
  present      regular expression that must match
  absent       regular expression that must not match
  max_words    reply may have at most this many words (or "ratio": times the words in "of")
  checker      a tools/ checker that must exit 0 on the reply (check_tells.py, check_headings.py)
"""
import csv
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
CASES = HERE / "cases"
# Places Claude Code is installed when it is not on the PATH a plain terminal sees.
CLAUDE_PLACES = ["~/.local/bin/claude", "~/.claude/local/claude", "/opt/homebrew/bin/claude", "/usr/local/bin/claude"]


def find_claude():
    """Return the claude command to run, or None when it cannot be found."""
    named = os.environ.get("CLAUDE_BIN")
    if named:
        return named
    on_path = shutil.which("claude")
    if on_path:
        return on_path
    for place in CLAUDE_PLACES:
        full = os.path.expanduser(place)
        if os.access(full, os.X_OK):
            return full
    return None


CLAUDE = find_claude()
TIMEOUT = int(os.environ.get("EVAL_TIMEOUT", "900"))


def ask(case_dir, spec):
    prompt = (case_dir / "prompt.md").read_text(encoding="utf8")
    command = [CLAUDE, "-p", prompt, "--output-format", "json", "--permission-prompts", "none"]
    if spec.get("agent"):
        # Load the agent from this repository, so the case tests the file as it is here
        # whether or not the agent is installed on this machine.
        text = (ROOT / "agents" / f"{spec['agent']}.md").read_text(encoding="utf8")
        front, body = re.match(r"---\s*\n(.*?)\n---\s*\n(.*)", text, re.S).groups()
        tools = re.search(r"^tools:\s*(.+)$", front, re.M)
        command += ["--append-system-prompt", body]
        if tools:
            command += ["--allowedTools", tools.group(1).replace(" ", "")]
    workdir = case_dir / "project" if (case_dir / "project").is_dir() else case_dir
    proc = subprocess.run(command, capture_output=True, text=True, cwd=workdir, timeout=TIMEOUT)
    try:
        payload = json.loads(proc.stdout)
    except ValueError:
        return None, f"no JSON from claude (exit {proc.returncode}): {proc.stderr.strip()[:200]}"
    if payload.get("is_error") or payload.get("terminal_reason") == "api_error" or "result" not in payload:
        return None, "claude returned an error: " + str(payload.get("result") or payload.get("terminal_reason"))
    return payload["result"], None


def strip_declaration(reply):
    """Drop the '**Using:**' line the framework adds, so graders see the work itself."""
    return "\n".join(l for l in reply.splitlines() if not l.strip().startswith("**Using:**")).strip()


def words(text):
    return len(re.findall(r"\b[\w'’-]+\b", text))


def grade(grader, reply, case_dir):
    """Return (passed, label) for one grader."""
    kind = grader["type"]
    label = grader.get("label") or f"{kind}: {grader.get('pattern') or grader.get('tool') or ''}"
    if kind in ("present", "absent"):
        found = re.search(grader["pattern"], reply, re.I | re.S) is not None
        return (found if kind == "present" else not found), label
    if kind == "max_words":
        limit = grader.get("limit")
        if limit is None:
            limit = int(words((case_dir / grader["of"]).read_text(encoding="utf8")) * grader["ratio"])
        return words(reply) <= limit, f"{label} (reply {words(reply)}, limit {limit})"
    if kind == "checker":
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf8") as f:
            f.write(reply + "\n")
        proc = subprocess.run([sys.executable, str(ROOT / "tools" / grader["tool"]), f.name],
                              capture_output=True, text=True, timeout=120)
        os.unlink(f.name)
        return proc.returncode == 0, label
    raise ValueError(f"unknown grader type: {kind}")


def run_case(case_dir, runs):
    spec = json.loads((case_dir / "case.json").read_text(encoding="utf8"))
    scores, notes = [], []
    for _ in range(runs):
        reply, error = ask(case_dir, spec)
        if error:
            scores.append(0.0)
            notes.append(error)
            continue
        reply = strip_declaration(reply)
        results = [grade(g, reply, case_dir) for g in spec["graders"]]
        scores.append(sum(ok for ok, _ in results) / len(results))
        notes += [label for ok, label in results if not ok]
    return {"case": case_dir.name, "score": sum(scores) / len(scores),
            "passed": all(s == 1.0 for s in scores), "failed_graders": sorted(set(notes))}


def main(argv):
    if not CLAUDE:
        print("Claude Code was not found. Looked on the PATH and in: " + ", ".join(CLAUDE_PLACES) + ".\n"
              "Find it with `which claude` in a terminal where claude works, then run:\n"
              "  CLAUDE_BIN=/full/path/to/claude python3 tests/evals/run_evals.py")
        return 2
    runs = int(argv[argv.index("--runs") + 1]) if "--runs" in argv else 1
    wanted = argv[argv.index("--case") + 1] if "--case" in argv else ""
    cases = sorted(d for d in CASES.iterdir() if (d / "case.json").exists() and wanted in d.name)
    if not cases:
        print("No cases matched.")
        return 2
    results = [run_case(c, runs) for c in cases]
    for r in results:
        print(f"{'PASS' if r['passed'] else 'FAIL'}  {r['score']:.2f}  {r['case']}")
        for note in r["failed_graders"]:
            print(f"          missed: {note}")
    passed = sum(r["passed"] for r in results)
    print(f"\n{passed} of {len(results)} cases passed ({runs} run{'s' if runs > 1 else ''} each).")
    if "--record" in argv:
        history = HERE / "history.csv"
        new = not history.exists()
        with open(history, "a", newline="") as f:
            writer = csv.writer(f)
            if new:
                writer.writerow(["date", "case", "runs", "score"])
            today = datetime.date.today().isoformat()
            for r in results:
                writer.writerow([today, r["case"], runs, f"{r['score']:.2f}"])
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

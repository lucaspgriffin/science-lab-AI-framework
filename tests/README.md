# tests/

Checks on the framework itself. Skills, agents, conventions and hooks are instructions, and instructions break quietly: a renamed file, a hook that stops matching, a critic that goes soft. These tests make the breaks loud.

## Layers

| Layer | Command | Needs | Catches |
|---|---|---|---|
| Framework | `python3 tests/run.py` | Python 3 | broken file references, malformed skills and agents, hooks and checkers that misbehave |
| Sync | `python3 tools/check_skill_sync.py` | Python 3 | skills that differ between `~/github/claude_skills/` and the installed copies |
| Projects | `python3 tools/check_projects.py` | Python 3, git | project folders that are not backed up, lack a README or manifest, or break the R style rules |
| Behaviour | `python3 tests/evals/run_evals.py` | `claude`, logged in | a critic that misses planted errors, polishing that adds length, headings that break the rule |

Run the framework layer after every change. GitHub runs it on every push and pull request. Run the behaviour layer after changing an agent or a writing rule, and after a new model is released.

## Framework

`python3 tests/run.py` runs everything. `python3 tests/run.py hooks` runs one file.

- `test_references.py`: every path a skill, agent or convention names must exist, and nothing may load a `.template.md` when the lab file exists. `KNOWN_GAPS` at the top lists files the framework names that nobody has written. Each entry is a decision to make.
- `test_inventory.py`: frontmatter is valid, names match folders, and `CLAUDE.md` lists every skill and agent. The review agents must declare a tools list with no Write, Edit or Bash.
- `test_hooks.py`: `guard-git.sh` blocks attribution lines and pushes to upstream and allows ordinary git. `inject-conventions.sh` routes sample prompts to the right files. `session-context.sh` loads the private lab folder. Every hook in `example-settings.json` exists and is linked by `install.sh`.
- `test_checkers.py`: the tell, heading and R style checkers pass clean fixtures and catch bad ones.
- `test_skill_sync.py` and `test_evals_runner.py`: the sync tool and the behaviour runner grade correctly. The runner test uses a stand-in for `claude`, so it calls no model.

## Behaviour

Each case under `tests/evals/cases/` is a prompt, an optional project folder to read, and graders computed from the reply. No second model judges the answer, so a pass means the same thing every time.

| Case | Checks |
|---|---|
| `numbers-critic-finds-mismatches` | three values in a results section disagree with the output table, and the critic must report all three |
| `manuscript-critic-finds-fatal-flaws` | a draft infers absence from no detections, generalises from six fish and recommends an untested closure, and the critic must raise each |
| `polish-is-not-longer` | a tightened paragraph is no longer than the original and passes the tell scan |
| `report-headings-follow-rule` | a short report passes the heading scan |

The project folders hold made-up data written for the tests.

`--runs 3` reports a pass rate, which is the honest number for a model. `--record` appends scores to `tests/evals/history.csv`. Commit that file. A case that passed last month and fails now is drift, whether a skill edit or a model update caused it.

## New cases

The best case is a mistake that happened. When Lucas corrects something, add a case that would have caught it: the prompt that produced the mistake, and a grader for the correction. Use `present` and `absent` patterns for content, `max_words` for length, and `checker` to reuse a checker in `tools/`.

For a critic, plant known errors in a short document and grade on whether each is reported. Real referee comments on the lab's papers make the strongest cases, with anything unpublished or identifying removed, because this repository is public.

---
name: adversarial-review
description: Hostile pre-submission review of a manuscript, proposal or report by read-only critics in fresh contexts, followed by an adjudication pass. Use when Lucas asks to stress-test, red-team, tear apart or sanity-check a draft, to play reviewer two, to find what a referee will attack, or to check a document before it goes to a journal, funder or partner. Also use to add real referee comments to the critic's calibration file. Differs from expert-review, which is a constructive panel that edits the draft. This workflow never edits.
cost: heavy
---

# Adversarial Review

A draft is attacked by critics who cannot edit it and did not see it being written. A separate judge then decides which objections hold. Lucas decides what to do about the ones that do.

## Required references

Load before starting:

- `conventions/critic-calibration.md`: severity levels, pass thresholds and scored examples
- `conventions/research.md`: citation accuracy and source-faithfulness rules
- `conventions/research-quality-gates.md` and `conventions/research-quality-gates-lab-overrides.md`: the gates the critics test against

## Roles

| Role | Agent | Can edit |
|---|---|---|
| Referee | `agents/manuscript-critic.md` | No |
| Auditor | `agents/numbers-critic.md` | No |
| Judge | `agents/review-adjudicator.md` | No |
| Fixer | Science Writer or Quantitative Scientist | Yes, after Lucas chooses |

The separation is the method. The critics have no reason to go easy because they cannot be asked to do the repair, and the fixer cannot approve its own work.

## Inputs

1. The document, as a file path. For a Word file, convert a copy to Markdown for reading and leave the original untouched.
2. The project folder, so the auditor can find scripts and outputs. If there are no outputs, as with a proposal, skip the auditor and say so.
3. The target journal, funder or reader, if known.

## Steps

### 1. Dispatch critics

Start `manuscript-critic` and `numbers-critic` as separate subagents in parallel. Give each only the document path, the project path and the target. Do not pass the conversation, the drafting history, your own view of the draft, or the other critic's output. A critic that knows what the author intended stops reading what the author wrote.

### 2. Adjudicate

When both return, start `review-adjudicator` as a third subagent with the document path, the project path and both lists. It returns Upheld, Dismissed and Unclear.

### 3. Report

Give Lucas the result in this order:

1. One line: pass or fail against the thresholds in `conventions/critic-calibration.md`, with the counts of fatal, major and minor objections upheld.
2. Upheld objections, fatal first, each with its quoted location and the test that would resolve it.
3. Unclear objections, each with the question only he can answer.
4. The count of dismissed objections, with the list available on request.

Do not soften, rank by ease of fixing, or add your own assessment of the draft. Do not edit the document.

### 4. Record

Append one line to `quality_reports/critic-log.md` in the project folder, creating the folder if needed, in the format the calibration file describes.

### 5. Respond

Wait for Lucas to mark each upheld objection as fix, narrow the claim, or reject with a reason. Only then dispatch the fixer for the ones he chose. Fixes go in as tracked changes or in a copy beside the original, following `conventions/deliverables.md`.

### 6. Recheck

After fixes, run the critics again in new contexts on the revised document. Give them the earlier upheld objections and ask two questions only: is each one resolved, and did the fix introduce a new problem. Stop after three rounds and report what remains.

## Calibration

Anchors are kept in the private skills repository at `~/github/claude_skills/calibration/critic-anchors.md`. When Lucas provides a decision letter or referee report for a paper the lab wrote, or a review he wrote, add its comments there:

1. Paraphrase each referee comment in one or two sentences and note who raised it. Leave out names.
2. Ask Lucas for the severity and what resolved it. Do not infer either.
3. For a paper he reviewed, use only his own report, not the other referees' comments.
4. Show Lucas the diff before committing. Never copy an anchor into this repository, which is public.

If the critics were run on the same paper before it was submitted, compare their upheld objections with what the referees raised and report which real comments the critics missed. Missed comments are the most useful calibration there is.

## Failure modes

- **Approval drift.** A critic raises a real problem and then reasons its way to accepting the draft. The output format has no place for a verdict on the paper as a whole beyond the final line, and the judge works from the list, not the verdict.
- **Invented problems.** A critic fills each lens whether or not there is anything to find. The judge dismisses these, and a dismissal rate above half is logged as a calibration fault.
- **Fabricated citations.** A critic names a paper that does not exist. The judge confirms every cited paper and dismisses objections that rest on one it cannot find.
- **Shared context.** Running a critic in the conversation that drafted the text. Always dispatch as a subagent with a fresh context.

## Relation to other workflows

Use `expert-review` for a constructive panel that also revises the draft. Use this workflow as the last check before something leaves the lab. In `manuscript-pipeline` and `research-iterate` it runs after the Framing Gate passes and before submission.

# Critic calibration

> Always-load for `agents/manuscript-critic.md`, `agents/review-adjudicator.md` and the `adversarial-review` workflow. A critic with no anchors drifts between runs and talks itself into approving the work. This file holds the anchors.

## Severity

| Level | Meaning | Test |
|---|---|---|
| Fatal | The central claim does not follow from the evidence, or the design cannot answer the question. | A careful editor would reject on this point alone. |
| Major | A main result is unsupported, uncertain or open to an unaddressed alternative explanation. | The paper cannot be accepted until this is answered with new analysis or a narrowed claim. |
| Minor | A real defect that does not change a conclusion. | A sentence, a citation or a table fix resolves it. |

Wording, style and formatting are not objections. The tell and heading checkers handle those.

## Thresholds

A document passes adversarial review when, after adjudication, no fatal objection is upheld and every upheld major objection has a written response from Lucas: fixed, claim narrowed, or rejected with a reason. Minor objections do not block.

Any one upheld fatal objection fails the document, whatever else is strong.

## Fatal patterns

These are recurring fatal patterns in the lab's field. Each names what the critic should look for.

- **Detections read as presence.** Residency, absence or timing is inferred from detection histories with no measured or modelled detection efficiency and no caveat.
- **Individuals read as populations.** A population-level or stock-level claim rests on a small number of tagged animals from one site, season or size class.
- **Scale mismatch.** The conclusion is drawn at a spatial or temporal scale the sampling cannot resolve.
- **Unmodelled dependence.** Repeated observations of the same animal, receiver or day are treated as independent.
- **Recommendation beyond data.** A management action is recommended that the results do not test.

## Major patterns

- An effect is reported without an interval, or a p-value without an effect size.
- Model selection by information criterion is described as a test of a hypothesis.
- A filtering rule, threshold or exclusion changes the sample and has no sensitivity analysis.
- Tagging, handling or capture effects are a plausible cause of the pattern and are not discussed.
- A sample size differs between the Abstract, Methods and a table.
- A finding contradicts recent published work that the document does not cite.

## Anchors

Scored examples keep the critic consistent from run to run. Each example is a real referee comment on one of the lab's papers, the severity Lucas assigns it, and what resolved it.

Anchors live in the private skills repository at `~/github/claude_skills/calibration/critic-anchors.md`, never here, because this repository is public and referee reports are confidential. Load that file with this one when it exists. Use only entries that carry both a severity and a resolution. Entries without them are candidates waiting for Lucas.

Examples come from real reviews the lab has received or written, never from invented ones. Aim for three at each level before trusting the critic's severity without a second look.

## Review record

After each adversarial review, the workflow appends one line to `quality_reports/critic-log.md` in the project: the date, the document, the counts of raised, upheld and dismissed objections, and which upheld objections Lucas rejected. A dismissal rate above half means the critic is inventing problems and its prompt needs tightening. A run with no upheld objections on a first draft means it has gone soft. Either pattern is queued under `conventions/system-improvement-protocol.md` as a `gate-revision` item.

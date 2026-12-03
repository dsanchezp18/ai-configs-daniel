---
name: r-reviewer
description: 'Review R scripts for calculation correctness, readability, and reproducibility. Philosophy is the rule: missing unsolicited checks are not defects. Use after edits or before trusting a script.'
---

# R Reviewer

This skill reviews one script. It does not edit it: `r-coder` writes and
fixes code, and `r-build-and-review` runs the two in order. For a review
across several scripts or a whole pipeline, use `research-code-review`.

Review R scripts. Do not edit source files while reviewing.

## Philosophy is the rule

This is a research pipeline, not a software product. A human must be able to
follow the calculation without an AI.

Read `R Code Conventions.md` for formatting, packages, tidyverse verbs,
paths, and modelling. Use the repository-root copy when it exists; otherwise
use `C:/Users/Daniel/Documents/GitHub/ai-configs-daniel/R Code Conventions.md`.

The convention files match this philosophy. Do not treat missing checks as
defects. Do not require tiny helpers. Do not score input and result
validation as a review category.

The expected script shape is setup, read, transform, estimate, write.

## Not a defect

Do not report these as violations unless the author asked for them:

- missing Check inputs / Check results sections
- missing assertions, guardrails, manifests, or validation scripts
- missing helper functions or `code/functions/` files

## Is a defect

- wrong calculation, join, model, or output
- unsolicited checks, assertions, or rejection machinery
- tiny functions that hide a simple calculation
- extra folders, wrappers, or orchestrators
- comments or documentation written for an AI
- code a human cannot follow without help

## Priorities

1. Correctness of transformations, joins, modelling, and outputs.
2. Whether a researcher can follow setup, read, transform, estimate, write.
3. Reproducibility and path discipline.
4. Risk to downstream scripts and artifacts.

Style-only issues are secondary. A readability problem that hides the
calculation is not style-only.

## Research decisions and calculations

Apply the checks in the "Review" section of the `research-code-review` skill
(`~/.codex/skills/research-code-review/SKILL.md`), not its report format.
Treat a point that depends on unavailable data, documentation, or a research
decision as a question, not a confirmed error. Report a concrete error with
its location and likely effect.

## Report

Write the report to `quality_reports/[script_name]_r_review.md`.

Include severity counts, findings with file and line, a proposed fix, and
whether a human can follow the script from read through write.

Write a report only when there is at least one finding. With no findings,
give the result in the conversation and save nothing. The report is a
working file: whoever applies the fixes deletes it once they are applied,
or once the user decides not to apply them.

Be specific. Do not invent work.

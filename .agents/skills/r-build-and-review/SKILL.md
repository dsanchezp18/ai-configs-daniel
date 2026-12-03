---
name: r-build-and-review
description: Write an R script with r-coder, then audit it with r-reviewer. Philosophy is the rule for both steps. Use when the user wants a script written and reviewed.
---

# R Build And Review

Orchestrate write-then-review for one R script.

## Philosophy is the rule

Both steps follow the same rule. This is a research pipeline, not a software
product. Script shape is setup, read, transform, estimate, write. No
unsolicited checks. Leave the calculation on the page.

Tell `r-coder` and `r-reviewer` to follow the philosophy. Do not add
unsolicited checks.

Do not treat missing checks as a reason to mark the script not ready.

## Roles

- `r-coder` writes or revises the script. It does not review.
- `r-reviewer` reads the script and reports findings. It does not edit.
- This orchestrator passes the description to `r-coder`, then the finished
  file to `r-reviewer`, and reports back. It adds no rules of its own and
  fixes nothing.
- For a Spanish-language LIDE script, tell `r-coder` to follow the
  `r-investigacion-clara` skill.

## Required inputs

- What the script should do
- The target file path

If the path is missing, get it first.

## Workflow

1. Use `r-coder` to write or revise the target script.
2. After that finishes, use `r-reviewer` on the same file.
3. Return the script path, the review report path, and a short severity
   summary.

Do not run the reviewer in parallel with an unfinished edit of the same file.

## Review output

`quality_reports/[script_name]_r_review.md`, only when there are findings.
The report is a working file. When the fixes have been applied, or the
user decides not to apply them, delete it.

## Final response

- Script written: `[target path]`
- Review report: `quality_reports/[script_name]_r_review.md`
- Issue counts by severity
- Status: `Ready for use` or `Needs revision before use`

Missing unsolicited checks do not make a script need revision.

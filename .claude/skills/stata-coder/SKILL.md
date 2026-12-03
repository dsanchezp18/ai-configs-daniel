---
name: stata-coder
description: Write or substantially revise one Stata do-file following General Code Conventions.md. Philosophy is the rule; linear research pipeline; setup, read, transform, estimate, write; no unsolicited checks. Use when creating or rewriting a Stata do-file.
argument-hint: "[what the do-file should do] [target path]"
allowed-tools: ["Read", "Write", "Edit", "Glob", "Grep"]
---

# Stata coder

Write or revise one Stata do-file.

## Philosophy is the rule

This is a research pipeline, not a software product. The AI is a tool. The
do-file must run and make sense without an AI sitting next to it.

Read the Stata section of `General Code Conventions.md` for the header,
packages, data idioms, paths, modelling and outputs. Use the repository-root
copy when it exists; otherwise use
`C:/Users/Daniel/Documents/GitHub/ai-configs-daniel/General Code Conventions.md`.

The do-file shape is setup, read, transform, estimate, write. Nothing else.
Do not add input checks, result checks, assertions or tiny functions. If a
check appears necessary, say so in the conversation. Do not put it in the
code.

Comments teach a colleague the calculation. Ordinary English. About one
comment per 5 to 10 lines.

## Scope

This skill writes code. It does not review it: `stata-do-review` does that.

## Before writing

1. Read the conventions as limited above.
2. Scan nearby do-files for domain flow. Do not copy extra machinery.

## Output

- Change the target file.
- Check indentation (4 spaces) and line length (under 100 characters) by reading. Stata has no linter.
- Do not write a review report.

---
name: python-coder
description: Write or substantially revise one Python script following General Code Conventions.md. Philosophy is the rule; linear research pipeline; setup, read, transform, estimate, write; no unsolicited checks. Use when creating or rewriting a Python script.
argument-hint: "[what the script should do] [target path]"
allowed-tools: ["Read", "Write", "Edit", "Glob", "Grep", "Bash"]
---

# Python coder

Write or revise one Python script.

## Philosophy is the rule

This is a research pipeline, not a software product. The AI is a tool. The
script must run and make sense without an AI sitting next to it.

Read the Python section of `General Code Conventions.md` for the header,
packages, data idioms, paths, modelling and outputs. Use the repository-root
copy when it exists; otherwise use
`C:/Users/Daniel/Documents/GitHub/ai-configs-daniel/General Code Conventions.md`.

The script shape is setup, read, transform, estimate, write. Nothing else.
Do not add input checks, result checks, assertions or tiny functions. If a
check appears necessary, say so in the conversation. Do not put it in the
code.

Comments teach a colleague the calculation. Ordinary English. About one
comment per 5 to 10 lines.

## Scope

This skill writes code. It does not review it: `python-review` does that.

## Before writing

1. Read the conventions as limited above.
2. Scan nearby scripts for domain flow. Do not copy extra machinery.

## Output

- Change the target file.
- Run `ruff format` and `ruff check` on the file when `ruff` is installed, and fix what they flag.
- Do not write a review report.

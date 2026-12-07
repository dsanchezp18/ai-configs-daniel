# Daniel's AI configurations

Repository-level instructions, coding standards, and role-specific workflows
for Daniel's AI-assisted programming work.

This repository contains reusable guidance. It is intentionally general and
should not contain assumptions from a single analysis project.

## Start here

- [`AGENTS.md`](AGENTS.md) is the repository instruction entry point.
- [`R Code Conventions.md`](R%20Code%20Conventions.md) is the canonical
  standard for R code.
- [`General Code Conventions.md`](General%20Code%20Conventions.md) covers
  Stata, Python, and Julia. Its R section routes back to the R standard.
- [`GIT_WORKFLOW.md`](GIT_WORKFLOW.md) documents the safe Git workflow for
  pulling, reviewing, committing, and publishing changes.
- [`MCP Servers.md`](MCP%20Servers.md) lists the MCP servers in use, how each
  one is set up, and which skills need it.

## Tool-specific guidance

- `.agents/skills/` contains Codex skills and their optional UI metadata.
- `.claude/agents/` and `.claude/skills/` contain Claude-specific agents and
  skills.
- `.github/` contains Copilot routing and cross-tool synchronization guidance.
- `.codex/instructions.md` is retained as a compatibility copy; new Codex
  repository instructions belong in `AGENTS.md`.

[`AGENTS.md`](AGENTS.md) states the working philosophy. The coding
convention files match it.

The roles are:

- `r-investigacion-clara` for readable R research and replication in Spanish;
- `r-coder` for writing or substantially revising one R script;
- `r-reviewer` for auditing R scripts and producing a quality report;
- `r-build-and-review` for write-then-review orchestration;
- `simplifier` for overengineering review; and
- `documentation-writer` for methodology and technical documentation.

## Skills by theme

Claude Code and Codex only find skills in one flat folder
(`.claude/skills/<name>/` and `.agents/skills/<name>/`). The folders stay
flat. This table groups the skills by theme. Add a new skill to the table
when you create it.

| Theme | Skills |
|---|---|
| Write code | `r-coder`, `r-build-and-review`, `r-investigacion-clara`, `python-coder`, `stata-coder` |
| Review code | `r-reviewer`, `python-review`, `stata-do-review`, `research-code-review`, `simplifier` |
| Check research | `replication-check`, `review-paper`, `citation-checker` |
| Write and edit text | `daniel-voice`, `humanize`, `proofread`, `documentation-writer` |
| El Quantificador and LIDE | `el-quanti-voice`, `nota-de-prensa-eq`, `quantificador-chart-production`, `quantificador-viz-publishing`, `quantificador-repo-standard`, `lide-social-package`, `lide-social-media`, `lide-launch-scheduler`, `lide-web-review`, `lide-media-monitoring` |
| Official statistics | `economic-statistics-insights`, `statcan-data-update`, `rtra-sas-queries`, `canada-data-search`, `ecuador-data-search` |
| Baker Tilly Ecuador | `bte-translations-eng`, `sri-reportes` |
| Documents and slides | `pdf-reading`, `slides-from-text`, `workshop-transcript-lesson` |
| Repository upkeep | `skills-sync`, `organize-folders`, `vet-mcp` |

`r-coder`, `r-reviewer`, and `r-build-and-review` are Claude agents under
`.claude/agents/` and Codex skills under `.agents/skills/`.

`citation-checker` checks the citations of a manuscript: that each reference
exists, and that the cited paper supports the sentence that cites it. It comes
from [UVADS/skills-agents](https://github.com/UVADS/skills-agents/tree/main/skills/citation-checker)
under the MIT licence. The licence file stays in its folder.

`research-code-review` covers a whole pipeline: it traces inputs through
cleaning, estimation, and outputs. `python-review`, `stata-do-review`, and
`r-reviewer` check one script against the code conventions.

Each writer has a matching reviewer: `r-coder` and `r-reviewer`,
`python-coder` and `python-review`, `stata-coder` and `stata-do-review`.
`r-build-and-review` runs the R pair in order. `r-investigacion-clara` writes
Spanish-language R for LIDE projects.

Text goes through the same final pass: the voice skill writes it, then
`humanize`, then `proofread`. The delivered text has no internal notes or
caveats nobody asked for.

LIDE social media has two steps. `lide-social-package` writes the texts,
makes the artwork and saves both to one folder. `lide-social-media` publishes
from that folder, gives likes and reposts, and corrects posts. It covers
LinkedIn, Facebook, Instagram, X, Threads and Bluesky.
`lide-launch-scheduler` creates the four scheduled tasks of a visualization's
launch day.
`lide-web-review` checks what is live on elquantificador.org and
laboratoriolide.org. `lide-media-monitoring` finds and checks media mentions
and records them in the site's En los medios section.

## Working conventions

Before changing code, read the applicable canonical standard and the relevant
role-specific workflow. Keep project-specific assumptions in the project
repository, not here. When changing a role that exists in both Claude and
Codex formats, make the matching substantive change in both locations.

After a pull request merges into `main`, pull `main` and run `skills-sync`.
The live folders in `~/.claude` and `~/.codex` only change when it runs.

For R work, the repository includes configuration for `lintr` and `styler`.
Use the review checklist in the R standard and run `git diff --check` before
publishing.

## Contributing

Keep guidance concise, executable, and evidence-based. Prefer one canonical
rule over duplicated conflicting rules. Update references when sections or
paths move, and verify that examples follow the rules they describe.

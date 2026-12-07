---
name: citation-checker
description: Check every citation in a manuscript (Word .docx, PDF, LaTeX .tex + .bib, Quarto .qmd, R Markdown or Markdown). Confirms each cited work exists, catches fabricated or hallucinated references, wrong DOIs, years, authors and journals, retracted papers, and in-text citations missing from the reference list. Where the cited paper's text is available it also checks that the paper actually supports the specific claim it is cited for, with quoted evidence, then writes a ranked report of problems with suggested fixes. Use this whenever someone asks to check, verify, audit, validate or fact-check citations, references or a bibliography, asks whether sources support the claims, wants to find fake or AI-generated references, or is preparing a paper, thesis, grant or review for submission and wants the references checked, even if they don't say "citation checker". Also use it when reviewing someone else's manuscript for citation accuracy.
---

# Citation checker

Three layers of checking, each building on the one before:

1. **Internal consistency**: every in-text citation has a reference entry and vice versa; numbering, author-year matches, duplicates.
2. **Existence and metadata**: each reference is a real work, found in scholarly databases, with the right title, authors, year, venue and DOI; retractions and corrections flagged.
3. **Claim support**: for each place a work is cited, the cited work says what the manuscript says it says, judged from the work's own text and quoted.

The deliverable is a report that puts the few real problems first, says how sure each finding is and what evidence it rests on, and suggests the fix.

## Principles

These matter more than any single step, because they decide whether the report can be trusted.

- **Evidence over memory.** A verdict about what a paper says must rest on text retrieved from that paper. Your memory of famous papers is good but not reliable on the details that matter here (exact numbers, populations, which of three similar papers said it), and fabricated citations are precisely the failure mode this check exists to catch. Use memory to decide where to look, never as the evidence.
- **Calibrated, not alarmist.** Most citations are fine. Abstract-only evidence rarely justifies "not supported". "Not found in the databases" is a fact about the databases; escalate the search before calling something fabricated, and say where you looked.
- **The manuscript is confidential.** The scripts send only reference metadata (titles, author surnames, years, identifiers) to scholarly APIs. Do not paste manuscript sentences into web searches or third-party tools without asking. Do not add the user's email to API calls unless they offer it.
- **Be specific.** Every finding names the citation, the location in the manuscript, what is wrong, the evidence (quoted), and the fix.

## Setup

The scripts are in `scripts/` next to this file. Set a variable for brevity (adjust the path to where this skill lives):

```bash
CC=/path/to/citation-checker/scripts
python3 -c "import requests" || pip install requests      # needed for lookups
python3 -c "import pdfplumber" 2>/dev/null || echo "optional: pip install pdfplumber (better PDF parsing)"
```

`pyyaml` (Quarto front matter, CSL-YAML), `pdftotext` (poppler) and LibreOffice (.doc/.odt) are optional and used when present.

Before starting, ask the user one question if the answer is not already clear: **do they have the cited papers as PDFs** (for example a Zotero `storage` folder or a folder of downloads)? Local copies make claim checking possible for paywalled papers, which is often most of them. If they do not know, proceed without and say at the end which papers lacked text.

Pick a work directory next to the manuscript or in the current folder; every script reads and writes there.

## Workflow

### Step 1: Extract citations and references

```bash
python3 $CC/extract_manuscript.py MANUSCRIPT --out WORKDIR [--bib refs.bib]
```

It detects the format and citation style, links each in-text citation to its reference, records the sentence and surrounding context of every citation, and runs the consistency checks. For `.bib` files it also lints the syntax the way BibTeX would read it: a missing comma between fields (BibTeX drops the rest of that entry), an unclosed entry that swallows the next ones, duplicate keys and fields, and `%`-commented entries, which Biber skips but BibTeX still reads. It writes `WORKDIR/extraction.json` and `WORKDIR/manuscript_text.md` (cleaned text with `<<c0001>>` tags).

Then sanity-check before going further, because every later step inherits extraction errors. Read the printed warnings; compare the reference and citation counts with the document; open `manuscript_text.md` and skim for citations without tags; look at three references' parsed fields. PDFs and Word files without reference-manager fields need this most. `references/input_formats.md` explains per-format behavior and how to fix `extraction.json` by hand.

### Step 2: Check existence and metadata

```bash
python3 $CC/lookup_references.py WORKDIR
```

For each reference it resolves identifiers (DOI, arXiv, PMID), searches Crossref, OpenAlex, Semantic Scholar, Europe PMC, arXiv, DataCite and book catalogs as needed, scores candidates, compares fields, and checks for retractions, corrections and expressions of concern. Output: `WORKDIR/lookup.json`. Reruns use a cache; `--only r003,r017` rechecks specific references.

Then handle what the script could not settle:

- **`sources_unreachable` listed** (blocked network): do not stop. Use the fallbacks in `references/lookup_sources.md` section 4 (connected scholarly tools such as a Consensus or PubMed connector, a web-fetch tool on the Crossref/OpenAlex API, web search), record results in `WORKDIR/manual_lookup.json`, and tell the user which hosts were blocked.
- **`not_found`**: escalate per `references/lookup_sources.md` section 3 before reporting it. Check first whether extraction garbled the reference. For journal articles the script has already looked at what the cited journal holds at that year, volume and pages (`journal_check` in `lookup.json`): when those pages belong to other articles and nobody with the first author's surname published there that year, that is strong evidence of fabrication, and the report quotes it.
- **`probable_match`**: look at the candidate and decide; record your decision in `manual_lookup.json`.
- **`not_checked`** (web pages, software): fetch the URL and check the cited content is there.

### Step 3: Gather the cited works' text

```bash
python3 $CC/fetch_fulltext.py WORKDIR [--local-dir ~/Zotero/storage --local-dir ~/papers]
```

It tries local PDFs, Europe PMC open-access full text, arXiv, and open-access PDF links (plus Unpaywall if `CITECHECK_MAILTO` is set by the user), validates that each document really is the cited work, strips its reference list, and always saves the abstract as a fallback. Output: `WORKDIR/fulltext/` and `WORKDIR/fulltext_index.json` with the evidence level per reference.

For references still without full text, try tools you have: a full-text tool from a connected paper-search service (Consensus `get_full_text` takes DOIs), a PubMed/Europe PMC connector, or a web fetch of the PMC or publisher page. Save what you get as `fulltext/<ref_id>.txt` and add it to `fulltext_index.json` (format in `references/lookup_sources.md` section 5). Don't spend long on paywalled papers; list them for the user instead, since they can often supply PDFs and rerun this step.

### Step 4: Verify the claims

```bash
python3 $CC/prepare_verification.py WORKDIR [--batch-size 8]
```

This groups citation instances by reference, attaches the top-ranked candidate passages for each claim, and writes `WORKDIR/verify/batch_NN.json` files plus `verdicts_auto.json` for instances that cannot be checked (reference not found, no text).

Read `references/claim_verification.md` now; it defines the verdicts, issue types, evidence rules and the verdict file format, with worked examples of the common miscitation patterns. Then, for each batch, read every instance's claim and the passages, search the text further where needed (`find_passages.py --claim`), confirm quotes verbatim (`find_passages.py --quote`), and write `WORKDIR/verify/verdicts_NN.json`.

**Parallelize when it pays.** With more than about three batches and a subagent tool available, give each batch to its own subagent and run them concurrently. Each subagent needs only: the path to `references/claim_verification.md`, the path to its batch file, the scripts path, and the instruction to write its verdicts file and return the tally. Subagents get no other context, so do not summarize the rubric for them; point them at the file. When they finish, re-read the evidence yourself for every `contradicted` and `not_supported` verdict before it goes in the report: these are the findings the user will act on, and a second look catches misread passages.

### Step 5: Build the report and tell the user

```bash
python3 $CC/build_report.py WORKDIR [--out-dir OUTPUTS] [--out-name NAME]
```

Writes three files with the same base name, by default `<manuscript stem>_citation_check` (so `thesis.docx` gives `thesis_citation_check.md`, `.csv` and `.html`):

- `.md`, the written report, ranked by severity, with quoted evidence and a suggested fix for each problem;
- `.csv`, one row per citation-reference pair (plus rows for citations missing from the reference list), for sorting and filtering in a spreadsheet;
- `.html`, the same report as a standalone page to open in a browser or send to coauthors (built in, no pandoc needed).

Write them to the working or outputs directory the user can open (`--out-dir`) and share all three. Read the Markdown once yourself to check it reads correctly.

Then reply with a short summary, most serious first:
- counts: references checked, found, problems by severity;
- each critical and major finding in one or two lines (what, where, fix);
- what could not be checked and why (no text for N papers, which sources were unreachable), so the user knows the limits;
- the paths to the three report files.

Offer useful follow-ups: correcting the `.bib` or reference list, adding Word comments at each problem citation, or rerunning after they supply PDFs for the unverifiable papers.

## Scaling and scope

- **Quick check** ("just make sure the references are real"): steps 1, 2 and 5. Say that claims were not checked.
- **Large manuscripts** (100+ references, theses): run all steps, but tell the user up front that claim verification is the long part, and parallelize step 4. Lookups for 100 references take a few minutes.
- **One or a few claims** ("does Smith 2019 really say X?"): skip the scripts; fetch that paper's text, read it, and answer with the quote.
- **Reviewing someone else's manuscript**: same workflow; keep the tone of the findings neutral and factual.
- **Reference list only, no manuscript**: save it to a `.txt` under a "References" heading and run steps 1, 2 and 5.

## Severity

The report sorts findings so the user sees what matters first:

| severity | examples |
|---|---|
| critical | cited work not found (possibly fabricated); retracted work cited as evidence; source contradicts the claim |
| major | source does not support the claim; DOI points to a different work or is unregistered; wrong year (2+) or first author; in-text citation missing from the reference list; author-year citation whose year differs from the reference list; `.bib` syntax error that makes BibTeX drop fields or entries |
| minor | partly supported or overstated claim; year off by one; title wording, volume or pages differ; uncited reference entries; duplicates; `.bib` duplicate keys or fields, `%`-commented entries |
| info | could not verify (no text); preprint has a published version; DOI available but missing |

## Files

| file | purpose |
|---|---|
| `scripts/extract_manuscript.py` | step 1: parse manuscript, link citations, consistency checks |
| `scripts/lookup_references.py` | step 2: existence, metadata, retractions |
| `scripts/fetch_fulltext.py` | step 3: open-access and local full text, abstracts |
| `scripts/prepare_verification.py` | step 4: batches with candidate passages |
| `scripts/find_passages.py` | search a paper for a claim; verify a quotation |
| `scripts/build_report.py` | step 5: Markdown, CSV and HTML report with one base name |
| `scripts/md2html.py` | Markdown to standalone HTML for the report (used by build_report.py) |
| `scripts/bibparse.py` | .bib, CSL-JSON, CSL-YAML and RIS parsing; BibTeX syntax lint |
| `references/claim_verification.md` | rubric for claim verdicts (also the subagent brief) |
| `references/lookup_sources.md` | sources, escalating not-found, offline fallbacks, manual record formats |
| `references/input_formats.md` | per-format extraction notes and manual fixes |

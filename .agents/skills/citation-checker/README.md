# citation-checker

Checks every citation in a manuscript: Word (.docx), PDF, LaTeX with a .bib, Quarto, R Markdown or Markdown. It works in three layers. First it checks internal consistency: every in-text citation has a reference and every reference is cited, and numbering, author-year matches and duplicates are checked, along with .bib syntax that BibTeX would misread. Then it checks that each reference exists, with the right title, authors, year, journal and DOI, and whether it has been retracted or corrected. Last, it checks that each cited paper says what the sentence citing it claims, using quoted text from the paper.

The scripts handle extraction and lookups. They read citations from LaTeX `\cite` commands, Pandoc `[@key]` syntax, Zotero, Mendeley and EndNote field codes in Word, and typed numeric or author-year citations in Word and PDF. Each reference is looked up in Crossref, OpenAlex, Semantic Scholar, Europe PMC, PubMed, arXiv, DataCite and book catalogs. For a journal article that cannot be found, the checker also asks Crossref which articles the cited journal actually published at that volume and page range. A real journal with plausible pages that belong to someone else is the usual sign of a fabricated reference. Full text comes from Europe PMC, arXiv, open-access copies or a local folder of PDFs, and the agent reads the relevant passages to judge each claim. It looks for overstatement, a different population or species, numbers that differ, causal claims made from correlational data, misquotations, and a different paper by the same authors.

Only reference metadata (titles, author surnames, years, identifiers) is sent to the lookup services. Manuscript text stays local.

## Usage

Hand it a manuscript and say something like "check my citations," "are these references real," "does this paper actually say what I cite it for," or "find the fake references in this draft." For LaTeX or Quarto, include the .bib file. If you have the cited papers as PDFs (a Zotero storage folder, for example), point to the folder so claims can be checked against full text where open-access copies don't exist.

The output is three files with the same name: `<manuscript>_citation_check.md`, a ranked report with quoted evidence and a suggested fix for each problem; `.csv`, one row per citation for sorting in a spreadsheet; and `.html`, the same report as a standalone page to send to coauthors.

Needs Python 3 with `requests`. `pdfplumber` (better PDF parsing), `pyyaml` (Quarto front matter), poppler's `pdftotext` and LibreOffice (.doc, .odt) are used when present. Word files are read directly, without python-docx. The lookups need network access to the scholarly APIs. When they are blocked, the skill falls back to web search or connected paper-search tools and says which sources it could not reach.

## Files

- `SKILL.md`: workflow, principles and severity scale
- `scripts/`: extraction, lookup, full-text retrieval, passage ranking and report building
- `references/claim_verification.md`: verdict rubric for claim support, also used as the brief for parallel subagents
- `references/lookup_sources.md`: sources, how to escalate a reference that cannot be found, and offline fallbacks
- `references/input_formats.md`: per-format extraction notes
- `evals/`: five test cases with planted errors (LaTeX, Word with Zotero fields, a 46-reference Vancouver Word review, a PDF and a Quarto write-up) and their graders (not included in the release ZIP)
- `tests/`: generators for the test manuscripts and an offline mock of the lookup services (not included in the release ZIP)

## License

MIT licensed (see [LICENSE](LICENSE)), unlike the rest of this repository. The original lives at <https://github.com/stephenturner/skills/tree/main/citation-checker>.

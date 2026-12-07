# Input formats: what the extractor does, and how to fix it when it gets something wrong

## Contents
1. extraction.json at a glance
2. LaTeX
3. Quarto, R Markdown, Pandoc Markdown
4. Word (.docx), and .doc/.odt/.rtf
5. PDF
6. Plain text, or a bare reference list
7. Sanity checks after extraction
8. Fixing extraction by hand

## 1. extraction.json at a glance

```
references[]   ref_id (r001...), key, number, title, authors[{family,given}], year, container,
               volume, issue, pages, doi, pmid, pmcid, arxiv, isbn, url, type, raw, source, n_citations
citations[]    cite_id (c0001...), marker (as printed), ref_ids[], unresolved[], sentence, clause,
               context (previous + this + next sentence), section, page/line/file, prenote, locator
consistency[]  type, severity, message, ref_ids, cite_ids
warnings[]     things that need your attention before continuing
citation_style keys | manager-fields | numeric | author-year | notes | unknown
```

`manuscript_text.md` is the cleaned text with `<<c0001>>` tags after each citation marker. Read it when a claim needs more context than the three sentences stored with the citation.

## 2. LaTeX

- Follows `\input`, `\include` and `\subfile`, strips `%` comments (a citation inside a comment is not a citation), and reads text between `\begin{document}` and `\end{document}`.
- Recognizes every `\...cite...` command (natbib, biblatex, apacite: `\cite`, `\citep`, `\citet`, `\citealp`, `\parencite`, `\textcite`, `\autocite`, `\footcite`, `\supercite`, `\citeauthor`, `\citeyear`, `\Citet` ...), the multi-cite forms (`\cites`, `\parencites`), optional pre/post notes, and `\nocite`.
- Bibliography from `\bibliography{a,b}` and `\addbibresource{x.bib}`; also `thebibliography`/`\bibitem` lists, and a `.bbl` next to the main file when no `.bib` is present.
- Only cited `.bib` entries are checked; uncited entries in a shared `.bib` are listed under `extra.uncited_bib_entries` and ignored (BibTeX does not print them).
- Every `.bib` file (LaTeX or Quarto) is also linted for syntax that the lenient parser reads past but BibTeX does not: a missing comma between fields (BibTeX stops reading the entry and drops the remaining fields), an entry with unbalanced braces (it swallows the entries after it), duplicate keys, duplicate fields (BibTeX keeps the first) and entries commented out with `%` (Biber ignores them; BibTeX has no `%` comments outside entries and reads them). These appear as `bib_syntax` consistency problems with the file and line. Problems in entries the manuscript does not cite are reported as information only.
- Watch for: macros that wrap `\cite` (`\mycite{...}`): add them by searching the source and passing the keys manually, or expand the macro; `\bibliography` paths relative to a different directory (pass `--bib`); Overleaf projects with the main file not named `main.tex` (run on the file with `\documentclass`).

## 3. Quarto, R Markdown, Pandoc Markdown

- Reads `bibliography:` from YAML front matter (string or list), inline `references:` in YAML, and `_quarto.yml` in the same folder. Supports `.bib`, CSL-JSON, CSL-YAML and RIS.
- Citations: `[@key]`, `[@a; @b]`, `[see @key, p. 3]`, `[-@key]`, narrative `@key`, and braced `@{key}`.
- Ignores Quarto cross-references (`@fig-`, `@tbl-`, `@sec-`, `@eq-` and the other prefixes), email addresses, code chunks and inline code, and HTML comments. Keeps `#| fig-cap:` / `tbl-cap:` text because captions often cite.
- A Quarto book or website has many `.qmd` files: run the extractor on each chapter (or concatenate chapters into one `.qmd` with the project's YAML header) and use one work directory per chapter or a combined one.
- Watch for: keys in the text that are not in the bibliography show up as `missing_reference`. Pandoc would print them as `?key`, so they are real errors unless the `@` was not meant as a citation (a social-media handle); mention the ambiguous ones.

## 4. Word

The extractor reads the .docx XML directly. It handles, in order of reliability:

1. **Zotero** fields (`ADDIN ZOTERO_ITEM CSL_CITATION {...}`): full CSL metadata for each cited item travels inside the document, so references are exact.
2. **Mendeley** fields (`ADDIN CSL_CITATION {...}`): same.
3. **EndNote** fields (`ADDIN EN.CITE`, including the base64 `EN.CITE.DATA` form): record metadata from the embedded XML.
4. **Word's own citations** (`CITATION tag` fields with sources stored in `customXml`).
5. **Plain text** (no fields, or the fields were "unlinked"/converted to text): finds the "References" heading, treats each paragraph after it as one entry (auto-numbered lists get their numbers), and detects in-text citations as superscript numbers, `[1-3]`, `(1)`, or author-year `(Smith et al., 2019; Lee 2020a)` and `Smith and Lee (2019)`.

Also: footnotes and endnotes are read (citations inside them, or Chicago-style notes where each note is the citation, including `Ibid.` and short forms); tracked deletions are skipped; text boxes are included.

- `.doc`, `.odt`, `.rtf` and `.html` are converted to .docx with LibreOffice (or Pandoc) first. LibreOffice keeps Zotero fields; Pandoc does not.
- Citavi, Papers and RefWorks fields are not decoded; their printed text is used and a warning says so.
- Watch for: documents where the bibliography was typed by hand while citations are fields (fine, fields win); citations inside tables or figure captions (included); a references heading styled as normal bold text (still found if it is a short paragraph reading "References").

## 5. PDF

- Uses pdfplumber word positions (falls back to `pdftotext`). Removes running headers/footers, page numbers and margin line numbers (review copies), joins hyphenated words, and detects superscript citation numbers by font size and baseline.
- Finds the last "References/Bibliography/Literature Cited" heading and splits entries by numbering, blank lines, extra vertical space, hanging indent, or a new line starting like "Surname, I." or "Group Name (2015)", in that order.
- Two-column layouts usually come out in reading order. If paragraphs look interleaved in `manuscript_text.md`, rerun with `pdftotext -layout` output saved as .txt, or ask the user for the source file.
- Scanned PDFs have no text layer: the extractor warns. OCR them first (`ocrmypdf in.pdf out.pdf`) if available.
- Watch for: references split or merged wrongly (check that the count matches the last reference number in the PDF); superscripts that are really footnote markers or exponents (`10^6`); author-year matches that fail because of diacritics or particles ("van der Berg"). Fix as in section 8.

## 6. Plain text, or a bare reference list

A `.txt` file is treated like a rendered document. If the user only has a reference list (no manuscript), put it in a `.txt` under a "References" heading; existence and metadata checks work, claim checks do not apply.

If the user pastes text into the chat, save it to a `.md` or `.txt` file and run on that.

## 7. Sanity checks after extraction

Before spending time on lookups, compare the printed counts with the document:

- Number of references: does it match the last number in a numbered list, or roughly the length of the list?
- Number of citation instances: skim `manuscript_text.md`. Are there citations in the text without a `<<c...>>` tag? (Typical misses: unusual author-year forms like "Smith (2019a, b)", citations in tables, custom LaTeX macros.)
- `unresolved` citations: real missing references, or a matching failure?
- Three random references: are title, authors and year parsed correctly?

If something is off, fix it (section 8) before continuing; the lookups and claim checks inherit every extraction error.

## 8. Fixing extraction by hand

`extraction.json` is plain JSON; edit it directly, then continue with the lookup.

- Wrong reference fields: correct `title`, `authors`, `year`, `doi` of the entry. Keep `raw`.
- Split or merged entries: edit the `references` list (keep `ref_id`s unique; renumber `number` fields for numeric styles) and fix the `ref_ids` of affected citations.
- Missed citation: add a citation object with a new `cite_id`, the `ref_ids`, and `sentence`/`clause`/`context` copied from the text.
- False citation (an exponent read as a superscript reference): delete the citation object.

Then rerun `lookup_references.py WORKDIR --only <changed ref_ids>`.

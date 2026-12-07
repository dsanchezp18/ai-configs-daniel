# Looking up references: sources, escalation and fallbacks

## Contents
1. What the script queries, and why
2. Reading lookup.json
3. Escalating a "not found" before calling it fabricated
4. When the script cannot reach the APIs
5. Recording manual checks (manual_lookup.json)
6. Special reference types
7. Privacy and politeness

## 1. What the script queries

`lookup_references.py` checks each reference by identifier first, then by search:

| source | used for | notes |
|---|---|---|
| Crossref `/works/{doi}` | resolving DOIs, metadata | the authority for most journal DOIs |
| Crossref `query.bibliographic` | matching a raw reference string | robust to formatting; always returns *something*, so scores matter |
| Crossref `/journals`, `/journals/{issn}/works` | the journal page-occupancy check for not-found articles | which articles really sit at the cited volume and pages |
| Crossref `filter=updates:{doi}` | retractions, corrections, expressions of concern | includes Retraction Watch data |
| doi.org content negotiation | DOIs from other agencies (DataCite, mEDRA, JaLC); 404 means the DOI is not registered | |
| OpenAlex | second opinion, `is_retracted`, open-access PDF links, abstracts, PMCID | |
| Semantic Scholar `search/match` | title matching, CS/ML venues, OA PDFs | rate limited without `S2_API_KEY` |
| Europe PMC | biomedical: PMID/PMCID, abstracts, "Retracted Publication" flags, preprints | NCBI E-utilities used only if Europe PMC is unreachable |
| arXiv API | arXiv IDs and title search | 1 request per 3 s |
| DataCite | datasets and software (Zenodo, figshare, Dryad) | |
| Open Library, Google Books | books | |
| URL + Wayback Machine | web pages | only status and title |

Scoring: title similarity (62%), first-author surname (23%), year (15%). `verified` needs title similarity of at least 0.85 and total of at least 0.80; `probable_match` at least 0.72/0.66. Below that the reference is `not_found` and the closest candidates are kept in `candidates` so you can see what nearly matched.

## 2. Reading lookup.json

For each `ref_id`:
- `status`: verified, probable_match, not_found, not_checked (web/software), lookup_failed (every source unreachable).
- `matched`: the merged record from all agreeing sources (DOI, PMID, PMCID, OA links). Null when not found.
- `discrepancies`: field-by-field differences with severity. `major`: wrong year (off by 2+), wrong first author, DOI that belongs to another work or is unregistered, wrong journal. `minor`: year off by one (online vs print), title wording, volume/issue/pages, incomplete author list. `info`: DOI exists but was not given; matched the preprint only.
- `retracted`, `expression_of_concern`, `corrected`, `notices`.
- `queries`: every query made and how many results it returned. Use it when reporting where you looked.

Treat a year off by one and title-case differences as minor. Treat a DOI that resolves to a different paper as major even if everything else is right: readers following the DOI land on the wrong work, and it is a common signature of fabricated or AI-generated references.

## 3. Escalating a "not found" before calling it fabricated

The databases above cover most journal articles, but miss many books, chapters, theses, reports, conference papers in some fields, non-English literature and very recent work. Before reporting a reference as possibly fabricated, try, in order, stopping when you find it:

1. Read the raw reference string yourself. Is the title garbled by extraction (merged with the next entry, missing words)? Fix the fields in `extraction.json` and rerun the lookup with `--only <ref_id>`.
2. Search the exact title in quotes with a web search tool, and once more with only the distinctive half of the title. Try Google Scholar results if they come up.
3. Search author surname plus distinctive title words plus year, without the title in quotes.
4. If a research-paper search tool is connected (for example Consensus `search`, a PubMed or bioRxiv connector), query it with the title.
5. For books: search by ISBN, or publisher catalog plus title. For theses: ProQuest/university repository plus author. For reports: the issuing organization's site.
6. Check the journal itself: does the volume/issue exist in that year, and does the page range belong to a different article? A real journal, plausible volume and pages, but no such article is the typical pattern of a fabricated reference. `lookup_references.py` does this for not-found journal articles through Crossref's journal endpoints (`/journals?query=` for the ISSN, then `/journals/{issn}/works` filtered to the cited year) and stores the result as `journal_check`: the articles whose pages overlap the cited range, and any articles that year with the cited first author. Read it before you search by hand. If the cited first author does have an article in that journal and year, the reference may be a garbled citation of that article rather than a fabrication; compare titles. Crossref's coverage of a journal can be patchy for older years and for journals that deposit few page numbers, so an empty `overlapping` list is weak evidence on its own.

Report what you found. If it truly cannot be found, say exactly where you looked ("Crossref, OpenAlex, Semantic Scholar, Europe PMC, arXiv, a quoted-title web search, and the journal's volume 18 contents; no such article"). Call it "not found" and "possibly fabricated" only when the pattern fits (plausible-looking details, nothing anywhere); otherwise "could not be located".

## 4. When the script cannot reach the APIs

If `lookup.json` lists `sources_unreachable` (network policy, proxy, offline), do not stop. Work through the references with whatever tools you have, in this order of preference:

1. A connected scholarly tool (for example Consensus `search` returns title, authors, year, journal and DOI; a PubMed connector returns PMIDs and abstracts; a bioRxiv connector covers preprints).
2. A web fetch tool on `https://api.crossref.org/works/<DOI>` or `https://api.openalex.org/works/doi:<DOI>` (the fetch tool may have different network access from the shell).
3. A web search for the title in quotes, then a fetch of the DOI landing page.

Check the same things the script would: does the work exist, do title/authors/year/venue match, does the DOI resolve to this work, is it retracted (search "retracted" plus the title, or look at the landing page banner). Record each result in `manual_lookup.json` so the report includes it. With many references and no API access, prioritize: first anything without a DOI, then anything whose details look odd, then a sample of the rest, and say in the report which were not checked.

If the user can change the network settings, tell them which hosts were blocked (they are listed in `sources_unreachable`) so a rerun can use the script.

## 5. Recording manual checks

`WORKDIR/manual_lookup.json` maps `ref_id` to an object that overrides fields of the script's result:

```json
{
  "r014": {
    "status": "verified",
    "confidence": "medium",
    "matched": {"title": "...", "authors": [{"family": "Smith", "given": "J."}], "year": "2019",
                "container": "Journal of X", "doi": "10.1234/abcd", "source": "web search + publisher page"},
    "discrepancies": [{"field": "year", "severity": "major", "claimed": "2018", "found": "2019",
                       "message": "Publication year is wrong."}],
    "retracted": false,
    "note": "Found on the publisher site; not indexed in Crossref.",
    "queries": [{"source": "web search", "query": "\"exact title\"", "status": 200, "results": 3}]
  }
}
```

Use the same status values and discrepancy format as the script. `build_report.py` merges this file over `lookup.json`.

If you obtained text for a reference by hand (full text or abstract), save it as `fulltext/<ref_id>.txt` or `fulltext/<ref_id>.abstract.txt` and add an entry to `fulltext_index.json`:

```json
"r014": {"ref_id": "r014", "level": "full_text", "source": "publisher page via web fetch", "path": "WORKDIR/fulltext/r014.txt"}
```

then rerun `prepare_verification.py` so the batch includes it.

## 6. Special reference types

- **Preprints**: if a published version exists (`published_version`), mention it as information. Check claims against the version cited, but note when the published version changed the result.
- **Conference papers (CS/ML)**: Crossref often lacks NeurIPS/ICML/ICLR papers. A match to the arXiv version is fine; the venue is reported as unconfirmed rather than wrong.
- **Software and datasets**: check the DOI or repository URL resolves and the name/version match. Zenodo and figshare DOIs are DataCite DOIs.
- **Websites, news, legislation, standards**: the script only checks the URL responds. Fetch the page and check the cited content is there; note the access date if given and use the Wayback link if the page is gone.
- **Books and chapters**: check the edition and year (reprints confuse years), the publisher, and for chapters that the chapter exists in that edited volume.
- **Group authors** ("WHO", "Open Science Collaboration"): matching treats them as literal names.
- **Non-English titles**: a reference may give a translated title; search the original language too.

## 7. Privacy and politeness

- The lookup sends only reference metadata (titles, surnames, years, identifiers), which is public information about published work. It never sends manuscript text. Keep it that way when working by hand: search for the cited work, not for sentences from the manuscript. Searching the manuscript's claims on the web (for example to find a better source) exposes unpublished text; ask the user first.
- Do not add the user's email to API requests unless they give it for that purpose (`--mailto` or `CITECHECK_MAILTO`). Without it the script still works, just in the slower public pools.
- The HTTP cache in `WORKDIR/cache/http` makes reruns free; use `--only` to recheck single references after edits.

# Verifying that a cited work supports the claim

This file is self-contained so it can be handed to a subagent along with one batch file.

## Contents
1. The job
2. What counts as evidence
3. Working through one batch
4. Deciding what the citation is supposed to support
5. Verdicts
6. Issue types
7. Common miscitation patterns, with examples
8. Writing the verdict
9. Verdict file format

## 1. The job

For each citation instance in the batch, decide whether the cited work actually supports the part of the manuscript sentence it is attached to, and back that decision with a passage from the cited work. You are a careful referee, not an advocate for the author or against them. Most citations in most manuscripts are fine; the value of the check is in finding the few that are not, without crying wolf on the rest.

## 2. What counts as evidence

Only text you retrieved from the cited work counts: the full text file, the abstract file, or text you fetched yourself during this task (publisher page, PMC, arXiv, a full-text tool). Your memory of a paper does not count, even for famous papers, because remembered details (numbers, populations, which paper said what) are exactly the kind of thing that drifts. Memory is useful for knowing where to look ("the replication rate is probably in the Results"), never as the basis of a verdict.

Evidence levels, recorded in every verdict:

| level | meaning |
|---|---|
| `full_text` | you read the relevant part of the full article |
| `abstract` | only the abstract was available |
| `metadata_only` | only title/venue; enough to see an obvious topic mismatch, nothing more |
| `none` | no text at all |

Abstracts are short. Their silence on a point means little, so with abstract-only evidence:
- use `supported` when the abstract states the claim;
- use `contradicted` when the abstract states something incompatible (different number, opposite direction, different population);
- use `not_supported` only for a clear topic mismatch (the paper is about something else entirely);
- otherwise use `unverifiable` and say what the abstract does and does not cover.

## 3. Working through one batch

The batch file lists references, each with its citation instances and `candidate_passages` ranked by keyword overlap. For each reference:

1. Read `reference_as_cited` and `matched_record`. If `lookup_status` is `probable_match`, keep in mind it may be the wrong paper. If `retracted` is true, that is already reported; still judge support, and add `retracted_source` to issue types.
2. For each instance, read `sentence` and `context` and decide what the citation is meant to support (section 4).
3. Read the candidate passages. They are a starting point, picked by word overlap, and may miss the best evidence (paraphrase, numbers written as words, tables). When none of them settles it, search the text file yourself: `python scripts/find_passages.py --text <text_path> --claim "<your restatement>"`, grep for key terms and numbers, and read the Results/Methods sections around any hit. Read enough surrounding text to be sure a passage means what it seems to mean (a sentence in the Introduction that cites other work is not the paper's own finding).
4. Before quoting, confirm the quote is verbatim: `python scripts/find_passages.py --text <text_path> --quote "<quote>"` must report `found: true`. If it does not, fix the quote.
5. Write the verdict.

If `text_path` is null but you have tools that can fetch the paper (a full-text tool, PubMed/Europe PMC, WebFetch on the DOI landing page or PMC), try one or two of them before settling for `unverifiable`. Save anything you fetch to `fulltext/<ref_id>.txt` so the next step can reuse it.

## 4. Deciding what the citation is supposed to support

The extraction gives `claim_clause` (the words between this citation and the previous one in the sentence), the whole `sentence`, and neighbouring sentences. The clause is a guess; use judgment:

- A citation at the end of a sentence normally supports the whole sentence. A citation in the middle supports the clause before it.
- Several works cited together (`co_cited`) may each support part of the claim. Judge whether this work supports at least the part it plausibly covers, and say which part. Do not mark a work `not_supported` just because it does not cover everything in a sentence that cites five works.
- Narrative citations ("Smith et al. (2019) showed that...") attribute the claim specifically to that work; hold them to that.
- "e.g.", "see", "reviewed in", "for a review": the work only needs to be an example of, or a review covering, the topic. A review supports a general statement even if it is not the primary source.
- Methods citations ("aligned with BWA [12]") support that the tool or method exists and is what that paper describes. Check that the cited paper introduces that tool/method (or the version used), not a different one by the same group.
- Data and software citations: check the dataset/software is the one described.
- Direct quotations: the quoted words must appear in the source, and a page locator, if given, should be plausible.
- Background statements of common knowledge cited to a textbook or review: lenient, as long as the source covers the topic.

## 5. Verdicts

| verdict | use when |
|---|---|
| `supported` | The source states or clearly demonstrates the claim, at the strength and scope the manuscript uses. |
| `partially_supported` | The source supports a weaker, narrower or partly different version: overstated certainty, broader population, one part of a compound claim, approximate numbers that the manuscript makes precise. |
| `not_supported` | You read the relevant parts and the source does not make or demonstrate this claim. Includes topic mismatch and misattribution. |
| `contradicted` | The source says something incompatible: different numbers, opposite direction of effect, a null result reported as positive, or it explicitly rejects the claim. |
| `unverifiable` | You could not check: no text, or abstract only and the abstract neither confirms nor contradicts. |

Calibrate confidence (`high`, `medium`, `low`) to how sure you are of the verdict, not of the paper's quality. A `contradicted` or `not_supported` verdict with `high` confidence should rest on full text and a clear passage; with abstract-only evidence, `medium` at most unless the abstract is explicit.

When a paper supports the claim only by citing someone else (the statement sits in its Introduction with a citation), use `supported` with issue `secondary_source`, and name the primary source if visible.

## 6. Issue types

Add any that apply (a list, possibly empty):

- `overstatement`: the manuscript is more certain, more general or stronger than the source ("proves" vs "suggests"; "all" vs "some").
- `causal_language`: causal wording for correlational/observational evidence.
- `scope_mismatch`: different population, species, cell type, setting, time period or condition (mice vs humans; in vitro vs in vivo; one country vs worldwide).
- `numeric_mismatch`: numbers, percentages, sample sizes, effect sizes or dates differ.
- `misattribution`: the claim is real but comes from a different work (often a work cited by this one, or a later/earlier paper by the same group).
- `wrong_paper_same_authors`: the authors are right but this is not their paper that shows it.
- `secondary_source`: the source only repeats the claim, citing others.
- `cherry_picking`: a subsidiary or exploratory result is presented as the paper's conclusion, or the paper's overall conclusion points the other way.
- `outdated`: the source has been superseded or corrected (only if the text or notices show it).
- `retracted_source`: the source is retracted.
- `quote_mismatch`: quoted words are not in the source, or are altered.
- `wrong_locator`: the page, figure or section given does not contain the material.
- `method_mismatch`: the cited method/tool paper is not the method described.

## 7. Common miscitation patterns, with examples

These are the patterns worth actively looking for. Each example shows the manuscript claim, what the source says, and the verdict.

**Wrong number.** Claim: "only 23% of replications produced significant results (OSC 2015)". Source: "Thirty-six percent of replications had statistically significant results". Verdict `contradicted`, `numeric_mismatch`. Numbers written as words, numbers in tables and rounded figures are easy to miss; search for both forms.

**Misattributed finding.** Claim: "Ioannidis (2005) replicated 100 psychology studies". Source: a modeling essay that replicated nothing. Verdict `not_supported`, `misattribution`, and name the likely right source if you know it from the batch or the text (here, the Open Science Collaboration paper), phrased as a suggestion.

**Overstatement.** Claim: "X causes Y (Lee 2020)". Source: "X was associated with Y in a cross-sectional sample". Verdict `partially_supported`, `causal_language`.

**Scope creep.** Claim: "the drug reduces mortality in older adults". Source: a trial in adults 18 to 65, or a mouse study. Verdict `partially_supported` or `not_supported`, `scope_mismatch`.

**Compound claim.** Claim: "the method is fast and more accurate than all alternatives [4]". Source shows speed only. Verdict `partially_supported`; explain which half.

**Citation to the wrong paper by the right authors.** The group has several similar papers; the cited one is about something adjacent. Verdict `not_supported`, `wrong_paper_same_authors`.

**Reviewing the literature through a secondary source.** The claim appears in the cited paper's Introduction, with its own citation. Verdict `supported`, `secondary_source`.

**Retracted source used as evidence.** Claim relies on a retracted paper as if valid. Add `retracted_source`. If the manuscript cites it explicitly to discuss the retraction or the history of the claim ("early reports, since retracted, ..."), say that this use is legitimate in the explanation.

**Fine.** Most citations. Claim: "DESeq2 was used for differential expression (Love 2014)"; the cited paper introduces DESeq2. Verdict `supported`, high confidence, short quote, done. Do not invent subtle problems to seem thorough.

## 8. Writing the verdict

- `explanation`: one to three plain sentences: what the source says relative to the claim. Specific, no hedging filler. Example: "The paper reports 36% of replications significant, not 23%; 97% of originals were significant."
- `evidence_quote`: the single most relevant verbatim passage, ideally under 60 words. For `unverifiable`, null. For `not_supported`, quote the passage closest to the claim that shows what the paper actually says (or null if nothing is close).
- `evidence_location`: section heading, page, or "Abstract".
- `suggested_fix`: for anything other than `supported`, a concrete edit: corrected number, softened wording, a better-matched citation (only if visible in your evidence), or "cite the primary source". Keep the author's meaning where possible.

## 9. Verdict file format

Write a JSON list to the batch's `verdicts_file` (for example `WORKDIR/verify/verdicts_03.json`), one object per citation instance per reference:

```json
[
  {
    "cite_id": "c0004",
    "ref_id": "r008",
    "verdict": "contradicted",
    "issue_types": ["numeric_mismatch"],
    "evidence_level": "full_text",
    "confidence": "high",
    "evidence_quote": "Thirty-six percent of replications had statistically significant results",
    "evidence_location": "Results",
    "explanation": "The manuscript says 23%; the source reports 36% of replications significant (97% of originals).",
    "suggested_fix": "Change 23% to 36%."
  }
]
```

Every instance in the batch needs exactly one verdict object. Allowed values: verdict in {supported, partially_supported, not_supported, contradicted, unverifiable}; evidence_level in {full_text, abstract, metadata_only, none}; confidence in {high, medium, low}. When finished, report back a one-line tally (counts per verdict) and list any `contradicted` or `not_supported` cite_ids.

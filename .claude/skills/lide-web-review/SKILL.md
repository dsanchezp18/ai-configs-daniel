---
name: lide-web-review
description: Review and verify live content on elquantificador.blog and laboratoriolide.org. Use when the user asks whether an El Quantificador or LIDE article, visualization, announcement, page, program, person, link, or other website content exists, has been published, is current, is internally consistent, or needs cross-checking against a tracker, Drive file, social post, or prior claim. Also use for website audits, publication-status checks, broken-link/content checks, and comparisons between planned/internal content and what is actually live.
---

# LIDE Web Review

Treat the live websites as authoritative for what is actually published online:

- El Quantificador: `https://elquantificador.blog`
- Laboratorio LIDE: `https://laboratoriolide.org`

Use internal trackers, Google Drive, social media, and search-engine indexes only as supporting evidence unless the user explicitly defines another source of truth.

## Core workflow

1. Identify which site and content set the request concerns.
2. Browse the live site directly before relying on search-engine snippets or third-party mirrors.
3. Use site-restricted web search to discover candidate pages when the exact URL is unknown.
4. Open the relevant live pages and verify the requested facts from page content, metadata, dates, authors, titles, links, or navigation.
5. When checking completeness, build the expected set from the user's source of truth, such as a winner list or Drive tracker, then match every expected item against the live site one by one.
6. Report exact matches, missing items, ambiguous matches, and stale internal records separately.

## Publication-status rules

- Consider an item **published** when a corresponding live page exists on the relevant site and the page contains enough matching information to identify the item confidently.
- Match using more than one signal when possible: title/topic, author, date, unique wording, chart subject, or slug.
- Do not conclude that an item is unpublished merely because Google/Bing does not return it.
- Do not use an internal `Publicado`/`En progreso` field as evidence of live publication unless the user explicitly asks only about tracker status.
- If the site is reachable but search results are incomplete, inspect relevant index, archive, category, author, or recent-post pages directly.
- If a page has moved or redirects, treat the current canonical live page as the publication.
- If the website contradicts an internal tracker, state that the tracker is stale rather than downgrading the live publication.

## Review modes

### Verify one item

Confirm whether a specific article, visualization, announcement, person, program, or page is live. Return the canonical page title, publication/update date when available, and direct link.

### Verify a complete set

For lists such as Ecuador Quantificado winners:

1. Obtain the full expected list from the user or connected internal source.
2. Search the live site for every item individually.
3. Do not stop after finding a sample.
4. Return a compact reconciliation table with expected item, live status, matching page, and any discrepancy.
5. State the final count explicitly, for example `8/8 published`.

### Audit content quality

When asked to review a site or section, check only dimensions relevant to the request, such as:

- broken or incorrect links
- missing pages or publication gaps
- title/author/date inconsistencies
- outdated program or eligibility wording
- navigation or discoverability problems
- duplicated or contradictory content
- obvious copy/grammar problems
- stale contact information or calls to action

Separate factual defects from editorial suggestions.

### Reconcile with internal sources

When the user asks to compare the websites against Google Drive, Sheets, Notion, or another connected source:

- Read the connected source first to establish the expected records.
- Verify each record against the live website.
- Prefer the live website for the question "has this been published?"
- Prefer the internal source for workflow-only fields such as replication status, assigned owner, or pending approval.
- Never silently overwrite one source's meaning with another's.

## Web-search discipline

Prefer queries scoped to the owned domains, for example:

- `site:elquantificador.blog <author or topic>`
- `site:laboratoriolide.org <program or phrase>`

Then open the actual result page. Search snippets are discovery aids, not final evidence.

If the user asks for the latest state, browse fresh in the current turn. Do not rely on remembered publication status.

## Output

Default to a short answer with the conclusion first. For multi-item checks, use one compact table. Cite the live pages that establish publication or content status. Mention internal-source discrepancies only when they matter to the user's decision.

Be precise about uncertainty:

- `Published` means verified on the live site.
- `Not found` means not found after direct site inspection and site-restricted search, not automatically unpublished.
- `Tracker stale` means the live site and internal workflow record disagree.

"""Citation detection for *rendered* text (PDF, Word without reference-manager fields,
plain text): reference-section splitting, free-text reference parsing, and in-text
citation detection for numeric and author-year styles.

Everything here is heuristic. The extraction report records what was guessed so that
Claude can spot-check it before lookups run.
"""

from __future__ import annotations

import re

from cc_common import (YEAR_RE, find_arxiv, find_doi, find_pmcid,
                       find_pmid, parse_person, same_surname, URL_RE, ISBN_RE)

REF_HEADING_RE = re.compile(
    r"^\s*(?:\d+\.?\s*|[IVX]+\.\s*)?(references(?: and notes)?|bibliography|literature cited|works cited|"
    r"reference list|cited literature|references cited|literature|sources)\s*:?\s*$",
    re.I,
)
END_OF_REFS_RE = re.compile(
    r"^\s*(?:\d+\.?\s*)?(appendix|appendices|supplementary (?:material|information|figures|tables)|"
    r"supporting information|figure legends|figure captions|tables?|acknowledg(?:e)?ments?|author contributions|"
    r"competing interests|data availability|funding|extended data)\b.*$",
    re.I,
)

# ---------------------------------------------------------------------------
# Reference section handling
# ---------------------------------------------------------------------------


def find_reference_section(lines: list[str]) -> tuple[int, int] | None:
    """Return (start, end) line indices of the reference list body, or None.

    Uses the *last* matching heading, since 'References' may also appear in a TOC.
    """
    idx = [i for i, ln in enumerate(lines) if REF_HEADING_RE.match(ln.strip()) and len(ln.strip()) < 40]
    if not idx:
        return None
    start = idx[-1] + 1
    # If the last heading leaves almost nothing after it, try the previous one.
    if len(lines) - start < 3 and len(idx) > 1:
        start = idx[-2] + 1
    end = len(lines)
    for j in range(start + 3, len(lines)):
        if END_OF_REFS_RE.match(lines[j].strip()) and len(lines[j].strip()) < 60:
            end = j
            break
    return start, end


_NUM_START = re.compile(r"^\s*(?:\[(\d{1,4})\]|(\d{1,4})\.(?=\s)|(\d{1,4})\)(?=\s)|(\d{1,4})\s(?=[A-ZÀ-ſ]))")
_AUTHOR_START = re.compile(
    r"^\s*(?:(?:van|von|de|der|den|du|di|da|la|le|Van|Von|De|Du|Di|Da|La|Le)\s+)?"
    r"[A-ZÀ-Þ][\w'’\-]+(?:\s[A-ZÀ-Þ][\w'’\-]+)?,?\s+(?:[A-Z]\.|[A-Z]{1,3}\b|[A-Z][a-z]+,)"
)

# "Open Science Collaboration (2015)." / "World Health Organization. (2020)."
_GROUP_START = re.compile(r"^\s*[A-Z][\w&,.\- ]{2,90}?\.?\s\((?:1[5-9]\d\d|20\d\d)[a-z]?(?:, [A-Z][a-z]+(?: \d{1,2})?)?\)")


def split_reference_entries(lines: list[str], x0s: list[float] | None = None,
                            gaps: list[float | None] | None = None) -> list[str]:
    """Split the lines of a reference section into individual entries.

    Strategy, in order: numbered entries; blank-line separated entries; extra
    vertical space between entries (PDF, when line positions are known); hanging
    indent (when x positions are known and indents differ); author-at-line-start
    heuristic.
    """
    lines = [ln.rstrip() for ln in lines]
    nonblank = [ln for ln in lines if ln.strip()]
    if not nonblank:
        return []

    def _join(chunk: list[str]) -> str:
        out = ""
        for ln in chunk:
            ln = ln.strip()
            if not ln:
                continue
            if out.endswith("-") and ln[:1].islower() and out[-2:-1].islower():
                out = out[:-1] + ln
            elif out.endswith("-") and ln[:1].islower():
                out += ln  # keep the hyphen: "RNA-" + "seq"
            elif out.endswith(("/", "doi.org/")):
                out += ln
            else:
                out = (out + " " + ln).strip()
        return out

    # 1. Numbered.
    numbered = [ln for ln in nonblank if _NUM_START.match(ln)]
    if len(numbered) >= max(3, 0.3 * len(nonblank)):
        entries, cur = [], []
        expected = None
        for ln in lines:
            m = _NUM_START.match(ln)
            num = int(next(g for g in m.groups() if g)) if m else None
            if m and (expected is None or num == expected or (cur and num == expected)):
                if cur:
                    entries.append(_join(cur))
                cur = [ln]
                expected = num + 1
            elif m and expected is not None and abs(num - expected) <= 2:
                if cur:
                    entries.append(_join(cur))
                cur = [ln]
                expected = num + 1
            else:
                cur.append(ln)
        if cur:
            entries.append(_join(cur))
        return [e for e in entries if len(e) > 10]

    # 2. Blank-line separated (common in Word documents and pdftotext output).
    blocks, cur = [], []
    for ln in lines:
        if not ln.strip():
            if cur:
                blocks.append(cur)
                cur = []
        else:
            cur.append(ln)
    if cur:
        blocks.append(cur)
    if len(blocks) >= 3 and sum(len(b) for b in blocks) / len(blocks) < 6:
        return [_join(b) for b in blocks if len(_join(b)) > 10]

    # 3a. Vertical gaps: entries separated by paragraph spacing.
    if gaps and len(gaps) == len(lines):
        known = sorted(g for g in gaps if g is not None and g > 0)
        if len(known) >= 6:
            base = known[len(known) // 4]  # a typical within-entry line step
            big = [g for g in known if g > 1.25 * base]
            if 0.15 * len(known) <= len(big) <= 0.8 * len(known):
                entries, cur = [], []
                for g, ln in zip(gaps, lines):
                    if not ln.strip():
                        continue
                    starts = g is not None and g > 1.25 * base
                    # A page break (g is None) starts an entry only if the line looks like one.
                    if g is None and cur and _AUTHOR_START.match(ln):
                        starts = True
                    if starts and cur:
                        entries.append(_join(cur))
                        cur = [ln]
                    else:
                        cur.append(ln)
                if cur:
                    entries.append(_join(cur))
                if len(entries) >= 3:
                    return [e for e in entries if len(e) > 10]

    # 3b. Hanging indent (only when there really are two indent levels).
    if x0s and len(x0s) == len(lines):
        xs = sorted(x for x, ln in zip(x0s, lines) if ln.strip())
        if xs and xs[-1] - xs[0] > 6 and sum(1 for x in xs if x - xs[0] > 6) >= 0.15 * len(xs):
            left = xs[0]
            entries, cur = [], []
            for x, ln in zip(x0s, lines):
                if not ln.strip():
                    continue
                if abs(x - left) < 2.5 and cur:
                    entries.append(_join(cur))
                    cur = [ln]
                else:
                    cur.append(ln)
            if cur:
                entries.append(_join(cur))
            if len(entries) >= 3:
                return [e for e in entries if len(e) > 10]

    # 4. A new entry starts when a line looks like "Surname, I." and the previous
    #    line ended an entry (period, digit, DOI or URL).
    entries, cur = [], []
    for ln in nonblank:
        prev = cur[-1].strip() if cur else ""
        ends = bool(re.search(r"(\.|\d|\)|[a-z0-9]/\S+)$", prev))
        if cur and (_AUTHOR_START.match(ln) or _GROUP_START.match(ln)) and ends:
            entries.append(_join(cur))
            cur = [ln]
        else:
            cur.append(ln)
    if cur:
        entries.append(_join(cur))
    return [e for e in entries if len(e) > 10]


# ---------------------------------------------------------------------------
# Free-text reference parsing
# ---------------------------------------------------------------------------


def _split_authors(s: str) -> list[dict]:
    s = re.sub(r"\bet al\.?", "", s).strip(" ,.;")
    s = re.sub(r"\s*(?:,\s*)?(?:&|\band\b)\s*", ", ", s)
    toks = [t.strip() for t in s.split(",") if t.strip()]
    names: list[str] = []
    for t in toks:
        # A token of only initials ("J. A." / "J.-P." / "JA") attaches to the previous surname.
        if names and re.fullmatch(r"(?:[A-Z]\.?\s?-?)+|(?:[A-Z][a-z]?\.\s?)+", t) and "," not in names[-1]:
            names[-1] = names[-1] + ", " + t
        else:
            names.append(t)
    out = []
    for n in names[:60]:
        if len(n) > 60 or not re.search(r"[A-Za-z]", n):
            continue
        words = n.split()
        if len(words) >= 3 and not re.search(r"\b[A-Z]\.|\b[A-Z]{1,3}$", n):
            out.append({"family": n, "given": "", "literal": True})  # group author
            continue
        out.append(parse_person(n))
    return out


# End of a title: sentence punctuation, then a capitalized word, a number, or a
# venue whose name starts in lower case.
_TITLE_END = re.compile(r"(?<=[.?!])\s+(?=[A-Z0-9]|(?:bioRxiv|medRxiv|arXiv|eLife|iScience|eNeuro|mBio|mSystems|mSphere|npj|eClinicalMedicine|eBioMedicine)\b)")


def parse_reference_string(s: str) -> dict:
    """Best-effort field extraction from one formatted reference string."""
    raw = re.sub(r"\s+", " ", s).strip()
    ref: dict = {"raw": raw, "source": "reference_list"}
    m = _NUM_START.match(raw)
    body = raw
    if m:
        ref["number"] = int(next(g for g in m.groups() if g))
        body = raw[m.end():].strip()
    ref["doi"] = find_doi(body)
    ref["arxiv"] = find_arxiv(body)
    ref["pmid"] = find_pmid(body)
    ref["pmcid"] = find_pmcid(body)
    im = ISBN_RE.search(body)
    if im:
        ref["isbn"] = im.group(1)
    um = URL_RE.search(body)
    if um and "doi.org" not in um.group(0):
        ref["url"] = um.group(0).rstrip(".,;")
    # Strip identifiers before field heuristics.
    core = re.sub(r"(?:https?://)?(?:dx\.)?doi\.org/\S+|\bdoi:\s*\S+|https?://\S+|\bPMID:?\s*\d+|\bPMCID:?\s*PMC\d+", "", body, flags=re.I).strip()

    title = None
    authors_part = None
    year = None
    container = None

    q = re.search(r"[“\"](.+?)[,.]?[”\"]", core)
    if q and len(q.group(1)) > 8:  # IEEE / Chicago: quoted title
        title = q.group(1).strip(" ,.")
        authors_part = core[: q.start()].strip(" ,.")
        rest = core[q.end():]
        container = re.split(r",|\.\s", rest.strip(" ,."))[0].strip() or None
    else:
        ym = re.search(r"\(\s*((?:1[5-9]\d\d|20\d\d)[a-z]?|n\.d\.|in press)[^)]*\)\.?", core)
        if ym and ym.start() < 0.6 * len(core):  # APA / Harvard with parentheses
            year = ym.group(1)
            authors_part = core[: ym.start()].strip(" ,.")
            after = core[ym.end():].strip()
            parts = re.split(_TITLE_END, after, maxsplit=1)
            title = parts[0].strip(" .") if parts else None
            if len(parts) > 1:
                container = re.split(r",\s*\d|\.\s|,\s*vol", parts[1])[0].strip(" ,.") or None
        else:
            # Vancouver / Nature: "Authors. Title. Journal Year;..." Authors end at the first
            # ". " that follows an initial or an "et al".
            # The title may start in lower case (edgeR, limma, kallisto); name particles may not.
            am = re.search(r"^(.{3,600}?(?:\b[A-Z]{1,3}|[A-Z]\.|et al\.?))\.\s+"
                           r"(?=[A-Z0-9“\"']|(?!(?:van|von|de|der|den|du|di|da|la|le|et|and)\b)[a-z]+[\w-]*[\s:])", core)
            if not am:
                am = re.search(r"^(.{3,400}?[a-z])\.\s+(?=[A-Z])", core)
            if am:
                authors_part = am.group(1)
                after = core[am.end():]
                parts = re.split(_TITLE_END, after, maxsplit=1)
                title = parts[0].strip(" .")
                if len(parts) > 1:
                    container = re.split(r"[.;,]\s|\s\d", parts[1])[0].strip(" ,.") or None
            else:
                title = core[:200]
    if not year:
        yrs = YEAR_RE.findall(core)
        if yrs:
            # Prefer a year in parentheses or after a semicolon/at the end.
            pm = re.search(r"\((1[5-9]\d\d|20\d\d)\)", core) or re.search(r"\b(1[5-9]\d\d|20\d\d)\s*[;:]", core)
            year = pm.group(1) if pm else yrs[0][0]
    if year:
        ref["year_label"] = year
        ym2 = re.match(r"(\d{4})", year)
        ref["year"] = ym2.group(1) if ym2 else None
    if authors_part:
        ref["authors"] = _split_authors(authors_part)
    if title:
        ref["title"] = title
    if container:
        ref["container"] = container
    vm = re.search(r"\b(\d{1,4})\s*\((\d{1,4}[\-–]?\d*)\)\s*[:,]\s*([A-Za-z]?\d+(?:\s*[\-–]\s*[A-Za-z]?\d+)?)", core)
    if vm:
        ref["volume"], ref["issue"], ref["pages"] = vm.group(1), vm.group(2), vm.group(3).replace("–", "-")
    else:  # Vancouver without an issue: "2016;3:160018" / "2010;1:1-2"
        vm = re.search(r"\b(?:1[5-9]\d\d|20\d\d)[a-z]?\s*;\s*(\d{1,4})\s*:\s*([A-Za-z]?\d+(?:\s*[\-–]\s*[A-Za-z]?\d+)?)", core)
        if vm:
            ref["volume"], ref["pages"] = vm.group(1), vm.group(2).replace("–", "-")
    return {k: v for k, v in ref.items() if v not in (None, "", [])}


# ---------------------------------------------------------------------------
# In-text citation detection
# ---------------------------------------------------------------------------

_NAME = r"(?:(?:van|von|de|der|den|du|di|da|la|le|Van|Von|De|Du|Di|Da|La|Le|Mc|O')\s?){0,2}[A-ZÀ-Þ][\w'’\-]*[a-zß-ÿ][\w'’\-]*"
_AUTH = rf"{_NAME}(?:\s+et\s+al\.?|(?:,\s*{_NAME})*,?\s+(?:and|&)\s+{_NAME})?"
_YEAR = r"(?:1[6-9]\d\d|20\d\d)[a-z]?|n\.d\.|in press|forthcoming"
_YEARS = rf"(?:{_YEAR})(?:\s*,\s*(?:{_YEAR}))*"

PAREN_RE = re.compile(r"\(([^()]{3,400})\)")
ITEM_RE = re.compile(rf"(?P<pre>(?:e\.g\.,?|i\.e\.,?|see(?: also)?|cf\.|reviewed in|for (?:a )?review,? see|as in|but see)\s+)?"
                     rf"(?P<auth>{_AUTH}),?\s+(?P<years>{_YEARS})(?P<loc>,\s*(?:p|pp|ch|chap|sec|fig)\.?\s*[\w\-–]+)?")
NARRATIVE_RE = re.compile(rf"(?P<auth>{_AUTH})(?:’s|'s)?\s*\(\s*(?P<years>{_YEARS})(?P<loc>,\s*[^)]*)?\)")
BRACKET_NUM_RE = re.compile(r"\[(\s*\d{1,4}[a-z]?(?:\s*(?:,|;|–|-|—|−)\s*\d{1,4}[a-z]?)*\s*)\]")
PAREN_NUM_RE = re.compile(r"\((\s*\d{1,4}(?:\s*(?:,|–|-|—)\s*\d{1,4})*\s*)\)")


def expand_numeric(s: str) -> list[int]:
    nums: list[int] = []
    for part in re.split(r"[,;]", s):
        part = part.strip()
        if not part:
            continue
        rm = re.match(r"^(\d+)[a-z]?\s*[\-–—−]\s*(\d+)[a-z]?$", part)
        if rm:
            a, b = int(rm.group(1)), int(rm.group(2))
            if 0 < b - a < 200:
                nums.extend(range(a, b + 1))
            else:
                nums.extend([a, b])
        else:
            dm = re.match(r"^(\d+)", part)
            if dm:
                nums.append(int(dm.group(1)))
    return nums


def _parse_auth(auth: str) -> dict:
    etal = bool(re.search(r"et\s+al", auth))
    a = re.sub(r"\s+et\s+al\.?", "", auth)
    names = [n.strip() for n in re.split(r",\s*|\s+(?:and|&)\s+", a) if n.strip()]
    return {"surnames": names, "et_al": etal}


def detect_author_year(text: str) -> list[dict]:
    """Find author-year citations. Returns dicts with span, marker and items."""
    found = []
    taken: list[tuple[int, int]] = []
    for pm in PAREN_RE.finditer(text):
        inner = pm.group(1)
        if not re.search(_YEAR, inner):
            continue
        items = []
        for part in re.split(r";", inner):
            im = ITEM_RE.search(part)
            if not im:
                continue
            pa = _parse_auth(im.group("auth"))
            for y in re.split(r"\s*,\s*", im.group("years")):
                items.append({"surnames": pa["surnames"], "et_al": pa["et_al"], "year": y.strip(),
                              "prenote": (im.group("pre") or "").strip() or None,
                              "locator": (im.group("loc") or "").strip(", ") or None})
        if items:
            found.append({"start": pm.start(), "end": pm.end(), "marker": pm.group(0), "style": "author-year", "items": items})
            taken.append((pm.start(), pm.end()))
    for nm in NARRATIVE_RE.finditer(text):
        if any(a <= nm.start() < b for a, b in taken):
            continue
        # Avoid capturing sentence-initial words like "However, Smith (2019)".
        auth = nm.group("auth")
        pa = _parse_auth(auth)
        items = [{"surnames": pa["surnames"], "et_al": pa["et_al"], "year": y.strip(), "narrative": True,
                  "locator": (nm.group("loc") or "").strip(", ") or None}
                 for y in re.split(r"\s*,\s*", nm.group("years"))]
        found.append({"start": nm.start(), "end": nm.end(), "marker": nm.group(0), "style": "author-year", "items": items})
    found.sort(key=lambda d: d["start"])
    return found


def detect_numeric(text: str, max_ref: int | None = None, allow_paren: bool = False) -> list[dict]:
    found = []
    pats = [BRACKET_NUM_RE] + ([PAREN_NUM_RE] if allow_paren else [])
    for rx in pats:
        for m in rx.finditer(text):
            nums = expand_numeric(m.group(1))
            if not nums:
                continue
            # A number a little past the end of the reference list is still a
            # citation (to a missing entry, which is worth reporting); far past it,
            # the bracket is probably something else.
            if max_ref and any(n > max_ref + max(5, max_ref // 5) for n in nums):
                continue
            # Skip things that look like years or intervals such as [0, 1].
            if any(n >= 1500 for n in nums) or (0 in nums):
                continue
            found.append({"start": m.start(), "end": m.end(), "marker": m.group(0), "style": "numeric", "numbers": nums})
    found.sort(key=lambda d: d["start"])
    return found


def match_author_year(item: dict, refs: list[dict]) -> tuple[list[str], str | None]:
    """Match one author-year item to reference ids.

    Returns (ref_ids, problem) where problem is None, 'year_mismatch:<ref_id>:<year>',
    'ambiguous' or 'unmatched'.
    """
    if not item.get("surnames"):
        return [], "unmatched"
    first = item["surnames"][0]
    year = item.get("year", "")
    ynum = re.match(r"(\d{4})", year)
    ynum = ynum.group(1) if ynum else year
    suffix = year[4:5] if ynum and len(year) > 4 else ""
    same_name = [r for r in refs if r.get("authors") and same_surname(r["authors"][0].get("family"), first)]
    if len(item["surnames"]) >= 2 and not item.get("et_al"):
        two = [r for r in same_name if len(r.get("authors", [])) >= 2 and same_surname(r["authors"][1].get("family"), item["surnames"][1])]
        same_name = two or same_name
    hits = [r for r in same_name if (r.get("year") or "") == ynum or (r.get("year_label") or "").startswith(year)]
    if not hits and ynum in ("n.d.", "in press", "forthcoming"):
        hits = [r for r in same_name if not r.get("year")]
    if len(hits) > 1 and suffix:
        labeled = [r for r in hits if (r.get("year_label") or "").endswith(suffix)]
        if labeled:
            hits = labeled
        else:
            idx = ord(suffix) - ord("a")
            hits = [hits[idx]] if 0 <= idx < len(hits) else hits
    if len(hits) == 1:
        return [hits[0]["ref_id"]], None
    if len(hits) > 1:
        return [h["ref_id"] for h in hits], "ambiguous"
    if same_name:
        r = same_name[0]
        return [r["ref_id"]], f"year_mismatch:{r['ref_id']}:{r.get('year')}"
    return [], "unmatched"

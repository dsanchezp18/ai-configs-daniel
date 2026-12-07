"""Shared helpers for the citation-checker scripts.

Only the Python standard library is required here. Everything that touches the
network lives in lookup_references.py and fetch_fulltext.py.
"""

from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

# ---------------------------------------------------------------------------
# Identifier patterns
# ---------------------------------------------------------------------------

DOI_RE = re.compile(r"\b(10\.\d{4,9}/[^\s\"<>{}]+)", re.I)
ARXIV_NEW_RE = re.compile(r"(?:arxiv[:\s/]*|arxiv\.org/(?:abs|pdf)/)(\d{4}\.\d{4,5})(v\d+)?", re.I)
ARXIV_OLD_RE = re.compile(r"(?:arxiv[:\s/]*|arxiv\.org/(?:abs|pdf)/)([a-z\-]+(?:\.[A-Z]{2})?/\d{7})(v\d+)?", re.I)
PMID_RE = re.compile(r"\bPMID:?\s*(\d{5,9})\b", re.I)
PMCID_RE = re.compile(r"\b(PMC\d{5,9})\b", re.I)
ISBN_RE = re.compile(r"\bISBN(?:-1[03])?:?\s*([0-9Xx][0-9Xx\- ]{8,16}[0-9Xx])\b")
URL_RE = re.compile(r"https?://[^\s<>\"\]\)]+", re.I)
YEAR_RE = re.compile(r"\b(1[5-9]\d\d|20\d\d)([a-z])?\b")


def clean_doi(doi: str | None) -> str | None:
    """Normalize a DOI string: strip resolver prefixes and trailing punctuation."""
    if not doi:
        return None
    d = doi.strip()
    d = re.sub(r"^(?:https?://)?(?:dx\.)?doi\.org/", "", d, flags=re.I)
    d = re.sub(r"^doi:\s*", "", d, flags=re.I)
    d = d.strip().rstrip(".,;:)]}>'\"")
    # Balanced parentheses are legal inside DOIs (e.g. S0140-6736(97)11096-0).
    while d.endswith(")") and d.count("(") < d.count(")"):
        d = d[:-1]
    m = DOI_RE.search(d)
    if not m:
        return None
    d = m.group(1).rstrip(".,;:")
    while d.endswith(")") and d.count("(") < d.count(")"):
        d = d[:-1]
    return d.lower()


def find_doi(text: str) -> str | None:
    if not text:
        return None
    m = DOI_RE.search(text)
    return clean_doi(m.group(1)) if m else None


def find_arxiv(text: str) -> str | None:
    if not text:
        return None
    for rx in (ARXIV_NEW_RE, ARXIV_OLD_RE):
        m = rx.search(text)
        if m:
            return m.group(1)
    m = re.search(r"\b10\.48550/arxiv\.(\d{4}\.\d{4,5})", text, re.I)
    return m.group(1) if m else None


def find_pmid(text: str) -> str | None:
    m = PMID_RE.search(text or "")
    return m.group(1) if m else None


def find_pmcid(text: str) -> str | None:
    m = PMCID_RE.search(text or "")
    return m.group(1).upper() if m else None


# ---------------------------------------------------------------------------
# Text normalization and similarity
# ---------------------------------------------------------------------------

_LATEX_ACCENTS = {
    r"\\['`^\"~=.uvHcdbkr]\s*\{?([A-Za-z])\}?": r"\1",
    r"\\(?:ss)\b": "ss",
    r"\\(?:o|O|l|L|i|j)\b": "",
    r"\\(?:ae|AE)\b": "ae",
    r"\\(?:oe|OE)\b": "oe",
    r"\\&": "&",
}

STOPWORDS = set(
    """a an the of and or in on for to with by from at as is are was were be been being this that these
    those it its into over under via using use used vs versus than then their there our we us you your
    can may might will would should could not no nor do does did have has had which who whom whose
    what when where why how also such both each more most other some any all between among within without
    about after before during per et al""".split()
)


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def delatex(s: str) -> str:
    """Remove the LaTeX markup most often found inside BibTeX field values."""
    if not s:
        return ""
    for pat, rep in _LATEX_ACCENTS.items():
        s = re.sub(pat, rep, s)
    s = re.sub(r"\\(?:textit|textbf|emph|textsc|textrm|textsf|texttt|mathrm|mathit|mbox|text)\s*\{([^{}]*)\}", r"\1", s)
    s = re.sub(r"\$([^$]*)\$", r"\1", s)
    s = re.sub(r"\\[a-zA-Z]+\*?", " ", s)
    s = s.replace("{", "").replace("}", "").replace("~", " ")
    s = s.replace("--", "-")
    return re.sub(r"\s+", " ", s).strip()


def norm_text(s: str) -> str:
    """Lowercase, strip accents/markup/punctuation, collapse whitespace."""
    if not s:
        return ""
    s = delatex(s)
    s = re.sub(r"<[^>]+>", " ", s)  # JATS / HTML tags in Crossref titles
    s = strip_accents(s).lower()
    s = s.replace("&", " and ")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def tokens(s: str, drop_stop: bool = True) -> list[str]:
    toks = norm_text(s).split()
    if drop_stop:
        toks = [t for t in toks if t not in STOPWORDS]
    return toks


def title_similarity(a: str | None, b: str | None) -> float:
    """Similarity in [0,1] that tolerates subtitles, casing and punctuation.

    Takes the best of: full-string sequence ratio, token-set Jaccard, and a
    containment score (one title is a prefix/substring of the other, which is
    common when a subtitle is dropped).
    """
    if not a or not b:
        return 0.0
    na, nb = norm_text(a), norm_text(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    seq = SequenceMatcher(None, na, nb).ratio()
    ta, tb = set(tokens(a)), set(tokens(b))
    jac = len(ta & tb) / len(ta | tb) if ta and tb else 0.0
    contain = 0.0
    short, long_ = (na, nb) if len(na) <= len(nb) else (nb, na)
    if len(short) >= 20 and (long_.startswith(short) or short in long_):
        contain = 0.92
    # The main title before a colon often matches on its own.
    def main_title(t):
        t = re.sub(r"<[^>]+>", "", delatex(t)).strip()
        t = re.sub(r"^[\w.-]+/(?=[\w.-]+)", "", t)  # Zenodo GitHub releases: "owner/repo: v1.0"
        t = re.sub(r"[:,]?\s*v?\d+(?:\.\d+)+\s*$", "", t)
        return norm_text(re.split(r"[:?]|\.\s", t)[0])

    def full_clean(t):
        t = re.sub(r"<[^>]+>", "", delatex(t)).strip()
        t = re.sub(r"^[\w.-]+/(?=[\w.-]+)", "", t)
        return norm_text(re.sub(r"[:,]?\s*v?\d+(?:\.\d+)+\s*$", "", t))

    main_a, main_b = main_title(a), main_title(b)
    main = 0.0
    if main_a and main_a == main_b:
        if len(main_a) >= 20:
            main = 0.9
        elif len(main_a) >= 4 and main_a in (full_clean(a), full_clean(b)):
            # One title is only the short main title ("ggplot2"), the other adds a subtitle.
            main = 0.85
    return max(seq, jac, contain, main)


def surname_key(name: str | None) -> str:
    """Normalize an author's family name for comparison."""
    if not name:
        return ""
    n = strip_accents(delatex(name)).lower()
    n = re.sub(r"[^a-z\- ']", "", n)
    parts = [p for p in re.split(r"[\s']+", n) if p]
    particles = {"van", "von", "der", "den", "de", "del", "della", "di", "da", "la", "le", "du", "dos", "das", "ten", "ter", "bin", "al", "el"}
    core = [p for p in parts if p not in particles]
    return (core[-1] if core else (parts[-1] if parts else "")).replace("-", "")


def same_surname(a: str | None, b: str | None) -> bool:
    ka, kb = surname_key(a), surname_key(b)
    if not ka or not kb:
        return False
    if ka == kb:
        return True
    # Hyphenated / double-barreled surnames: accept if one contains the other.
    return len(ka) >= 4 and len(kb) >= 4 and (ka in kb or kb in ka)


def parse_person(name: str) -> dict:
    """Split one author name into family/given. Handles 'Last, First' and 'First Last'."""
    name = delatex(name).strip().strip(",")
    if not name:
        return {"family": "", "given": ""}
    if name.startswith("{") or name.lower() in {"others", "et al", "et al."}:
        return {"family": name.strip("{}"), "given": "", "literal": True}
    if "," in name:
        fam, given = name.split(",", 1)
        return {"family": fam.strip(), "given": given.strip()}
    parts = name.split()
    if len(parts) == 1:
        return {"family": parts[0], "given": ""}
    # "Smith JA" (Vancouver) -> family Smith, given JA
    if re.fullmatch(r"[A-Z]{1,4}", parts[-1]):
        return {"family": " ".join(parts[:-1]), "given": parts[-1]}
    # Keep lowercase particles with the family name: "Ludwig van Beethoven".
    i = len(parts) - 1
    while i > 0 and parts[i - 1].lower() in {"van", "von", "de", "der", "den", "del", "di", "da", "la", "le", "du"}:
        i -= 1
    return {"family": " ".join(parts[i:]), "given": " ".join(parts[:i])}


def first_author_family(ref: dict) -> str:
    authors = ref.get("authors") or []
    if authors:
        return authors[0].get("family") or authors[0].get("literal") or ""
    return ""


# ---------------------------------------------------------------------------
# Sentence splitting
# ---------------------------------------------------------------------------

_ABBREV = [
    "e.g.", "i.e.", "et al.", "etc.", "vs.", "cf.", "Fig.", "Figs.", "fig.", "Eq.", "eq.", "Eqs.", "Ref.", "Refs.",
    "ref.", "No.", "no.", "Vol.", "vol.", "pp.", "p.", "Dr.", "Mr.", "Mrs.", "Ms.", "Prof.", "St.", "approx.",
    "ca.", "Sect.", "sect.", "Tab.", "Suppl.", "suppl.", "Jan.", "Feb.", "Mar.", "Apr.", "Jun.", "Jul.", "Aug.",
    "Sep.", "Sept.", "Oct.", "Nov.", "Dec.", "U.S.", "U.K.", "Ph.D.", "n.d.", "resp.", "Inc.", "Ltd.", "Co.",
    "Jr.", "Sr.", "al.",
]
_PROTECT = "\u2063"


def split_sentences(text: str) -> list[tuple[int, int]]:
    """Return (start, end) character spans of sentences in text.

    A light rule-based splitter. It protects common abbreviations, initials
    ("J. Smith"), decimals and citation placeholders, then splits on . ! ?
    followed by whitespace and an uppercase letter, digit, quote or bracket.
    """
    if not text:
        return []
    protected = text
    for ab in _ABBREV:
        protected = protected.replace(ab, ab.replace(".", _PROTECT))
    # Single-letter initials such as "J." or "A. B."
    protected = re.sub(r"\b([A-Z])\.(?=\s*[A-Z][a-z]?\.?)", lambda m: m.group(1) + _PROTECT, protected)
    spans = []
    start = 0
    for m in re.finditer(r"[.!?]+[\"'\u201d\u2019)\]]*(?:\s*\u27e6c\d+\u27e7)*(?=\s+[\"'\u201c\u2018(\[A-Z0-9\u27e6])", protected):
        end = m.end()
        if end - start > 1:
            spans.append((start, end))
        start = end
        while start < len(protected) and protected[start].isspace():
            start += 1
    if start < len(protected) and protected[start:].strip():
        spans.append((start, len(protected)))
    return spans


# ---------------------------------------------------------------------------
# IO helpers
# ---------------------------------------------------------------------------

def load_json(path: str | os.PathLike, default=None):
    p = Path(path)
    if not p.exists():
        return default
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def save_json(obj, path: str | os.PathLike) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=2, ensure_ascii=False)
    tmp.replace(p)


def eprint(*a, **k):
    print(*a, file=sys.stderr, **k)


def short_ref(ref: dict, width: int = 90) -> str:
    """One-line human label for a reference."""
    fa = first_author_family(ref) or "?"
    n = len(ref.get("authors") or [])
    who = fa + (" et al." if n > 2 else (" & " + ref["authors"][1].get("family", "") if n == 2 else ""))
    year = ref.get("year") or "n.d."
    title = ref.get("title") or (ref.get("raw") or "")[:80]
    s = f"{who} ({year}). {title}"
    return s if len(s) <= width else s[: width - 1] + "\u2026"

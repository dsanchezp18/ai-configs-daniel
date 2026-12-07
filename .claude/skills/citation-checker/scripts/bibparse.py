"""Parse bibliography databases into the checker's common reference record.

Supported: BibTeX/BibLaTeX (.bib), CSL-JSON (.json), CSL-YAML (.yaml/.yml),
RIS (.ris), and EndNote/Zotero CSL items embedded in Word field codes.

Common reference record (all keys optional except ref_id/key):
    ref_id, key, source, type, title, authors[{family,given}], year,
    container, volume, issue, pages, doi, pmid, pmcid, arxiv, isbn, url,
    publisher, raw
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from cc_common import (clean_doi, delatex, find_arxiv, find_doi, find_pmcid,
                       find_pmid, parse_person)

# ---------------------------------------------------------------------------
# BibTeX
# ---------------------------------------------------------------------------

_MONTHS = {m: str(i) for i, m in enumerate(
    "jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}


def _read_braced(s: str, i: int, open_ch: str, close_ch: str) -> tuple[str, int]:
    """Read a balanced {...} or (...) block starting at s[i] == open_ch."""
    depth = 0
    j = i
    while j < len(s):
        c = s[j]
        if c == "\\":
            j += 2
            continue
        if c == open_ch:
            depth += 1
        elif c == close_ch:
            depth -= 1
            if depth == 0:
                return s[i + 1:j], j + 1
        j += 1
    return s[i + 1:], len(s)


def _parse_value(body: str, i: int, strings: dict) -> tuple[str, int]:
    """Parse a field value, which may be {..}, "..", a number, a macro, or a # concatenation."""
    parts = []
    n = len(body)
    while i < n:
        while i < n and body[i].isspace():
            i += 1
        if i >= n:
            break
        c = body[i]
        if c == "{":
            val, i = _read_braced(body, i, "{", "}")
            parts.append(val)
        elif c == '"':
            j = i + 1
            depth = 0
            while j < n:
                if body[j] == "\\":
                    j += 2
                    continue
                if body[j] == "{":
                    depth += 1
                elif body[j] == "}":
                    depth -= 1
                elif body[j] == '"' and depth == 0:
                    break
                j += 1
            parts.append(body[i + 1:j])
            i = j + 1
        else:
            m = re.match(r"[^\s,#}]+", body[i:])
            tok = m.group(0) if m else ""
            i += len(tok)
            parts.append(strings.get(tok.lower(), _MONTHS.get(tok.lower()[:3], tok)) if not tok.isdigit() else tok)
        while i < n and body[i].isspace():
            i += 1
        if i < n and body[i] == "#":
            i += 1
            continue
        break
    return "".join(parts), i


def parse_bibtex(text: str, problems: list | None = None) -> list[dict]:
    """Return a list of raw entries: {'entry_type','key','fields':{...},'raw'}.

    If `problems` is a list, syntax problems that BibTeX or Biber would trip
    over are appended to it (see lint_bibtex).
    """
    # Biber treats % lines as comments; BibTeX ignores text outside entries. Drop
    # whole-line comments so that "% @article{old,..." is not read as an entry.
    # The substitution keeps the newlines, so offsets still map to line numbers.
    text = re.sub(r"(?m)^[ \t]*%.*$", "", text)

    def lineno(pos: int) -> int:
        return text.count("\n", 0, pos) + 1

    def flag(kind, key, pos, message):
        if problems is not None:
            problems.append({"kind": kind, "key": key, "line": lineno(pos), "message": message})
    entries = []
    strings: dict[str, str] = {}
    i = 0
    while True:
        at = text.find("@", i)
        if at < 0:
            break
        m = re.match(r"@\s*([A-Za-z]+)\s*([{(])", text[at:])
        if not m:
            i = at + 1
            continue
        etype = m.group(1).lower()
        open_ch = m.group(2)
        close_ch = "}" if open_ch == "{" else ")"
        body_start = at + m.end()
        body, end = _read_braced(text, body_start - 1, open_ch, close_ch)
        raw = text[at:end]
        i = end
        if etype not in ("comment", "preamble", "string"):
            nested = re.search(r"\n[ \t]*@\s*[A-Za-z]+\s*[{(]", body)
            if nested or text[end - 1:end] != close_ch:
                km0 = re.match(r"\s*([^,\s]+)", body)
                k0 = km0.group(1) if km0 else "?"
                flag("unclosed_entry", k0, at,
                     f"Entry '{k0}' is not closed (unbalanced braces), so BibTeX reads the entries after it as part of it.")
                if nested:  # recover: parse the swallowed entries on their own
                    end = body_start + nested.start() + 1
                    body = text[body_start:end - 1]
                    raw = text[at:end]
                    i = end
        if etype == "comment" or etype == "preamble":
            continue
        if etype == "string":
            sm = re.match(r"\s*([^\s=]+)\s*=\s*", body)
            if sm:
                val, _ = _parse_value(body, sm.end(), strings)
                strings[sm.group(1).lower()] = val
            continue
        km = re.match(r"\s*([^,\s]+)\s*,", body)
        if not km:
            flag("no_key", "?", at, f"An @{etype} entry has no citation key (or no comma after the key); BibTeX skips it.")
            continue
        key = km.group(1).strip()
        fields = {}
        j = km.end()
        while j < len(body):
            fm = re.match(r"\s*([A-Za-z][\w\-:.+]*)\s*=\s*", body[j:])
            if not fm:
                nxt = body.find(",", j)
                if body[j:].strip():
                    flag("junk", key, body_start + j,
                         f"Entry '{key}': unexpected text '{body[j:].strip()[:30]}' where a field was expected.")
                if nxt < 0:
                    break
                j = nxt + 1
                continue
            fname = fm.group(1).lower()
            val, j2 = _parse_value(body, j + fm.end(), strings)
            if fname in fields:
                flag("duplicate_field", key, body_start + j,
                     f"Entry '{key}' has the field '{fname}' twice; BibTeX keeps the first value and ignores the rest, so check which one is right.")
            else:
                fields[fname] = re.sub(r"\s+", " ", val).strip()
            j = j2
            k = j
            while k < len(body) and body[k] in " \t\r\n":
                k += 1
            if k < len(body) and body[k] != ",":
                flag("missing_comma", key, body_start + k,
                     f"Entry '{key}': no comma after the '{fname}' field. BibTeX stops reading the entry there "
                     f"(\"I was expecting a ',' or a '}}'\") and drops the fields that follow.")
            while j < len(body) and body[j] in " \t\r\n,":
                j += 1
        entries.append({"entry_type": etype, "key": key, "fields": fields, "raw": raw.strip()})
    return entries


def lint_bibtex(text: str) -> list[dict]:
    """Syntax problems in a .bib file that would change what BibTeX or Biber reads.

    Returns [{'kind','key','line','message'}]. The parser itself is lenient
    (it reads past a missing comma, for example), so these are reported
    separately: the real tool chain may silently lose fields or entries.
    """
    problems: list[dict] = []
    for m in re.finditer(r"(?m)^[ \t]*%.*?@\s*([A-Za-z]+)\s*[{(]\s*([^,\s]*)", text):
        if m.group(1).lower() in ("comment", "preamble", "string"):
            continue
        line = text.count("\n", 0, m.start()) + 1
        problems.append({"kind": "percent_comment", "key": m.group(2) or "?", "line": line,
                         "message": f"Line {line} comments out @{m.group(1)}{{{m.group(2)}, ...}} with %. Biber ignores it, "
                                    "but BibTeX has no % comments outside entries and still reads the entry. Delete it or wrap it in @comment{...}."})
    parsed = parse_bibtex(text, problems)
    seen: dict[str, int] = {}
    for e in parsed:
        k = e["key"].lower()
        seen[k] = seen.get(k, 0) + 1
        if seen[k] == 2:
            problems.append({"kind": "duplicate_key", "key": e["key"], "line": None,
                             "message": f"Citation key '{e['key']}' is defined more than once; BibTeX uses the first and warns."})
    return problems


def _split_bib_names(s: str) -> list[dict]:
    # Split on " and " at brace depth 0.
    names, depth, cur, i = [], 0, "", 0
    while i < len(s):
        c = s[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        if depth == 0 and s[i:i + 5].lower() == " and " :
            names.append(cur)
            cur = ""
            i += 5
            continue
        cur += c
        i += 1
    if cur.strip():
        names.append(cur)
    out = []
    for nm in names:
        nm = nm.strip()
        if nm.lower() == "others":
            out.append({"family": "others", "given": "", "literal": True})
        elif nm.startswith("{") and nm.endswith("}") and _read_braced(nm, 0, "{", "}")[1] == len(nm):
            out.append({"family": delatex(nm[1:-1]), "given": "", "literal": True})
        else:
            out.append(parse_person(nm))
    return out


_BIB_TYPE_MAP = {
    "article": "article", "inproceedings": "conference", "conference": "conference", "proceedings": "proceedings",
    "book": "book", "inbook": "chapter", "incollection": "chapter", "phdthesis": "thesis", "mastersthesis": "thesis",
    "thesis": "thesis", "techreport": "report", "report": "report", "misc": "misc", "online": "web", "www": "web",
    "electronic": "web", "software": "software", "dataset": "dataset", "manual": "manual", "unpublished": "unpublished",
    "patent": "patent", "booklet": "book",
}


def bibtex_to_refs(text: str, source: str = "bibtex") -> list[dict]:
    refs = []
    for e in parse_bibtex(text):
        f = e["fields"]
        year = f.get("year") or ""
        if not year and f.get("date"):
            year = f["date"][:4]
        ym = re.search(r"(1[5-9]\d\d|20\d\d)", year)
        doi = clean_doi(f.get("doi")) or find_doi(f.get("url", "")) or find_doi(f.get("note", ""))
        eprint_ = f.get("eprint", "")
        arxiv = None
        if (f.get("archiveprefix", "") + f.get("eprinttype", "")).lower().find("arxiv") >= 0 and eprint_:
            arxiv = eprint_.strip()
        arxiv = arxiv or find_arxiv(" ".join([f.get("journal", ""), f.get("url", ""), f.get("note", ""), f.get("howpublished", "")]))
        ref = {
            "key": e["key"],
            "source": source,
            "type": _BIB_TYPE_MAP.get(e["entry_type"], e["entry_type"]),
            "title": delatex(f.get("title", "")) or None,
            "authors": _split_bib_names(f["author"]) if f.get("author") else (_split_bib_names(f["editor"]) if f.get("editor") else []),
            "year": ym.group(1) if ym else None,
            "container": delatex(f.get("journal") or f.get("journaltitle") or f.get("booktitle") or "") or None,
            "volume": f.get("volume"),
            "issue": f.get("number") or f.get("issue"),
            "pages": (f.get("pages") or "").replace("--", "-") or None,
            "doi": doi,
            "pmid": f.get("pmid") or find_pmid(f.get("note", "")),
            "pmcid": f.get("pmcid") or find_pmcid(f.get("note", "")),
            "arxiv": arxiv,
            "isbn": f.get("isbn"),
            "url": f.get("url"),
            "publisher": delatex(f.get("publisher", "")) or None,
            "raw": e["raw"],
        }
        refs.append({k: v for k, v in ref.items() if v not in (None, "", [])} | {"key": e["key"]})
    return refs


# ---------------------------------------------------------------------------
# CSL (JSON / YAML) - also used for Zotero and Mendeley Word field codes
# ---------------------------------------------------------------------------

_CSL_TYPE_MAP = {
    "article-journal": "article", "article": "article", "paper-conference": "conference", "book": "book",
    "chapter": "chapter", "thesis": "thesis", "report": "report", "webpage": "web", "post-weblog": "web",
    "software": "software", "dataset": "dataset", "manuscript": "unpublished", "patent": "patent",
    "article-magazine": "article", "article-newspaper": "news", "legislation": "legal", "legal_case": "legal",
}


def csl_item_to_ref(item: dict, source: str = "csl") -> dict:
    authors = []
    for a in item.get("author") or item.get("editor") or []:
        if "literal" in a:
            authors.append({"family": a["literal"], "given": "", "literal": True})
        else:
            fam = " ".join(x for x in [a.get("non-dropping-particle"), a.get("family")] if x)
            authors.append({"family": fam, "given": a.get("given", "")})
    year = None
    issued = item.get("issued") or {}
    if isinstance(issued, dict):
        dp = issued.get("date-parts")
        if dp and dp[0] and dp[0][0]:
            year = str(dp[0][0])
        elif issued.get("raw"):
            m = re.search(r"(1[5-9]\d\d|20\d\d)", str(issued["raw"]))
            year = m.group(1) if m else None
        elif issued.get("literal"):
            m = re.search(r"(1[5-9]\d\d|20\d\d)", str(issued["literal"]))
            year = m.group(1) if m else None
    elif isinstance(issued, (str, int)):
        m = re.search(r"(1[5-9]\d\d|20\d\d)", str(issued))
        year = m.group(1) if m else None
    note = item.get("note", "") or ""
    ref = {
        "key": item.get("id") and str(item.get("id")),
        "source": source,
        "type": _CSL_TYPE_MAP.get(item.get("type", ""), item.get("type")),
        "title": item.get("title"),
        "authors": authors,
        "year": year,
        "container": item.get("container-title") or item.get("collection-title"),
        "volume": item.get("volume") and str(item.get("volume")),
        "issue": item.get("issue") and str(item.get("issue")),
        "pages": item.get("page") and str(item.get("page")),
        "doi": clean_doi(item.get("DOI")) or find_doi(item.get("URL", "")) or find_doi(note),
        "pmid": item.get("PMID") or find_pmid(note),
        "pmcid": item.get("PMCID") or find_pmcid(note),
        "arxiv": find_arxiv(" ".join(str(item.get(k, "")) for k in ("URL", "number", "container-title", "note"))),
        "isbn": item.get("ISBN"),
        "url": item.get("URL"),
        "publisher": item.get("publisher"),
    }
    if isinstance(ref["container"], list):
        ref["container"] = ref["container"][0] if ref["container"] else None
    return {k: v for k, v in ref.items() if v not in (None, "", [])}


def csl_json_to_refs(text: str) -> list[dict]:
    data = json.loads(text)
    if isinstance(data, dict):
        data = data.get("items") or data.get("references") or [data]
    return [csl_item_to_ref(it) for it in data if isinstance(it, dict)]


def csl_yaml_to_refs(text: str) -> list[dict]:
    try:
        import yaml  # type: ignore
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("PyYAML is needed to read CSL-YAML bibliographies (pip install pyyaml)") from exc
    data = yaml.safe_load(text)
    if isinstance(data, dict):
        data = data.get("references") or []
    return [csl_item_to_ref(it, "csl-yaml") for it in data or [] if isinstance(it, dict)]


# ---------------------------------------------------------------------------
# RIS
# ---------------------------------------------------------------------------

def ris_to_refs(text: str) -> list[dict]:
    refs, cur = [], None
    for line in text.splitlines():
        m = re.match(r"^([A-Z][A-Z0-9])  - ?(.*)$", line)
        if not m:
            continue
        tag, val = m.group(1), m.group(2).strip()
        if tag == "TY":
            cur = {"source": "ris", "type": val.lower(), "authors": [], "raw": ""}
        if cur is None:
            continue
        cur["raw"] += line + "\n"
        if tag in ("AU", "A1"):
            cur["authors"].append(parse_person(val))
        elif tag in ("TI", "T1") and "title" not in cur:
            cur["title"] = val
        elif tag in ("JO", "JF", "T2", "JA") and "container" not in cur:
            cur["container"] = val
        elif tag in ("PY", "Y1", "DA") and "year" not in cur:
            ym = re.search(r"(1[5-9]\d\d|20\d\d)", val)
            if ym:
                cur["year"] = ym.group(1)
        elif tag == "VL":
            cur["volume"] = val
        elif tag == "IS":
            cur["issue"] = val
        elif tag == "SP":
            cur["pages"] = val
        elif tag == "EP" and cur.get("pages"):
            cur["pages"] += "-" + val
        elif tag == "DO":
            cur["doi"] = clean_doi(val)
        elif tag == "UR":
            cur.setdefault("url", val)
            cur["doi"] = cur.get("doi") or find_doi(val)
        elif tag == "SN":
            cur["isbn"] = val
        elif tag == "PB":
            cur["publisher"] = val
        elif tag == "ID":
            cur["key"] = val
        elif tag == "ER":
            refs.append({k: v for k, v in cur.items() if v not in (None, "", [])})
            cur = None
    return refs


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------

def load_bibliography(path: str | Path) -> list[dict]:
    p = Path(path)
    text = p.read_text(encoding="utf-8", errors="replace")
    suf = p.suffix.lower()
    if suf in (".bib", ".bibtex", ".biblatex"):
        refs = bibtex_to_refs(text)
    elif suf == ".json":
        refs = csl_json_to_refs(text)
    elif suf in (".yaml", ".yml"):
        refs = csl_yaml_to_refs(text)
    elif suf == ".ris":
        refs = ris_to_refs(text)
    else:
        # Guess from content.
        t = text.lstrip()
        if t.startswith("[") or t.startswith("{"):
            refs = csl_json_to_refs(text)
        elif "TY  -" in text:
            refs = ris_to_refs(text)
        else:
            refs = bibtex_to_refs(text)
    for r in refs:
        r["bib_file"] = str(p)
    return refs


if __name__ == "__main__":  # quick manual check
    import sys
    for r in load_bibliography(sys.argv[1]):
        print(json.dumps(r, ensure_ascii=False))

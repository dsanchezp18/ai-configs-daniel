#!/usr/bin/env python3
"""Extract citations, reference entries and claim contexts from a manuscript.

Usage:
    python extract_manuscript.py MANUSCRIPT [--bib FILE ...] [--out WORKDIR]

Supported inputs: .tex (LaTeX/BibLaTeX, including \\input/\\include), .qmd/.rmd/.md
(Pandoc/Quarto citations), .docx (Zotero, Mendeley, EndNote and Word-native citation
fields, or plain rendered text), .pdf (rendered text), .txt, and .doc/.odt/.rtf/.html
(converted first with LibreOffice or Pandoc when available).

Writes into WORKDIR (default: ./citecheck_<stem>/):
    extraction.json      references, citation instances with sentence context,
                         consistency problems, warnings, stats
    manuscript_text.md   the cleaned manuscript text with citation ids inline, for reading
"""

from __future__ import annotations

import argparse
import base64
import datetime as _dt
import json
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, OrderedDict, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from bibparse import csl_item_to_ref, lint_bibtex, load_bibliography  # noqa: E402
from cc_common import (clean_doi, eprint, parse_person, same_surname,  # noqa: E402
                       save_json, short_ref, split_sentences, title_similarity)
from textcites import (detect_author_year, detect_numeric, expand_numeric,  # noqa: E402
                       find_reference_section, match_author_year,
                       parse_reference_string, split_reference_entries)

PH = "\u27e6c{:04d}\u27e7"
PH_RE = re.compile(r"\u27e6c(\d{4})\u27e7")


class Extraction:
    """Accumulates paragraphs, citation definitions and references for one manuscript."""

    def __init__(self, path: Path, fmt: str):
        self.path = path
        self.format = fmt
        self.paragraphs: list[dict] = []  # {text, section, page, line, file, kind}
        self.cites: OrderedDict[int, dict] = OrderedDict()
        self.references: list[dict] = []
        self.warnings: list[str] = []
        self.notes: list[str] = []
        self.style = None
        self.extra: dict = {}

    def new_cite(self, **kw) -> str:
        n = len(self.cites) + 1
        self.cites[n] = kw
        return PH.format(n)

    def add_para(self, text: str, **kw):
        text = re.sub(r"[ \t\u00a0]+", " ", text).strip()
        if text:
            self.paragraphs.append({"text": text, **kw})


# ===========================================================================
# LaTeX
# ===========================================================================

CITE_MULTI_RE = re.compile(r"\\(?P<cmd>[A-Za-z]*cites)\*?(?P<body>(?:\s*(?:\([^)]*\))?(?:\s*\[[^\]]*\]){0,2}\s*\{[^}]*\})+)")
CITE_RE = re.compile(r"\\(?P<cmd>[A-Za-z]*cite[A-Za-z]*|nocite)\*?(?P<opts>(?:\s*\[[^\]]*\]){0,2})\s*\{(?P<keys>[^}]*)\}")
SECTION_RE = re.compile(r"\\(part|chapter|section|subsection|subsubsection|paragraph)\*?\s*(?:\[[^\]]*\])?\s*\{")


def _strip_tex_comments(text: str) -> str:
    out = []
    for ln in text.split("\n"):
        out.append(re.sub(r"(?<!\\)%.*$", "", ln))
    return "\n".join(out)


def _inline_tex(path: Path, seen: set, depth: int = 0) -> tuple[str, list]:
    """Read a .tex file, inlining \\input/\\include/\\subfile. Returns text and segment map."""
    if depth > 12 or path in seen:
        return "", []
    seen.add(path)
    try:
        text = _strip_tex_comments(path.read_text(encoding="utf-8", errors="replace"))
    except FileNotFoundError:
        return "", []
    pieces, segs = [], []
    pos_out = 0
    last = 0
    line_base = 1
    for m in re.finditer(r"\\(?:input|include|subfile)\s*\{([^}]+)\}", text):
        before = text[last:m.start()]
        segs.append((pos_out, pos_out + len(before), str(path), line_base))
        pieces.append(before)
        pos_out += len(before)
        line_base += before.count("\n")
        name = m.group(1).strip()
        cand = (path.parent / name)
        if not cand.suffix:
            cand = cand.with_suffix(".tex")
        sub_text, sub_segs = _inline_tex(cand, seen, depth + 1)
        sub_text = "\n" + sub_text + "\n"
        for a, b, f, lb in sub_segs:
            segs.append((pos_out + 1 + a, pos_out + 1 + b, f, lb))
        pieces.append(sub_text)
        pos_out += len(sub_text)
        last = m.end()
        line_base += m.group(0).count("\n")
    tail = text[last:]
    segs.append((pos_out, pos_out + len(tail), str(path), line_base))
    pieces.append(tail)
    return "".join(pieces), segs


def _pos_to_line(pos: int, text: str, segs: list) -> tuple[str, int]:
    for a, b, f, lb in segs:
        if a <= pos <= b:
            return f, lb + text.count("\n", a, pos)
    return "", text.count("\n", 0, pos) + 1


def _read_group(s: str, i: int) -> tuple[str, int]:
    depth, j = 0, i
    while j < len(s):
        if s[j] == "\\":
            j += 2
            continue
        if s[j] == "{":
            depth += 1
        elif s[j] == "}":
            depth -= 1
            if depth == 0:
                return s[i + 1:j], j + 1
        j += 1
    return s[i + 1:], len(s)


KEEP_ARG = {"emph", "textbf", "textit", "textsc", "texttt", "textrm", "textsf", "underline", "mbox", "hbox", "text",
            "textup", "textmd", "uline", "enquote", "mkbibquote", "foreignlanguage", "hl", "textnormal", "url", "nolinkurl"}
DROP_WITH_ARG = {"label", "ref", "eqref", "autoref", "cref", "Cref", "pageref", "includegraphics", "vspace", "hspace",
                 "bibliographystyle", "bibliography", "addbibresource", "usepackage", "documentclass", "newcommand",
                 "renewcommand", "setlength", "input", "include", "thispagestyle", "pagestyle", "linenumbers",
                 "graphicspath", "hypersetup", "definecolor", "color", "maketitle", "tableofcontents", "printbibliography",
                 "affil", "affiliation", "orcid", "email", "address", "keywords", "date", "author", "thanks", "acmConference",
                 "setcounter", "addtocounter", "newenvironment", "fontsize", "selectfont", "rule", "phantom", "vskip"}


def _clean_tex(s: str) -> str:
    """Turn LaTeX into readable text. Citation placeholders survive untouched."""
    s = re.sub(r"\\begin\{(equation|align|gather|multline|eqnarray|displaymath)\*?\}.*?\\end\{\1\*?\}", " [equation] ", s, flags=re.S)
    s = re.sub(r"\\\[.*?\\\]", " [equation] ", s, flags=re.S)
    s = re.sub(r"\$\$.*?\$\$", " [equation] ", s, flags=re.S)
    s = re.sub(r"(?<!\\)\$([^$]{0,80})(?<!\\)\$", lambda m: re.sub(r"[\\{}^_]", "", m.group(1)), s)
    s = re.sub(r"\\begin\{(verbatim|lstlisting|minted|comment)\}.*?\\end\{\1\}", " ", s, flags=re.S)
    s = re.sub(r"\\href\s*\{[^}]*\}\s*\{([^}]*)\}", r"\1", s)
    s = re.sub(r"\\footnote(?:mark|text)?\s*(?:\[[^\]]*\])?\s*\{", r"\\footnote{", s)
    # Section headings become sentinels so paragraphs can track sections.
    out, i = [], 0
    for m in SECTION_RE.finditer(s):
        title, end = _read_group(s, m.end() - 1)
        out.append(s[i:m.start()])
        out.append(f"\n\n\u00a7\u00a7SECTION:{_clean_inline(title)}\u00a7\u00a7\n\n")
        i = end
    out.append(s[i:])
    s = "".join(out)
    s = re.sub(r"\\caption\s*(?:\[[^\]]*\])?\s*\{", "\n\nCaption: {", s)
    s = re.sub(r"\\(?:begin|end)\{[^}]*\}(?:\[[^\]]*\])?(?:\{[^}]*\})?", "\n", s)
    s = re.sub(r"\\item\s*(?:\[[^\]]*\])?", "\n\n", s)
    s = _clean_inline(s)
    s = s.replace("&", " ").replace("\\\\", "\n")
    return s


def _clean_inline(s: str) -> str:
    for _ in range(8):
        before = s

        def repl(m):
            cmd = m.group(1)
            arg = m.group(2)
            if cmd in DROP_WITH_ARG:
                return " "
            if cmd == "footnote":
                return f" [footnote: {arg}]"
            return arg

        s = re.sub(r"\\([A-Za-z]+)\*?\s*(?:\[[^\]\[{}]*\])?\s*\{([^{}]*)\}", repl, s)
        if s == before:
            break
    s = re.sub(r"\\(?:ldots|dots)\b", "...", s)
    s = s.replace("``", "\u201c").replace("''", "\u201d").replace("---", "\u2014").replace("--", "\u2013")
    s = re.sub(r"\\[%&$#_]", lambda m: m.group(0)[1], s)
    s = re.sub(r"\\[A-Za-z]+\*?", " ", s)
    s = s.replace("~", " ").replace("{", "").replace("}", "")
    return s


def extract_latex(path: Path, bibs: list[Path], ex: Extraction):
    full, segs = _inline_tex(path, set())
    m = re.search(r"\\begin\{document\}", full)
    body_start = m.end() if m else 0
    m2 = re.search(r"\\end\{document\}", full)
    body_end = m2.start() if m2 else len(full)

    # Bibliography sources.
    bib_names = []
    for bm in re.finditer(r"\\bibliography\s*\{([^}]+)\}", full):
        bib_names += [b.strip() for b in bm.group(1).split(",") if b.strip()]
    for bm in re.finditer(r"\\addbibresource\s*(?:\[[^\]]*\])?\s*\{([^}]+)\}", full):
        bib_names.append(bm.group(1).strip())
    found_bibs = list(bibs)
    for name in bib_names:
        p = path.parent / name
        if not p.suffix:
            p = p.with_suffix(".bib")
        if p.exists():
            found_bibs.append(p)
        else:
            ex.warnings.append(f"Bibliography file referenced but not found: {p}")
    refs = []
    for b in OrderedDict.fromkeys(found_bibs):
        refs += load_bibliography(b)
    # thebibliography environment (manual \bibitem list).
    tb = re.search(r"\\begin\{thebibliography\}.*?\n(.*?)\\end\{thebibliography\}", full, flags=re.S)
    if tb:
        for im in re.finditer(r"\\bibitem\s*(?:\[([^\]]*)\])?\s*\{([^}]+)\}(.*?)(?=\\bibitem|\Z)", tb.group(1), flags=re.S):
            txt = _clean_inline(re.sub(r"\\newblock", " ", im.group(3)))
            r = parse_reference_string(re.sub(r"\s+", " ", txt))
            r["key"] = im.group(2).strip()
            r["source"] = "thebibliography"
            refs.append(r)
        body_end = min(body_end, tb.start()) if tb.start() > body_start else body_end
    if not refs:
        bbl = path.with_suffix(".bbl")
        if bbl.exists():
            ex.notes.append(f"No .bib found; reading formatted entries from {bbl.name}")
            for im in re.finditer(r"\\bibitem\s*(?:\[([^\]]*)\])?\s*\{([^}]+)\}(.*?)(?=\\bibitem|\\end\{thebibliography\}|\Z)", bbl.read_text(errors="replace"), flags=re.S):
                r = parse_reference_string(re.sub(r"\s+", " ", _clean_inline(re.sub(r"\\newblock", " ", im.group(3)))))
                r["key"] = im.group(2).strip()
                r["source"] = "bbl"
                refs.append(r)
    if not refs:
        ex.warnings.append("No bibliography entries found (.bib, thebibliography or .bbl). Pass --bib explicitly.")
    ex.references = refs

    body = full[body_start:body_end]
    offset = body_start
    pieces, last = [], 0
    events = []
    for mm in CITE_MULTI_RE.finditer(body):
        groups = re.findall(r"(?:\[([^\]]*)\])?\s*\{([^}]*)\}", mm.group("body"))
        keys = []
        for _, k in groups:
            keys += [x.strip() for x in k.split(",") if x.strip()]
        events.append((mm.start(), mm.end(), mm.group("cmd"), keys, ""))
    for mm in CITE_RE.finditer(body):
        if any(a <= mm.start() < b for a, b, *_ in events):
            continue
        keys = [x.strip() for x in mm.group("keys").split(",") if x.strip()]
        events.append((mm.start(), mm.end(), mm.group("cmd"), keys, mm.group("opts")))
    events.sort()
    for a, b, cmd, keys, opts in events:
        pieces.append(body[last:a])
        file, line = _pos_to_line(offset + a, full, segs)
        opt_list = re.findall(r"\[([^\]]*)\]", opts or "")
        pre = opt_list[0] if len(opt_list) == 2 else None
        post = opt_list[-1] if opt_list else None
        if cmd == "nocite":
            ex.extra.setdefault("nocite", []).extend(keys)
            last = b
            continue
        marker = f"\\{cmd}{{{','.join(keys)}}}"
        pieces.append(ex.new_cite(style="keys", keys=keys, marker=marker, command=cmd, prenote=pre or None,
                                  locator=post or None, file=Path(file).name if file else None, line=line))
        last = b
    pieces.append(body[last:])
    text = _clean_tex("".join(pieces))
    section = None
    for block in re.split(r"\n\s*\n", text):
        sm = re.search(r"\u00a7\u00a7SECTION:(.*?)\u00a7\u00a7", block)
        if sm:
            section = sm.group(1).strip()
            block = block.replace(sm.group(0), "")
        block = re.sub(r"\s+", " ", block).strip()
        if block:
            ex.add_para(block, section=section)
    ex.style = "keys"


# ===========================================================================
# Markdown / Quarto / R Markdown
# ===========================================================================

PANDOC_KEY = r"(?:\{[^}\s]+\}|[\w](?:[\w:.#$%&\-+?<>~/]*[\w])?)"
BRACKET_CITE_RE = re.compile(r"\[(?P<inner>[^\[\]]*?(?<![\w.\\])-?@" + PANDOC_KEY + r"[^\[\]]*?)\](?!\()")
KEY_IN_RE = re.compile(r"(?<![\w.@\\])(?P<sup>-?)@(?P<key>" + PANDOC_KEY + r")")
QUARTO_XREF = re.compile(r"^(fig|tbl|sec|eq|lst|thm|lem|cor|prp|cnj|def|exm|exr|sol|rem|alg|tip|nte|wrn|imp|cau)-", re.I)


def _front_matter(text: str) -> tuple[dict, str]:
    m = re.match(r"^---\s*\n(.*?)\n(?:---|\.\.\.)\s*\n", text, flags=re.S)
    if not m:
        return {}, text
    meta = {}
    try:
        import yaml  # type: ignore
        meta = yaml.safe_load(m.group(1)) or {}
    except Exception:
        bm = re.search(r"^bibliography:\s*(.+)$", m.group(1), flags=re.M)
        if bm:
            meta["bibliography"] = bm.group(1).strip().strip("'\"")
    rest = "\n" * m.group(0).count("\n") + text[m.end():]
    return (meta if isinstance(meta, dict) else {}), rest


def extract_markdown(path: Path, bibs: list[Path], ex: Extraction):
    raw = path.read_text(encoding="utf-8", errors="replace")
    meta, text = _front_matter(raw)
    found = list(bibs)
    bib_meta = meta.get("bibliography")
    proj = path.parent / "_quarto.yml"
    if not bib_meta and proj.exists():
        try:
            import yaml  # type: ignore
            pm = yaml.safe_load(proj.read_text()) or {}
            bib_meta = pm.get("bibliography") or (pm.get("format") or {}).get("bibliography")
            if bib_meta:
                ex.notes.append("Bibliography taken from _quarto.yml")
        except Exception:
            pass
    if isinstance(bib_meta, str):
        bib_meta = [bib_meta]
    for b in bib_meta or []:
        p = (path.parent / str(b))
        if p.exists():
            found.append(p)
        else:
            ex.warnings.append(f"Bibliography file referenced but not found: {p}")
    refs = []
    for b in OrderedDict.fromkeys(found):
        refs += load_bibliography(b)
    for item in meta.get("references") or []:
        if isinstance(item, dict):
            refs.append(csl_item_to_ref(item, "yaml-references"))
    if not refs:
        ex.warnings.append("No bibliography found in YAML front matter or --bib.")
    ex.references = refs

    lines = text.split("\n")
    kept = []
    in_code = False
    fence = None
    for ln in lines:
        fm = re.match(r"^\s*(`{3,}|~{3,})", ln)
        if fm:
            if not in_code:
                in_code, fence = True, fm.group(1)[0]
                kept.append("")
                continue
            if fm.group(1)[0] == fence:
                in_code = False
                kept.append("")
                continue
        if in_code:
            cm = re.match(r"^\s*#\|\s*(fig-cap|tbl-cap|fig-alt|lst-cap|fig\.cap)\s*:\s*(.*)$", ln)
            kept.append(f"Caption: {cm.group(2).strip(chr(34)+chr(39))}" if cm else "")
            continue
        kept.append(ln)
    text = "\n".join(kept)
    text = re.sub(r"<!--.*?-->", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)
    text = re.sub(r"`[^`\n]+`", " ", text)
    text = re.sub(r"(?m)^:::+.*$", "", text)  # Quarto divs

    def line_of(pos):
        return text.count("\n", 0, pos) + 1

    events = []
    for m in BRACKET_CITE_RE.finditer(text):
        keys, sup, pre, loc = [], [], [], []
        for part in m.group("inner").split(";"):
            km = KEY_IN_RE.search(part)
            if not km:
                continue
            k = km.group("key").strip("{}")
            if QUARTO_XREF.match(k):
                continue
            keys.append(k)
            sup.append(bool(km.group("sup")))
            pre.append(part[:km.start()].strip() or None)
            loc.append(part[km.end():].strip(" ,") or None)
        if keys:
            events.append((m.start(), m.end(), keys, m.group(0), "parenthetical", pre, loc))
    for m in KEY_IN_RE.finditer(text):
        if any(a <= m.start() < b for a, b, *_ in events):
            continue
        k = m.group("key").strip("{}")
        if QUARTO_XREF.match(k):
            continue
        events.append((m.start(), m.end(), [k], m.group(0), "narrative", [None], [None]))
    events.sort()
    pieces, last = [], 0
    for a, b, keys, marker, kind, pre, loc in events:
        pieces.append(text[last:a])
        pieces.append(ex.new_cite(style="keys", keys=keys, marker=marker, command=kind,
                                  prenote="; ".join(p for p in pre if p) or None,
                                  locator="; ".join(x for x in loc if x) or None, line=line_of(a)))
        last = b
    pieces.append(text[last:])
    body = "".join(pieces)
    section = None
    for block in re.split(r"\n\s*\n", body):
        hm = re.match(r"^\s*(#{1,6})\s+(.*?)\s*(\{[^}]*\})?\s*$", block.strip().split("\n")[0])
        if hm:
            section = hm.group(2).strip()
            block = "\n".join(block.strip().split("\n")[1:])
        block = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"Figure: \1", block)
        block = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", block)
        block = re.sub(r"[*_]{1,3}([^*_]+)[*_]{1,3}", r"\1", block)
        block = re.sub(r"^\s*[-*+>]\s+", "", block, flags=re.M)
        block = re.sub(r"\s+", " ", block).strip()
        if block:
            ex.add_para(block, section=section)
    ex.style = "keys"


# ===========================================================================
# DOCX
# ===========================================================================

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
MC_FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"


def _endnote_records(xml_text: str) -> list[dict]:
    """Parse EndNote 'Cite' XML from an ADDIN EN.CITE field into reference dicts."""
    out = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return out
    for cite in root.iter("Cite"):
        rec = cite.find("record")
        ref = {"source": "endnote"}
        rn = cite.findtext("RecNum")
        ref["key"] = f"endnote:{rn}" if rn else None
        if rec is not None:
            def t(path):
                el = rec.find(path)
                return "".join(el.itertext()).strip() if el is not None else None
            ref["title"] = t("titles/title")
            ref["container"] = t("titles/secondary-title") or t("periodical/full-title")
            ref["year"] = t("dates/year")
            ref["volume"] = t("volume")
            ref["issue"] = t("number")
            ref["pages"] = t("pages")
            ref["doi"] = clean_doi(t("electronic-resource-num") or "")
            ref["authors"] = [parse_person("".join(a.itertext())) for a in rec.findall("contributors/authors/author")]
            urls = rec.find("urls")
            if urls is not None:
                u = urls.findtext(".//url")
                ref["url"] = u
        else:
            ref["authors"] = [parse_person(cite.findtext("Author") or "")]
            ref["year"] = cite.findtext("Year")
        out.append({k: v for k, v in ref.items() if v not in (None, "", [])})
    return out


def _word_sources(z: zipfile.ZipFile) -> dict:
    """Word's built-in citation sources (customXml/item*.xml, b:Sources)."""
    out = {}
    B = "{http://schemas.openxmlformats.org/officeDocument/2006/bibliography}"
    for name in z.namelist():
        if not re.match(r"customXml/item\d+\.xml$", name):
            continue
        try:
            root = ET.fromstring(z.read(name))
        except ET.ParseError:
            continue
        if root.tag != B + "Sources":
            continue
        for src in root.findall(B + "Source"):
            tag = src.findtext(B + "Tag")
            authors = []
            for p in src.iter(B + "Person"):
                authors.append({"family": p.findtext(B + "Last") or "", "given": " ".join(filter(None, [p.findtext(B + "First"), p.findtext(B + "Middle")]))})
            corp = src.find(f".//{B}Corporate")
            if not authors and corp is not None and corp.text:
                authors = [{"family": corp.text, "given": "", "literal": True}]
            ref = {"key": tag, "source": "word-sources", "title": src.findtext(B + "Title"), "year": src.findtext(B + "Year"),
                   "container": src.findtext(B + "JournalName") or src.findtext(B + "BookTitle") or src.findtext(B + "ConferenceName"),
                   "volume": src.findtext(B + "Volume"), "issue": src.findtext(B + "Issue"), "pages": src.findtext(B + "Pages"),
                   "doi": clean_doi(src.findtext(B + "DOI") or ""), "url": src.findtext(B + "URL"), "publisher": src.findtext(B + "Publisher"),
                   "authors": authors, "type": (src.findtext(B + "SourceType") or "").lower()}
            out[tag] = {k: v for k, v in ref.items() if v not in (None, "", [])}
    return out


class _DocxWalker:
    """Walks w:p elements, tracking complex fields across runs and paragraphs."""

    def __init__(self, ex: Extraction, word_sources: dict):
        self.ex = ex
        self.word_sources = word_sources
        self.stack: list[dict] = []  # open fields
        self.manager_refs: OrderedDict[str, dict] = OrderedDict()
        self.in_bibliography = False
        self.bib_paras: list[str] = []
        self.manager = Counter()

    # -- field handling ----------------------------------------------------
    def _classify(self, instr: str, fld_data: str | None) -> dict | None:
        s = instr.strip()
        if re.match(r"ADDIN\s+(ZOTERO_ITEM\s+)?CSL_CITATION", s):
            js = s[s.find("{"):] if "{" in s else ""
            try:
                data = json.loads(js)
            except Exception:
                data = None
                # Zotero sometimes truncates; try trimming to the last brace.
                if js:
                    try:
                        data = json.loads(js[: js.rfind("}") + 1])
                    except Exception:
                        pass
            kind = "zotero" if "ZOTERO" in s else "mendeley"
            items = []
            for ci in (data or {}).get("citationItems", []):
                item = ci.get("itemData") or {}
                uri = (ci.get("uris") or ci.get("uri") or [None])
                uri = uri[0] if isinstance(uri, list) and uri else uri
                key = str(uri or ci.get("id") or item.get("id"))
                ref = csl_item_to_ref(item, kind)
                ref["key"] = key
                items.append({"key": key, "ref": ref, "locator": ci.get("locator"), "prefix": ci.get("prefix")})
            return {"type": "cite", "manager": kind, "items": items, "ok": data is not None}
        if re.match(r"ADDIN\s+(ZOTERO_BIBL|Mendeley Bibliography|EN\.REFLIST)", s) or re.match(r"^BIBLIOGRAPHY\b", s):
            return {"type": "bibliography"}
        if s.startswith("ADDIN EN.CITE"):
            xml_text = ""
            if "EN.CITE.DATA" in s and fld_data:
                try:
                    xml_text = base64.b64decode(fld_data).decode("utf-8", errors="replace")
                except Exception:
                    xml_text = ""
            else:
                xml_text = s[len("ADDIN EN.CITE"):].strip()
            recs = _endnote_records(xml_text)
            items = []
            for r in recs:
                key = r.get("key") or f"endnote:{r.get('title', '')[:40]}"
                items.append({"key": key, "ref": r})
            return {"type": "cite", "manager": "endnote", "items": items, "ok": bool(recs)}
        cm = re.match(r"^CITATION\s+(\S+)(.*)$", s)
        if cm:
            tags = [cm.group(1)] + re.findall(r"\\m\s+(\S+)", cm.group(2))
            items = []
            for t in tags:
                ref = dict(self.word_sources.get(t) or {"key": t, "source": "word-sources"})
                items.append({"key": t, "ref": ref})
            return {"type": "cite", "manager": "word", "items": items, "ok": True}
        if re.match(r"ADDIN\s+(PAPERS2_CITATIONS|RW\.CITE|REFMGR|CITAVI)", s):
            self.manager[s.split()[1]] += 1
            return {"type": "unknown_manager"}
        return None

    def _end_field(self, out: list[str]):
        f = self.stack.pop()
        info = self._classify(f["instr"], f.get("data"))
        result = "".join(f["result"])
        target = self.stack[-1]["result"] if self.stack and self.stack[-1].get("separated") else out
        if info and info["type"] == "cite":
            self.manager[info["manager"]] += 1
            for it in info["items"]:
                if it["key"] not in self.manager_refs:
                    self.manager_refs[it["key"]] = it["ref"]
            ph = self.ex.new_cite(style="keys", keys=[it["key"] for it in info["items"]], marker=result.strip() or "[citation]",
                                  command=info["manager"], locator="; ".join(str(it.get("locator")) for it in info["items"] if it.get("locator")) or None,
                                  parse_ok=info["ok"])
            target.append(ph)
        elif info and info["type"] == "bibliography":
            self.in_bibliography = False
        else:
            target.append(result)

    def paragraph_text(self, p: ET.Element, footnote_mode: bool = False) -> str:
        out: list[str] = []
        sup_buf: list[str] = []

        def flush_sup():
            if sup_buf:
                s = "".join(sup_buf)
                if re.fullmatch(r"\s*\d{1,4}(?:\s*[,\u2013\-\u2014;]\s*\d{1,4})*\s*,?", s):
                    ph = self.ex.new_cite(style="numeric", numbers=expand_numeric(s), marker=f"^{s.strip()}", command="superscript")
                    (self.stack[-1]["result"] if self.stack and self.stack[-1].get("separated") else out).append(ph)
                else:
                    (self.stack[-1]["result"] if self.stack and self.stack[-1].get("separated") else out).append(s)
                sup_buf.clear()

        def sink():
            if self.stack:
                top = self.stack[-1]
                return top["result"] if top.get("separated") else None
            return out

        for el in self._iter(p):
            tag = el.tag
            if tag == W + "fldChar":
                typ = el.get(W + "fldCharType")
                if typ == "begin":
                    flush_sup()
                    data_el = el.find(W + "fldData")
                    self.stack.append({"instr": "", "result": [], "separated": False, "data": data_el.text if data_el is not None else None})
                elif typ == "separate" and self.stack:
                    self.stack[-1]["separated"] = True
                    if re.match(r"\s*(ADDIN\s+(ZOTERO_BIBL|Mendeley Bibliography|EN\.REFLIST)|BIBLIOGRAPHY\b)", self.stack[-1]["instr"]):
                        self.in_bibliography = True
                elif typ == "end" and self.stack:
                    flush_sup()
                    self._end_field(out)
            elif tag == W + "instrText":
                if self.stack:
                    self.stack[-1]["instr"] += el.text or ""
            elif tag == W + "t":
                rpr = self._run_props.get(el)
                is_sup = rpr == "superscript"
                txt = el.text or ""
                if is_sup and not footnote_mode:
                    sup_buf.append(txt)
                    continue
                flush_sup()
                s = sink()
                if s is not None:
                    s.append(txt)
            elif tag in (W + "tab",):
                s = sink()
                if s is not None:
                    s.append(" ")
            elif tag in (W + "br", W + "cr"):
                s = sink()
                if s is not None:
                    s.append(" ")
            elif tag in (W + "footnoteReference", W + "endnoteReference"):
                flush_sup()
                kind = "fn" if tag == W + "footnoteReference" else "en"
                s = sink()
                if s is not None:
                    s.append(f"\u27e6{kind}{el.get(W + 'id')}\u27e7")
            elif tag == "SIMPLE_END":
                f = el.attrib
                info = self._classify(f["instr"], None)
                res = f["result"]
                s = sink()
                if info and info["type"] == "cite":
                    self.manager[info["manager"]] += 1
                    for it in info["items"]:
                        self.manager_refs.setdefault(it["key"], it["ref"])
                    ph = self.ex.new_cite(style="keys", keys=[it["key"] for it in info["items"]], marker=res.strip(), command=info["manager"])
                    if s is not None:
                        s.append(ph)
                elif s is not None:
                    s.append(res)
        flush_sup()
        return "".join(out)

    def _iter(self, p):
        """Yield relevant elements in document order, with run props precomputed."""
        self._run_props = {}
        for el in self._walk(p):
            yield el

    def _walk(self, node):
        for child in node:
            tag = child.tag
            if tag == MC_FALLBACK or tag in (W + "del", W + "moveFrom", W + "delText", W + "pPr", W + "rPr"):
                continue
            if tag == W + "r":
                rpr = child.find(W + "rPr")
                va = rpr.find(W + "vertAlign") if rpr is not None else None
                vval = va.get(W + "val") if va is not None else None
                for sub in child:
                    if sub.tag == W + "t":
                        self._run_props[sub] = vval
                yield from self._walk(child)
                continue
            if tag == W + "fldSimple":
                instr = child.get(W + "instr") or ""
                res = "".join(t.text or "" for t in child.iter(W + "t"))
                fake = ET.Element("SIMPLE_END", {"instr": instr, "result": res})
                yield fake
                continue
            if tag in (W + "fldChar", W + "instrText", W + "t", W + "tab", W + "br", W + "cr", W + "footnoteReference", W + "endnoteReference"):
                yield child
                continue
            yield from self._walk(child)


def _para_style(p: ET.Element) -> tuple[str, bool]:
    ppr = p.find(W + "pPr")
    style = ""
    numbered = False
    if ppr is not None:
        ps = ppr.find(W + "pStyle")
        if ps is not None:
            style = ps.get(W + "val") or ""
        if ppr.find(W + "numPr") is not None:
            numbered = True
        ol = ppr.find(W + "outlineLvl")
        if ol is not None and not style:
            style = "Heading" + (ol.get(W + "val") or "")
    return style, numbered


def _style_names(z: zipfile.ZipFile) -> dict:
    try:
        root = ET.fromstring(z.read("word/styles.xml"))
    except Exception:
        return {}
    out = {}
    for st in root.iter(W + "style"):
        sid = st.get(W + "styleId")
        nm = st.find(W + "name")
        if sid and nm is not None:
            out[sid] = nm.get(W + "val") or sid
    return out


def extract_docx(path: Path, bibs: list[Path], ex: Extraction):
    z = zipfile.ZipFile(path)
    styles = _style_names(z)
    walker = _DocxWalker(ex, _word_sources(z))
    root = ET.fromstring(z.read("word/document.xml"))
    body = root.find(W + "body")
    section = None
    raw_paras = []  # (text, style_name, numbered, in_bibliography)

    def all_paragraphs(node):
        for child in node:
            if child.tag == MC_FALLBACK:
                continue
            if child.tag == W + "p":
                yield child
                # Paragraphs nested in text boxes inside this paragraph.
                for tx in child.iter(W + "txbxContent"):
                    yield from all_paragraphs(tx)
            else:
                yield from all_paragraphs(child)

    for p in all_paragraphs(body):
        style_id, numbered = _para_style(p)
        style_name = styles.get(style_id, style_id)
        was_bib = walker.in_bibliography
        txt = walker.paragraph_text(p)
        raw_paras.append((txt, style_name, numbered, was_bib or walker.in_bibliography))

    # Footnotes / endnotes.
    notes = {}
    for part, kind in (("word/footnotes.xml", "fn"), ("word/endnotes.xml", "en")):
        if part in z.namelist():
            nroot = ET.fromstring(z.read(part))
            for note in nroot:
                nid = note.get(W + "id")
                ntype = note.get(W + "type")
                if ntype in ("separator", "continuationSeparator", "continuationNotice"):
                    continue
                texts = [walker.paragraph_text(p, footnote_mode=True) for p in note.iter(W + "p")]
                notes[f"{kind}{nid}"] = " ".join(t.strip() for t in texts if t.strip())
    ex.extra["managers"] = dict(walker.manager)

    if walker.manager_refs:
        ex.style = "manager-fields"
        ex.references = list(walker.manager_refs.values())
        ex.notes.append("Citations read from reference-manager fields: " + ", ".join(f"{k}={v}" for k, v in walker.manager.items()))
        if bibs:
            ex.notes.append("--bib ignored because the document has reference-manager fields")
    for txt, style_name, numbered, in_bib in raw_paras:
        sl = style_name.lower()
        if "heading" in sl or sl == "title":
            section = re.sub(PH_RE, "", txt).strip() or section
            ex.add_para(txt, section=section, kind="heading")
            continue
        ex.add_para(txt, section=section, kind="bibliography" if in_bib else "body", numbered=numbered)
    ex.extra["notes"] = notes
    if not walker.manager_refs:
        ex.notes.append("No reference-manager fields found; using rendered text (plain mode).")
        _plain_mode(ex, bibs)
    else:
        # Notes that contain manager fields already produced placeholders inside note text;
        # move them into the body sentence that carries the note marker.
        _attach_note_cites(ex)
    for k, v in walker.manager.items():
        if k in ("PAPERS2_CITATIONS", "RW.CITE", "REFMGR", "CITAVI"):
            ex.warnings.append(f"Found {v} '{k}' citation fields, which this script cannot decode; their rendered text was kept.")


def _attach_note_cites(ex: Extraction):
    notes = ex.extra.get("notes") or {}
    for para in ex.paragraphs:
        def repl(m):
            nid = m.group(1)
            nt = notes.get(nid, "")
            return f" [note {nid}: {nt}]" if nt else ""
        para["text"] = re.sub(r"\u27e6((?:fn|en)\d+)\u27e7", repl, para["text"])


# ===========================================================================
# Plain rendered text (DOCX without fields, PDF, TXT)
# ===========================================================================

def _plain_mode(ex: Extraction, bibs: list[Path], x0s: dict | None = None):
    """Find the reference list in ex.paragraphs, parse it, then detect in-text citations."""
    paras = ex.paragraphs
    lines = [p["text"] for p in paras]
    if bibs:
        refs = []
        for b in bibs:
            refs += load_bibliography(b)
        ex.notes.append("Reference entries taken from --bib; the manuscript's own list is still used to find in-text matches.")
    sec = find_reference_section(lines)
    if sec is None:
        bib_idx = [i for i, p in enumerate(paras) if p.get("kind") == "bibliography"]
        if bib_idx:
            sec = (bib_idx[0], bib_idx[-1] + 1)
    entries = []
    if sec:
        start, end = sec
        ref_lines = lines[start:end]
        numbered_flags = [paras[i].get("numbered") for i in range(start, end)]
        if ex.format == "docx":
            entries = [ln for ln in ref_lines if len(ln) > 15]
            if numbered_flags and sum(bool(f) for f in numbered_flags) >= 0.6 * len(numbered_flags):
                entries = [f"{i}. {e}" if not re.match(r"^\s*\[?\d+[\].)]?\s", e) else e for i, e in enumerate(entries, 1)]
            if len(entries) <= 2 and ref_lines:
                entries = split_reference_entries("\n".join(ref_lines).split("\n"))
        else:
            xs = gaps = None
            if x0s:
                lay = [x0s.get(i) for i in range(start, end)]
                xs = [l[0] if l else 0.0 for l in lay]
                gaps = []
                for k, l in enumerate(lay):
                    prev = lay[k - 1] if k else None
                    gaps.append(l[1] - prev[1] if l and prev and l[2] == prev[2] else None)
            entries = split_reference_entries(ref_lines, xs, gaps)
        ex.extra["reference_section"] = {"start_paragraph": start, "end_paragraph": end, "entries": len(entries)}
        for i in range(start, end):
            paras[i]["kind"] = "reference_list"
    else:
        ex.warnings.append("Could not find a reference list heading (References/Bibliography/Literature Cited).")
    refs = [parse_reference_string(e) for e in entries]
    if bibs:
        refs = [r for b in bibs for r in load_bibliography(b)]
    ex.references = refs
    numbered = sum(1 for r in refs if r.get("number"))
    numeric_style = numbered >= max(2, 0.5 * len(refs)) if refs else False
    if numeric_style and not all(r.get("number") for r in refs):
        for i, r in enumerate(refs, 1):
            r.setdefault("number", i)

    # Existing superscript placeholders mean numeric style even without numbered entries.
    has_sup = any(c.get("command") == "superscript" for c in ex.cites.values())
    if has_sup and refs and not numbered:
        for i, r in enumerate(refs, 1):
            r["number"] = i
        numeric_style = True
    max_ref = len(refs) if refs else None
    body_paras = [p for p in paras if p.get("kind") not in ("reference_list",)]
    counts = Counter()
    for p in body_paras:
        txt = p["text"]
        found = detect_numeric(txt, max_ref=max_ref, allow_paren=False) if numeric_style or not refs else []
        ay = detect_author_year(txt) if not numeric_style else []
        if numeric_style and not found and not has_sup:
            found = detect_numeric(txt, max_ref=max_ref, allow_paren=True)
        if not numeric_style and not ay:
            # Mixed documents: still catch bracket numbers.
            found = []
        events = sorted(found + ay, key=lambda d: d["start"])
        out, last = [], 0
        for ev in events:
            if ev["start"] < last:
                continue
            out.append(txt[last:ev["start"]])
            if ev["style"] == "numeric":
                out.append(ex.new_cite(style="numeric", numbers=ev["numbers"], marker=ev["marker"], command="bracket"))
                counts["numeric"] += 1
            else:
                out.append(ex.new_cite(style="author-year", items=ev["items"], marker=ev["marker"], command="author-year"))
                counts["author-year"] += 1
            last = ev["end"]
        out.append(txt[last:])
        p["text"] = "".join(out)
    if has_sup:
        counts["superscript"] = sum(1 for c in ex.cites.values() if c.get("command") == "superscript")
    ex.style = "numeric" if numeric_style else ("author-year" if counts["author-year"] else "unknown")
    ex.extra["plain_detection"] = dict(counts)
    # Footnote-style documents (Chicago notes) with no reference list.
    notes = ex.extra.get("notes") or {}
    if notes and not refs:
        _notes_as_references(ex, notes)
    else:
        _attach_note_cites(ex)


def _notes_as_references(ex: Extraction, notes: dict):
    """Chicago notes style: each footnote holds a citation. Make one reference per distinct source."""
    refs = []
    note_ref = {}
    last_ref = None
    for nid, txt in notes.items():
        t = txt.strip()
        if not t:
            continue
        if re.match(r"^ibid\.?", t, re.I) and last_ref is not None:
            note_ref[nid] = last_ref
            continue
        r = parse_reference_string(t)
        # Short form: "Smith, Short Title, 23." Link to an earlier full note by surname.
        if not r.get("year"):
            fam = (r.get("authors") or [{}])[0].get("family")
            prev = next((x for x in refs if fam and x.get("authors") and same_surname(x["authors"][0].get("family"), fam)), None)
            if prev is not None:
                note_ref[nid] = prev
                last_ref = prev
                continue
        r["source"] = "footnote"
        refs.append(r)
        note_ref[nid] = r
        last_ref = r
    ex.references = refs
    for para in ex.paragraphs:
        def repl(m):
            nid = m.group(1)
            if nid in note_ref:
                return ex.new_cite(style="note", note_ref=note_ref[nid], marker=f"[note {nid}]", command="footnote", note_text=notes.get(nid))
            return ""
        para["text"] = re.sub(r"\u27e6((?:fn|en)\d+)\u27e7", repl, para["text"])
    ex.style = "notes"


# ===========================================================================
# PDF
# ===========================================================================

def extract_pdf(path: Path, bibs: list[Path], ex: Extraction):
    lines = []  # (text, x0, page, size, top)
    try:
        import pdfplumber  # type: ignore
        with pdfplumber.open(str(path)) as pdf:
            sizes = []
            pages_words = []
            for page in pdf.pages:
                words = page.extract_words(use_text_flow=True, extra_attrs=["size"], x_tolerance=1.5, keep_blank_chars=False)
                pages_words.append((page, words))
                sizes += [round(w["size"], 1) for w in words]
            if not sizes:
                ex.warnings.append("PDF has no extractable text; it is probably scanned. OCR it first (e.g. ocrmypdf) and rerun.")
                return
            body_size = Counter(sizes).most_common(1)[0][0]
            # Line-number margins (review copies): digit-only words at a consistent far-left x.
            left_digits = Counter(round(w["x0"]) for _, ws in pages_words for w in ws if re.fullmatch(r"\d{1,4}", w["text"]) and w["x0"] < 60)
            ln_margin = None
            if left_digits:
                x, c = left_digits.most_common(1)[0]
                if c > 40:
                    ln_margin = x
                    ex.notes.append("Detected manuscript line numbers in the margin; removed them.")
            for pno, (page, words) in enumerate(pages_words, 1):
                cur, cur_top, cur_x0, cur_size, cur_bottom = [], None, None, None, None
                for w in words:
                    t = w["text"]
                    if ln_margin is not None and abs(round(w["x0"]) - ln_margin) <= 2 and re.fullmatch(r"\d{1,4}", t):
                        continue
                    is_sup = (w["size"] < 0.85 * body_size and re.fullmatch(r"[\d,\u2013\-\u2014;\s]+", t)
                              and cur_bottom is not None and w["bottom"] < cur_bottom - 0.8 and abs(w["top"] - cur_top) < body_size * 1.2)
                    if is_sup:
                        nums = expand_numeric(t.strip(",;"))
                        if nums:
                            cur.append(ex.new_cite(style="numeric", numbers=nums, marker=f"^{t}", command="superscript", page=pno))
                            continue
                    if cur_top is None or abs(w["top"] - cur_top) > max(2.0, 0.5 * w["size"]):
                        if cur:
                            lines.append((" ".join(cur), cur_x0, pno, cur_size, cur_top))
                        cur, cur_top, cur_x0, cur_size, cur_bottom = [t], w["top"], w["x0"], w["size"], w["bottom"]
                    else:
                        cur.append(t)
                if cur:
                    lines.append((" ".join(cur), cur_x0, pno, cur_size, cur_top))
    except ImportError:
        if not shutil.which("pdftotext"):
            raise SystemExit("Need pdfplumber (pip install pdfplumber) or poppler's pdftotext to read PDFs.")
        out = subprocess.run(["pdftotext", "-enc", "UTF-8", str(path), "-"], capture_output=True, text=True).stdout
        body_size = 10
        for pno, page in enumerate(out.split("\f"), 1):
            for ln in page.split("\n"):
                lines.append((ln, 0.0, pno, 10, 0))
        ex.notes.append("pdfplumber unavailable; used pdftotext (superscript citations will be missed).")

    # Remove running headers/footers and bare page numbers.
    norm = Counter(re.sub(r"\d+", "#", t.strip()) for t, *_ in lines)
    npages = max((p for _, _, p, _, _ in lines), default=1)
    junk = {k for k, c in norm.items() if c >= max(3, 0.5 * npages) and len(k) < 80}
    cleaned = [(t, x, p, s, top) for (t, x, p, s, top) in lines
               if re.sub(r"\d+", "#", t.strip()) not in junk and not re.fullmatch(r"\s*\d{1,4}\s*", t)]

    # Merge lines into paragraphs, but keep reference-section lines separate so that
    # entry splitting can use their x positions.
    rs = find_reference_section([t for t, *_ in cleaned])
    ref_start = rs[0] if rs else len(cleaned)
    section = None
    para, para_page, prev = [], None, None
    x0s = {}

    def flush():
        nonlocal para
        if para:
            txt = ""
            for ln in para:
                if txt.endswith("-") and ln[:1].islower() and txt[-2:-1].islower():
                    txt = txt[:-1] + ln
                elif txt.endswith("-") and ln[:1].islower():
                    txt += ln
                else:
                    txt = (txt + " " + ln).strip()
            ex.add_para(txt, section=section, page=para_page)
            para = []

    for i, (t, x, p, s, top) in enumerate(cleaned):
        tt = t.strip()
        if not tt:
            continue
        heading = (s and s > 1.12 * body_size and len(tt) < 120) or (re.fullmatch(r"(?:\d+(?:\.\d+)*\.?\s+)?[A-Z][A-Za-z ,:&\-]{2,60}", tt) and len(tt.split()) <= 6 and not tt.endswith("."))
        if i >= ref_start - 1:
            flush()
            if i == ref_start - 1:
                section = tt
                ex.add_para(tt, section=section, page=p, kind="heading")
            else:
                ex.add_para(tt, section=section, page=p)
                x0s[len(ex.paragraphs) - 1] = (x or 0.0, top, p)
            continue
        if heading and len(tt.split()) <= 12:
            flush()
            section = tt
            ex.add_para(tt, section=section, page=p, kind="heading")
            prev = None
            continue
        gap = prev is not None and p == prev[2] and top - prev[4] > 1.9 * (s or body_size)
        if gap:
            flush()
        if not para:
            para_page = p
        para.append(tt)
        prev = (t, x, p, s, top)
    flush()
    _plain_mode(ex, bibs, x0s=x0s)


def extract_text_file(path: Path, bibs: list[Path], ex: Extraction):
    text = path.read_text(encoding="utf-8", errors="replace")
    for block in re.split(r"\n\s*\n", text):
        for ln in [block] if not re.search(r"^\s*(references|bibliography)\s*$", block, re.I | re.M) else block.split("\n"):
            ex.add_para(re.sub(r"\s+", " ", ln))
    _plain_mode(ex, bibs)


def convert_to_docx(path: Path, tmpdir: Path) -> Path | None:
    if shutil.which("soffice") or shutil.which("libreoffice"):
        exe = shutil.which("soffice") or shutil.which("libreoffice")
        subprocess.run([exe, "--headless", "--convert-to", "docx", "--outdir", str(tmpdir), str(path)], capture_output=True, timeout=180)
        out = tmpdir / (path.stem + ".docx")
        if out.exists():
            return out
    if shutil.which("pandoc"):
        out = tmpdir / (path.stem + ".docx")
        subprocess.run(["pandoc", str(path), "-o", str(out)], capture_output=True, timeout=180)
        if out.exists():
            return out
    return None


# ===========================================================================
# Linking citations to references, contexts, consistency
# ===========================================================================

def assign_ref_ids(ex: Extraction):
    """Give references stable ids in order of first citation; drop uncited .bib entries."""
    key_index = {}
    for r in ex.references:
        if r.get("key"):
            key_index.setdefault(str(r["key"]), r)
    num_index = {r["number"]: r for r in ex.references if r.get("number")}
    order: list[dict] = []
    seen = set()

    def take(r):
        if id(r) not in seen:
            seen.add(id(r))
            order.append(r)

    for n, c in ex.cites.items():
        if c["style"] == "keys":
            for k in c["keys"]:
                if k in key_index:
                    take(key_index[k])
        elif c["style"] == "numeric":
            for num in c["numbers"]:
                if num in num_index:
                    take(num_index[num])
        elif c["style"] == "note":
            take(c["note_ref"])
    for k in ex.extra.get("nocite", []):
        if k == "*":
            for r in ex.references:
                take(r)
        elif k in key_index:
            take(key_index[k])
    from_db = ex.style in ("keys",) and any(r.get("source") in ("bibtex", "csl", "csl-yaml", "ris") for r in ex.references)
    uncited = [r for r in ex.references if id(r) not in seen]
    if from_db:
        ex.extra["uncited_bib_entries"] = [r.get("key") for r in uncited]
        final = order
    else:
        final = order + uncited if ex.style != "author-year" else list(ex.references)
    if ex.style == "author-year":
        final = list(ex.references)
    for i, r in enumerate(final, 1):
        r["ref_id"] = f"r{i:03d}"
    ex.references = final
    return key_index, num_index


def resolve_cites(ex: Extraction, key_index, num_index):
    problems = []
    for n, c in ex.cites.items():
        c["ref_ids"], c["unresolved"] = [], []
        if c["style"] == "keys":
            for k in c["keys"]:
                r = key_index.get(k)
                (c["ref_ids"].append(r["ref_id"]) if r and r.get("ref_id") else c["unresolved"].append(k))
        elif c["style"] == "numeric":
            for num in c["numbers"]:
                r = num_index.get(num)
                (c["ref_ids"].append(r["ref_id"]) if r and r.get("ref_id") else c["unresolved"].append(str(num)))
        elif c["style"] == "author-year":
            for it in c["items"]:
                ids, prob = match_author_year(it, ex.references)
                label = f"{' & '.join(it['surnames'])}{' et al.' if it.get('et_al') else ''} {it['year']}"
                if prob is None:
                    c["ref_ids"] += ids
                elif prob.startswith("year_mismatch"):
                    _, rid, ryear = prob.split(":")
                    c["ref_ids"].append(rid)
                    problems.append({"type": "year_mismatch", "severity": "major", "cite_ids": [f"c{n:04d}"], "ref_ids": [rid],
                                     "message": f"In-text citation '{label}' has year {it['year']} but the matching reference list entry says {ryear}."})
                elif prob == "ambiguous":
                    c["ref_ids"] += ids
                    problems.append({"type": "ambiguous_citation", "severity": "minor", "cite_ids": [f"c{n:04d}"], "ref_ids": ids,
                                     "message": f"'{label}' matches {len(ids)} reference entries; add a/b suffixes or check the reference list."})
                else:
                    c["unresolved"].append(label)
        elif c["style"] == "note":
            c["ref_ids"].append(c["note_ref"]["ref_id"])
        c["ref_ids"] = list(OrderedDict.fromkeys(c["ref_ids"]))
    return problems


def build_instances(ex: Extraction) -> list[dict]:
    instances = []
    for pi, para in enumerate(ex.paragraphs):
        text = para["text"]
        if not PH_RE.search(text):
            continue
        spans = split_sentences(text)
        rendered = lambda s: PH_RE.sub(lambda m: ex.cites[int(m.group(1))].get("marker", ""), s)
        for m in PH_RE.finditer(text):
            n = int(m.group(1))
            c = ex.cites[n]
            si = next((k for k, (a, b) in enumerate(spans) if a <= m.start() < b), len(spans) - 1 if spans else 0)
            a, b = spans[si] if spans else (0, len(text))
            sent_raw = text[a:b]
            # Clause guess: the text between the previous citation in this sentence and this one.
            local = [mm for mm in PH_RE.finditer(sent_raw)]
            idx = next(i for i, mm in enumerate(local) if a + mm.start() == m.start())
            seg_start = local[idx - 1].end() if idx > 0 else 0
            clause = sent_raw[seg_start:m.start() - a]
            if len(re.sub(r"[\W\d_]+", "", clause)) < 12:
                seg_end = local[idx + 1].start() if idx + 1 < len(local) else len(sent_raw)
                after = sent_raw[m.end() - a:seg_end]
                marker_txt = sent_raw[m.start() - a:m.end() - a]
                clause = (clause + marker_txt + after) if len(re.sub(r"[\W\d_]+", "", after)) >= 12 else sent_raw
            prev_s = text[spans[si - 1][0]:spans[si - 1][1]] if spans and si > 0 else ""
            next_s = text[spans[si + 1][0]:spans[si + 1][1]] if spans and si + 1 < len(spans) else ""
            inst = {
                "cite_id": f"c{n:04d}",
                "marker": c.get("marker"),
                "style": c["style"],
                "ref_ids": c.get("ref_ids", []),
                "unresolved": c.get("unresolved", []),
                "sentence": rendered(sent_raw).strip(),
                "clause": re.sub(r"\s+", " ", rendered(clause)).strip(" ,;:"),
                "context": re.sub(r"\s+", " ", rendered(" ".join([prev_s, sent_raw, next_s]))).strip(),
                "section": para.get("section"),
                "paragraph": pi,
                "n_cites_in_sentence": len(local),
            }
            for k in ("keys", "numbers", "command", "prenote", "locator", "file", "line", "page", "note_text"):
                if c.get(k) not in (None, "", []):
                    inst[k] = c[k]
            if para.get("page") and "page" not in inst:
                inst["page"] = para["page"]
            if c["style"] == "author-year":
                inst["items"] = c["items"]
            instances.append(inst)
    return instances


def consistency_checks(ex: Extraction, instances: list[dict], problems: list[dict]) -> list[dict]:
    refs = ex.references
    cited = Counter(rid for i in instances for rid in i["ref_ids"])
    for inst in instances:
        for u in inst["unresolved"]:
            problems.append({"type": "missing_reference", "severity": "major", "cite_ids": [inst["cite_id"]], "ref_ids": [],
                             "message": f"Citation '{u}' ({inst['marker']}) has no matching entry in the bibliography/reference list."})
        if inst.get("parse_ok") is False:
            problems.append({"type": "field_parse_error", "severity": "minor", "cite_ids": [inst["cite_id"]], "ref_ids": [],
                             "message": "Reference-manager field data could not be parsed; check this citation by hand."})
    if ex.style not in ("keys", "manager-fields"):
        for r in refs:
            if not cited.get(r["ref_id"]) and ex.style != "notes":
                problems.append({"type": "uncited_reference", "severity": "minor", "cite_ids": [], "ref_ids": [r["ref_id"]],
                                 "message": f"Reference list entry is never cited in the text: {short_ref(r)}"})
    if ex.style == "numeric":
        first_seen = []
        for inst in instances:
            for num in inst.get("numbers", []):
                if num not in first_seen:
                    first_seen.append(num)
        expected = sorted(first_seen)
        if first_seen and first_seen != expected and ex.extra.get("plain_detection"):
            # Only report the first few out-of-order places.
            bad = [n for i, n in enumerate(first_seen) if i and n < max(first_seen[:i])][:5]
            problems.append({"type": "numbering_order", "severity": "info", "cite_ids": [], "ref_ids": [],
                             "message": f"Numbered references are not cited in first-appearance order (e.g. {bad}). Fine for alphabetical numbered styles; a problem for Vancouver/Nature-style."})
    # Duplicates.
    by_doi = defaultdict(list)
    for r in refs:
        if r.get("doi"):
            by_doi[r["doi"]].append(r["ref_id"])
    for doi, ids in by_doi.items():
        if len(ids) > 1:
            problems.append({"type": "duplicate_reference", "severity": "minor", "cite_ids": [], "ref_ids": ids,
                             "message": f"{len(ids)} entries share DOI {doi}."})
    for i, a in enumerate(refs):
        for b in refs[i + 1:]:
            if a.get("doi") and b.get("doi"):
                continue
            if a.get("title") and b.get("title") and title_similarity(a["title"], b["title"]) > 0.95 and a.get("year") == b.get("year"):
                problems.append({"type": "duplicate_reference", "severity": "minor", "cite_ids": [], "ref_ids": [a["ref_id"], b["ref_id"]],
                                 "message": f"Possible duplicate entries: '{a['title'][:70]}'."})
    for r in refs:
        need = ("title", "authors") if r.get("type") in ("web", "software", "manual", "dataset") else ("title", "year", "authors")
        missing = [f for f in need if not r.get(f)]
        if missing and r.get("source") not in ("reference_list", "footnote", "thebibliography", "bbl"):
            problems.append({"type": "incomplete_entry", "severity": "minor", "cite_ids": [], "ref_ids": [r["ref_id"]],
                             "message": f"Entry '{r.get('key')}' is missing: {', '.join(missing)}."})
    return problems


def bib_syntax_checks(ex: Extraction) -> list[dict]:
    """Lint every .bib file the references came from (see bibparse.lint_bibtex)."""
    out = []
    key_to_rid = {(r.get("key") or "").lower(): r["ref_id"] for r in ex.references if r.get("key")}
    files = OrderedDict.fromkeys(r["bib_file"] for r in ex.references if r.get("bib_file"))
    for f in files:
        fp = Path(f)
        if fp.suffix.lower() not in (".bib", ".bibtex", ".biblatex"):
            continue
        for lp in lint_bibtex(fp.read_text(encoding="utf-8", errors="replace")):
            rid = key_to_rid.get((lp.get("key") or "").lower())
            where = f"{fp.name}:{lp['line']}" if lp.get("line") else fp.name
            sev = "major" if lp["kind"] in ("missing_comma", "unclosed_entry") else "minor"
            if not rid and lp["kind"] not in ("percent_comment", "unclosed_entry", "no_key"):
                sev = "info"  # an entry this manuscript does not cite
            out.append({"type": "bib_syntax", "severity": sev, "cite_ids": [], "ref_ids": [rid] if rid else [],
                        "message": f"{where}: {lp['message']}", "bib_kind": lp["kind"]})
    return out


def write_text_view(ex: Extraction, path: Path):
    out = [f"# Cleaned text of {ex.path.name}", "", "Citation ids appear as <<c0001>> right after each citation marker.", ""]
    last_section = None
    for pi, p in enumerate(ex.paragraphs):
        if p.get("section") != last_section and p.get("kind") != "heading":
            last_section = p.get("section")
            if last_section:
                out += [f"## {last_section}", ""]
        if p.get("kind") == "heading":
            last_section = p.get("section")
            out += [f"## {PH_RE.sub('', p['text'])}", ""]
            continue
        txt = PH_RE.sub(lambda m: f"{ex.cites[int(m.group(1))].get('marker', '')}<<c{m.group(1)}>>", p["text"])
        loc = f"[p{pi}" + (f", page {p['page']}" if p.get("page") else "") + "] "
        out += [loc + txt, ""]
    path.write_text("\n".join(out), encoding="utf-8")


# ===========================================================================
# Main
# ===========================================================================

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("manuscript")
    ap.add_argument("--bib", action="append", default=[], help="Bibliography file(s) to use (.bib, CSL .json/.yaml, .ris)")
    ap.add_argument("--out", help="Work directory (default ./citecheck_<stem>)")
    ap.add_argument("--format", choices=["latex", "markdown", "docx", "pdf", "text"], help="Override format detection")
    args = ap.parse_args(argv)

    path = Path(args.manuscript).resolve()
    if not path.exists():
        raise SystemExit(f"No such file: {path}")
    out_dir = Path(args.out) if args.out else Path.cwd() / f"citecheck_{path.stem}"
    out_dir.mkdir(parents=True, exist_ok=True)
    bibs = [Path(b).resolve() for b in args.bib]

    suf = path.suffix.lower()
    fmt = args.format or {".tex": "latex", ".ltx": "latex", ".qmd": "markdown", ".rmd": "markdown", ".md": "markdown",
                          ".markdown": "markdown", ".docx": "docx", ".pdf": "pdf", ".txt": "text"}.get(suf)
    src = path
    if fmt is None and suf in (".doc", ".odt", ".rtf", ".html", ".htm", ".docm", ".dotx"):
        tmp = Path(tempfile.mkdtemp())
        conv = convert_to_docx(path, tmp)
        if not conv:
            raise SystemExit(f"Cannot convert {suf} to .docx: install LibreOffice or pandoc, or save the file as .docx.")
        src, fmt = conv, "docx"
        eprint(f"Converted {path.name} to {conv}")
    if fmt is None:
        raise SystemExit(f"Unsupported file type: {suf}")

    ex = Extraction(path, fmt)
    {"latex": extract_latex, "markdown": extract_markdown, "docx": extract_docx, "pdf": extract_pdf, "text": extract_text_file}[fmt](src, bibs, ex)

    key_index, num_index = assign_ref_ids(ex)
    problems = resolve_cites(ex, key_index, num_index)
    instances = build_instances(ex)
    problems = consistency_checks(ex, instances, problems)
    problems += bib_syntax_checks(ex)
    cited_counts = Counter(rid for i in instances for rid in i["ref_ids"])
    for r in ex.references:
        r["n_citations"] = cited_counts.get(r["ref_id"], 0)

    result = {
        "manuscript": str(path),
        "format": fmt,
        "citation_style": ex.style,
        "extracted_at": _dt.datetime.now().isoformat(timespec="seconds"),
        "stats": {
            "paragraphs": len(ex.paragraphs),
            "citation_instances": len(instances),
            "citation_ref_pairs": sum(len(i["ref_ids"]) for i in instances),
            "references": len(ex.references),
            "unresolved_citations": sum(1 for i in instances if i["unresolved"]),
            "problems": dict(Counter(p["type"] for p in problems)),
        },
        "notes": ex.notes,
        "warnings": ex.warnings,
        "extra": {k: v for k, v in ex.extra.items() if k != "notes"},
        "references": ex.references,
        "citations": instances,
        "consistency": problems,
    }
    save_json(result, out_dir / "extraction.json")
    write_text_view(ex, out_dir / "manuscript_text.md")

    s = result["stats"]
    print(f"Format: {fmt} | style: {ex.style}")
    print(f"References: {s['references']} | citation instances: {s['citation_instances']} | citation-reference pairs: {s['citation_ref_pairs']}")
    if s["problems"]:
        print("Consistency problems: " + ", ".join(f"{k}={v}" for k, v in s["problems"].items()))
    for n in ex.notes:
        print("Note: " + n)
    for w in ex.warnings:
        print("WARNING: " + w)
    print(f"Wrote {out_dir / 'extraction.json'} and {out_dir / 'manuscript_text.md'}")


if __name__ == "__main__":
    main()

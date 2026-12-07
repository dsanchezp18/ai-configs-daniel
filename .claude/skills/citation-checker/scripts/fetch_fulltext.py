#!/usr/bin/env python3
"""Collect the text of each cited work so claims can be checked against it.

Usage:
    python fetch_fulltext.py WORKDIR [--local-dir DIR ...] [--only r001,r002] [--no-download]

Order of sources for each reference (stops at the first validated full text):
  1. Local PDFs the user supplied (--local-dir; e.g. a Zotero 'storage' folder). Matched
     by DOI found in the first pages, else by title similarity.
  2. Europe PMC full-text XML (needs a PMCID; open-access subset).
  3. arXiv PDF.
  4. Open-access PDF links from OpenAlex / Semantic Scholar / Europe PMC / Crossref, and
     Unpaywall when CITECHECK_MAILTO is set (Unpaywall requires an email).
  5. Open-access landing page HTML (kept only if it looks like the full article).
Every document is validated: its opening text must contain the cited title (fuzzy), so a
paywall page or the wrong PDF is not mistaken for the paper.

The abstract from lookup.json is always saved as a fallback.

Writes WORKDIR/fulltext/<ref_id>.txt (full text) and <ref_id>.abstract.txt, plus
WORKDIR/fulltext_index.json with the evidence level available for each reference.
"""

from __future__ import annotations

import argparse
import html
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from cc_common import clean_doi, eprint, find_doi, load_json, save_json, title_similarity, tokens  # noqa: E402
from lookup_references import Http  # noqa: E402
from textcites import REF_HEADING_RE  # noqa: E402

MIN_FULLTEXT_CHARS = 6000


# ---------------------------------------------------------------------------
# Converters
# ---------------------------------------------------------------------------

def pdf_bytes_to_text(data: bytes) -> str:
    if not data[:5].startswith(b"%PDF"):
        return ""
    if shutil.which("pdftotext"):
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as fh:
            fh.write(data)
            tmp = fh.name
        try:
            out = subprocess.run(["pdftotext", "-enc", "UTF-8", tmp, "-"], capture_output=True, timeout=120)
            txt = out.stdout.decode("utf-8", errors="replace")
        finally:
            os.unlink(tmp)
        if txt.strip():
            return _tidy(txt)
    try:
        import pdfplumber  # type: ignore
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            return _tidy("\n\f".join((p.extract_text() or "") for p in pdf.pages))
    except Exception:
        pass
    try:
        from pypdf import PdfReader  # type: ignore
        return _tidy("\n\f".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(data)).pages))
    except Exception:
        return ""


def _tidy(txt: str) -> str:
    txt = txt.replace("\r", "")
    txt = re.sub(r"(\w)-\n(\w)", lambda m: m.group(1) + ("-" if m.group(1).isupper() else "") + m.group(2), txt)
    txt = re.sub(r"[ \t]+", " ", txt)
    txt = re.sub(r"\n{3,}", "\n\n", txt)
    return txt.strip()


def jats_to_text(xml_text: str) -> str:
    """Europe PMC / PMC JATS XML to plain text with section headings; drops the reference list."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return ""
    for rl in list(root.iter("ref-list")):
        rl.clear()
    out = []
    title = root.find(".//article-meta/title-group/article-title")
    if title is not None:
        out.append("TITLE: " + " ".join("".join(title.itertext()).split()))
    ab = root.find(".//article-meta/abstract")
    if ab is not None:
        out.append("\n## Abstract\n" + " ".join("".join(ab.itertext()).split()))

    def walk(node, depth=2):
        for ch in node:
            if ch.tag == "sec":
                t = ch.find("title")
                if t is not None:
                    out.append("\n" + "#" * min(depth, 4) + " " + " ".join("".join(t.itertext()).split()))
                walk(ch, depth + 1)
            elif ch.tag in ("p", "caption"):
                out.append(" ".join("".join(ch.itertext()).split()))
            elif ch.tag in ("fig", "table-wrap", "list", "boxed-text", "disp-quote"):
                walk(ch, depth)
            elif ch.tag == "title":
                continue
    body = root.find(".//body")
    if body is not None:
        walk(body)
    back = root.find(".//back")
    if back is not None:
        walk(back)
    return "\n\n".join(x for x in out if x.strip())


def html_to_text(s: str) -> str:
    s = re.sub(r"(?is)<(script|style|nav|header|footer|aside|noscript)[^>]*>.*?</\1>", " ", s)
    s = re.sub(r"(?i)<(br|p|div|h[1-6]|li|tr|section)[^>]*>", "\n", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    return _tidy(re.sub(r"[ \t]+", " ", s))


def strip_reference_list(txt: str) -> str:
    """Cut the bibliography off the end so passage search does not match cited titles."""
    lines = txt.split("\n")
    n = len(lines)
    for i in range(n - 1, int(n * 0.4), -1):
        if REF_HEADING_RE.match(lines[i].strip()) and len(lines[i].strip()) < 40:
            return "\n".join(lines[:i]).rstrip() + "\n\n[Reference list removed]\n"
    return txt


def looks_like(txt: str, title: str | None, doi: str | None) -> tuple[bool, float]:
    """Check the document is the cited work: DOI or title near the start."""
    head = txt[:6000]
    if doi and doi.lower() in head.lower():
        return True, 1.0
    if not title:
        return len(txt) > MIN_FULLTEXT_CHARS, 0.5
    tt = tokens(title)
    if not tt:
        return False, 0.0
    hn = set(tokens(head))
    frac = sum(1 for t in tt if t in hn) / len(tt)
    # Also try a sliding window similarity on the first lines.
    best = 0.0
    lines = [l for l in head.split("\n") if l.strip()][:60]
    for i in range(len(lines)):
        chunk = " ".join(lines[i:i + 4])
        best = max(best, title_similarity(title, chunk[: len(title) + 60]))
    score = max(frac if len(tt) >= 3 else 0.0, best)
    return score >= 0.75, round(score, 2)


# ---------------------------------------------------------------------------
# Local PDF library
# ---------------------------------------------------------------------------

class LocalLibrary:
    def __init__(self, dirs: list[Path], cache_file: Path):
        self.items = []  # (path, doi, head_text)
        cache = load_json(cache_file, {}) or {}
        changed = False
        for d in dirs:
            for p in d.rglob("*.pdf"):
                key = f"{p}:{p.stat().st_mtime:.0f}"
                if key in cache:
                    doi, head = cache[key]
                else:
                    head = ""
                    if shutil.which("pdftotext"):
                        out = subprocess.run(["pdftotext", "-l", "2", "-enc", "UTF-8", str(p), "-"], capture_output=True, timeout=60)
                        head = out.stdout.decode("utf-8", errors="replace")[:5000]
                    else:
                        head = pdf_bytes_to_text(p.read_bytes())[:5000]
                    doi = find_doi(head)
                    cache[key] = [doi, head]
                    changed = True
                self.items.append((p, doi, head))
        if changed:
            save_json(cache, cache_file)

    def find(self, ref: dict, matched: dict | None) -> Path | None:
        dois = {clean_doi(x) for x in [ref.get("doi"), (matched or {}).get("doi")] if x}
        for p, doi, _ in self.items:
            if doi and doi in dois:
                return p
        title = (matched or {}).get("title") or ref.get("title")
        if not title:
            return None
        best, best_p = 0.0, None
        for p, _, head in self.items:
            ok, sc = looks_like(head, title, None)
            stem_sc = title_similarity(title, p.stem.replace("_", " "))
            sc = max(sc, stem_sc)
            if sc > best:
                best, best_p = sc, p
        return best_p if best >= 0.8 else None


# ---------------------------------------------------------------------------
# Per-reference fetch
# ---------------------------------------------------------------------------

def fetch_one(ref: dict, look: dict, http: Http, lib: LocalLibrary | None, outdir: Path, download: bool, mailto: str | None) -> dict:
    rid = ref["ref_id"]
    m = (look or {}).get("matched") or {}
    title = m.get("title") or ref.get("title")
    doi = clean_doi(m.get("doi") or ref.get("doi"))
    tried = []
    entry = {"ref_id": rid, "level": "none", "tried": tried}

    abstract = (look or {}).get("abstract")
    if abstract:
        (outdir / f"{rid}.abstract.txt").write_text(abstract, encoding="utf-8")
        entry["abstract_path"] = str(outdir / f"{rid}.abstract.txt")
        entry["level"] = "abstract"

    def accept(txt: str, source: str, url: str | None = None, strip_refs: bool = True) -> bool:
        if len(txt) < MIN_FULLTEXT_CHARS:
            tried.append({"source": source, "url": url, "result": f"too short ({len(txt)} chars)"})
            return False
        ok, sc = looks_like(txt, title, doi)
        if not ok:
            tried.append({"source": source, "url": url, "result": f"does not look like the cited work (title match {sc})"})
            return False
        if strip_refs:
            txt = strip_reference_list(txt)
        path = outdir / f"{rid}.txt"
        path.write_text(txt, encoding="utf-8")
        entry.update({"level": "full_text", "source": source, "url": url, "path": str(path), "chars": len(txt), "title_match": sc})
        tried.append({"source": source, "url": url, "result": "ok"})
        return True

    if (look or {}).get("status") in ("not_found", "lookup_failed", None) and not lib:
        entry["note"] = "Reference not verified; nothing to fetch."
        return entry

    # 1. Local library.
    if lib:
        p = lib.find(ref, m)
        if p and accept(pdf_bytes_to_text(p.read_bytes()), "local", str(p)):
            return entry
    if not download:
        return entry

    # 2. Europe PMC full text.
    pmcid = m.get("pmcid")
    if pmcid:
        st, body = http.get(f"https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML", kind="text")
        if st == 200 and body and accept(jats_to_text(body), "europepmc", f"PMC full text {pmcid}", strip_refs=False):
            return entry
        tried.append({"source": "europepmc", "url": pmcid, "result": f"status {st}"}) if st != 200 else None

    # 3. arXiv.
    arxiv = m.get("arxiv") or ref.get("arxiv")
    if arxiv:
        url = f"https://arxiv.org/pdf/{arxiv}"
        st, data = http.get(url, kind="bytes", cache=False)
        if st == 200 and data and accept(pdf_bytes_to_text(data), "arxiv", url):
            return entry
        tried.append({"source": "arxiv", "url": url, "result": f"status {st}"}) if st != 200 else None

    # 4. Open-access PDFs.
    urls = list(m.get("pdf_urls") or [])
    if doi and re.match(r"10\.1101/(?:\d{6}|\d{4}\.\d{2}\.\d{2}\.)", doi):
        urls.append(f"https://www.biorxiv.org/content/{doi}.full.pdf")
    if doi and mailto:
        st, body = http.get(f"https://api.unpaywall.org/v2/{doi}", {"email": mailto})
        if st == 200 and isinstance(body, dict):
            for loc in [body.get("best_oa_location")] + (body.get("oa_locations") or []):
                if loc and loc.get("url_for_pdf"):
                    urls.append(loc["url_for_pdf"])
                if loc and loc.get("url_for_landing_page"):
                    m.setdefault("_landing", loc["url_for_landing_page"])
    for url in list(dict.fromkeys(u for u in urls if u))[:6]:
        st, data = http.get(url, kind="bytes", cache=False)
        if st != 200 or not data:
            tried.append({"source": "oa_pdf", "url": url, "result": f"status {st}"})
            continue
        txt = pdf_bytes_to_text(data) if data[:5].startswith(b"%PDF") else html_to_text(data.decode("utf-8", errors="replace"))
        if accept(txt, "oa_pdf", url):
            return entry

    # 5. Landing page.
    for url in [m.get("oa_url"), m.get("landing_url"), m.get("_landing")]:
        if not url or url in urls:
            continue
        st, data = http.get(url, kind="bytes", cache=False)
        if st == 200 and data:
            txt = pdf_bytes_to_text(data) if data[:5].startswith(b"%PDF") else html_to_text(data.decode("utf-8", errors="replace"))
            if accept(txt, "landing_page", url):
                return entry
        else:
            tried.append({"source": "landing_page", "url": url, "result": f"status {st}"})
    return entry


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("workdir")
    ap.add_argument("--local-dir", action="append", default=[], help="Folder of PDFs to search (recursively)")
    ap.add_argument("--only", help="Comma-separated ref_ids")
    ap.add_argument("--no-download", action="store_true", help="Use only local PDFs and abstracts")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--mailto", default=os.environ.get("CITECHECK_MAILTO"))
    args = ap.parse_args(argv)

    wd = Path(args.workdir)
    ex = load_json(wd / "extraction.json")
    look = load_json(wd / "lookup.json", {"results": {}}) or {"results": {}}
    if not ex:
        raise SystemExit("Run extract_manuscript.py first.")
    outdir = wd / "fulltext"
    outdir.mkdir(parents=True, exist_ok=True)
    lib = LocalLibrary([Path(d).expanduser() for d in args.local_dir], wd / "cache" / "local_pdfs.json") if args.local_dir else None
    if lib:
        eprint(f"Indexed {len(lib.items)} local PDFs")
    http = Http(wd / "cache" / "http", mailto=args.mailto, timeout=40)
    only = set(args.only.split(",")) if args.only else None
    refs = [r for r in ex["references"] if r.get("n_citations", 1) and (not only or r["ref_id"] in only)]
    index = load_json(wd / "fulltext_index.json", {}) if only else {}
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futs = {pool.submit(fetch_one, r, look["results"].get(r["ref_id"]), http, lib, outdir, not args.no_download, args.mailto): r for r in refs}
        for f in as_completed(futs):
            r = futs[f]
            try:
                e = f.result()
            except Exception as exc:
                e = {"ref_id": r["ref_id"], "level": "none", "error": repr(exc), "tried": []}
            index[r["ref_id"]] = e
            eprint(f"{r['ref_id']}: {e['level']}" + (f" via {e.get('source')}" if e.get("source") else ""))
    save_json(dict(sorted(index.items())), wd / "fulltext_index.json")
    lv = {}
    for e in index.values():
        lv[e["level"]] = lv.get(e["level"], 0) + 1
    print("Evidence available: " + ", ".join(f"{k}={v}" for k, v in sorted(lv.items())))
    if http.host_down:
        print("UNREACHABLE: " + "; ".join(f"{h} ({m})" for h, m in http.host_down.items()))
    print(f"Wrote {wd / 'fulltext_index.json'}")


if __name__ == "__main__":
    main()

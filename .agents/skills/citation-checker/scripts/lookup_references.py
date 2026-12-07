#!/usr/bin/env python3
"""Check that each reference exists and that its metadata is right.

Usage:
    python lookup_references.py WORKDIR [--only r001,r005] [--refresh] [--workers 4]
                                [--sources crossref,openalex,...] [--mailto you@example.org]

Reads WORKDIR/extraction.json, writes WORKDIR/lookup.json. HTTP responses are cached in
WORKDIR/cache/http so reruns are cheap.

What is sent to outside services: only the reference metadata (titles, author
surnames, years, DOIs and other identifiers). Manuscript text is never sent.

Sources (all free, no key needed): Crossref, OpenAlex, Semantic Scholar, Europe PMC,
NCBI PubMed (fallback), arXiv, DataCite, doi.org content negotiation, Open Library,
Google Books, and the Wayback Machine for URLs. Optional environment variables:
    CITECHECK_MAILTO   email for Crossref/OpenAlex "polite pool" (only if the user gives one)
    S2_API_KEY         Semantic Scholar API key (higher rate limit)
    NCBI_API_KEY       NCBI E-utilities key
    OPENALEX_API_KEY   OpenAlex API key
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import sys
import threading
import time
import urllib.parse
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from cc_common import (clean_doi, eprint, load_json, norm_text, parse_person,  # noqa: E402
                       same_surname, save_json, short_ref, title_similarity, tokens)

try:
    import requests  # type: ignore
except ImportError:  # pragma: no cover
    requests = None

ALL_SOURCES = ["crossref", "openalex", "semanticscholar", "europepmc", "pubmed", "arxiv", "datacite", "doiorg", "books", "url"]

MIN_INTERVAL = {  # seconds between requests to one host
    "api.crossref.org": 0.12, "api.openalex.org": 0.12, "api.semanticscholar.org": 1.1, "www.ebi.ac.uk": 0.15,
    "eutils.ncbi.nlm.nih.gov": 0.35, "export.arxiv.org": 3.1, "api.datacite.org": 0.2, "doi.org": 0.2,
    "openlibrary.org": 0.6, "www.googleapis.com": 0.3, "archive.org": 0.5,
}

# ---------------------------------------------------------------------------
# HTTP with caching, rate limiting and host health tracking
# ---------------------------------------------------------------------------


class Http:
    def __init__(self, cache_dir: Path, refresh: bool = False, mailto: str | None = None, timeout: int = 25):
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.refresh = refresh
        self.mailto = mailto
        self.timeout = timeout
        self.lock = threading.Lock()
        self.last: dict[str, float] = {}
        self.host_fail: dict[str, int] = {}
        self.host_down: dict[str, str] = {}
        self.host_ok: set[str] = set()
        ua = "citation-checker/1.0 (manuscript reference verification)"
        if mailto:
            ua += f" mailto:{mailto}"
        self.ua = ua
        self.session = requests.Session() if requests else None
        if self.session:
            self.session.headers.update({"User-Agent": ua})

    def _wait(self, host: str):
        gap = MIN_INTERVAL.get(host, 0.2)
        with self.lock:
            now = time.time()
            t = max(self.last.get(host, 0) + gap, now)
            self.last[host] = t
        if t > now:
            time.sleep(t - now)

    def get(self, url: str, params: dict | None = None, headers: dict | None = None, kind: str = "json", cache: bool = True):
        """Return (status, body) where body is parsed JSON, text, or bytes. status None = network failure."""
        if params:
            url = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(params, doseq=True)
        host = urllib.parse.urlparse(url).netloc
        if host in self.host_down:
            return None, f"host unreachable earlier: {self.host_down[host]}"
        key = hashlib.sha1((url + json.dumps(headers or {}, sort_keys=True)).encode()).hexdigest()
        cpath = self.cache_dir / f"{key}.json"
        if cache and not self.refresh and cpath.exists() and kind != "bytes":
            try:
                c = json.loads(cpath.read_text())
                return c["status"], c["body"]
            except Exception:
                pass
        if not self.session:
            return None, "python 'requests' is not installed"
        backoff = 2.0
        for attempt in range(4):
            self._wait(host)
            try:
                r = self.session.get(url, headers=headers or {}, timeout=self.timeout, allow_redirects=True)
            except Exception as exc:  # connection refused, proxy block, DNS, timeout
                msg = f"{type(exc).__name__}: {str(exc)[:160]}"
                # After a redirect the failing host is not the one we asked; blame the right one.
                req = getattr(exc, "request", None)
                bad = urllib.parse.urlparse(getattr(req, "url", None) or url).netloc or host
                with self.lock:
                    self.host_fail[bad] = self.host_fail.get(bad, 0) + 1
                    if self.host_fail[bad] >= 3 and bad not in self.host_ok:
                        self.host_down[bad] = msg
                if attempt < 1:
                    time.sleep(backoff)
                    continue
                return None, msg
            if r.status_code in (429, 500, 502, 503, 504) and attempt < 3:
                ra = r.headers.get("Retry-After")
                time.sleep(float(ra) if ra and ra.isdigit() else backoff)
                backoff *= 2
                continue
            if r.status_code in (403, 407) and "proxy" in (r.headers.get("server", "") + r.text[:300]).lower():
                with self.lock:
                    self.host_down[host] = f"HTTP {r.status_code} from network proxy"
                return None, self.host_down[host]
            with self.lock:
                self.host_ok.add(host)
                self.host_fail[host] = 0
            if kind == "bytes":
                return r.status_code, r.content
            if kind == "json":
                try:
                    body = r.json()
                except ValueError:
                    body = None if r.status_code != 200 else {"_raw": r.text[:2000]}
            else:
                body = r.text
            if cache and r.status_code in (200, 404, 400):
                try:
                    cpath.write_text(json.dumps({"status": r.status_code, "body": body}))
                except Exception:
                    pass
            return r.status_code, body
        return None, "retries exhausted"


# ---------------------------------------------------------------------------
# Normalized candidate records
# ---------------------------------------------------------------------------

def _cand(source, **kw) -> dict:
    c = {"source": source}
    c.update({k: v for k, v in kw.items() if v not in (None, "", [], {})})
    if c.get("doi"):
        c["doi"] = clean_doi(c["doi"])
    return c


def _strip_tags(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or "")).strip() or None


def from_crossref(m: dict) -> dict:
    def year_of(*keys):
        for k in keys:
            dp = (m.get(k) or {}).get("date-parts")
            if dp and dp[0] and dp[0][0]:
                return str(dp[0][0])
        return None
    authors = []
    for a in m.get("author", []) or []:
        if a.get("family"):
            authors.append({"family": a["family"], "given": a.get("given", "")})
        elif a.get("name"):
            authors.append({"family": a["name"], "given": "", "literal": True})
    links = [l.get("URL") for l in m.get("link", []) or [] if "pdf" in (l.get("content-type") or "")]
    rel = m.get("relation") or {}
    return _cand(
        "crossref", doi=m.get("DOI"), title=_strip_tags((m.get("title") or [None])[0]), subtitle=_strip_tags((m.get("subtitle") or [None])[0]),
        authors=authors, year=year_of("issued", "published-print", "published-online", "created"),
        alt_years=sorted({y for y in (year_of(k) for k in ("issued", "published-print", "published-online")) if y}),
        container=(m.get("container-title") or [None])[0], short_container=(m.get("short-container-title") or [None])[0],
        volume=m.get("volume"), issue=m.get("issue"), pages=m.get("page") or m.get("article-number"),
        type=m.get("type"), subtype=m.get("subtype"), publisher=m.get("publisher"), url=m.get("URL"),
        abstract=_strip_tags(m.get("abstract")), pdf_urls=links, crossref_score=m.get("score"),
        update_to=m.get("update-to"),
        is_preprint_of=[r.get("id") for r in rel.get("is-preprint-of", [])],
        has_preprint=[r.get("id") for r in rel.get("has-preprint", [])],
        has_version=[r.get("id") for r in rel.get("has-version", [])],
    )


def from_openalex(w: dict) -> dict:
    authors = []
    for a in w.get("authorships", []) or []:
        nm = (a.get("author") or {}).get("display_name") or a.get("raw_author_name")
        if nm:
            authors.append(parse_person(nm))
    abstract = None
    inv = w.get("abstract_inverted_index")
    if inv:
        pos = {}
        for word, idxs in inv.items():
            for i in idxs:
                pos[i] = word
        abstract = " ".join(pos[i] for i in sorted(pos))
    loc = w.get("primary_location") or {}
    best = w.get("best_oa_location") or {}
    ids = w.get("ids") or {}
    pdfs = [x for x in [best.get("pdf_url"), loc.get("pdf_url")] + [l.get("pdf_url") for l in (w.get("locations") or [])] if x]
    b = w.get("biblio") or {}
    pages = b.get("first_page") and (b["first_page"] + (f"-{b['last_page']}" if b.get("last_page") else ""))
    pmid = (ids.get("pmid") or "").rsplit("/", 1)[-1] or None
    pmcid = (ids.get("pmcid") or "").rstrip("/").rsplit("/", 1)[-1] or None
    if pmcid and not pmcid.upper().startswith("PMC"):
        pmcid = "PMC" + pmcid
    return _cand(
        "openalex", openalex_id=w.get("id"), doi=w.get("doi"), title=w.get("title") or w.get("display_name"), authors=authors,
        year=w.get("publication_year") and str(w["publication_year"]), container=(loc.get("source") or {}).get("display_name"),
        volume=b.get("volume"), issue=b.get("issue"), pages=pages, type=w.get("type"), is_retracted=w.get("is_retracted"),
        abstract=abstract, pdf_urls=list(dict.fromkeys(pdfs)), oa_url=(w.get("open_access") or {}).get("oa_url"),
        landing_url=best.get("landing_page_url") or loc.get("landing_page_url"), pmid=pmid, pmcid=pmcid and pmcid.upper(),
        cited_by_count=w.get("cited_by_count"),
    )


def from_s2(p: dict) -> dict:
    ext = p.get("externalIds") or {}
    return _cand(
        "semanticscholar", s2_id=p.get("paperId"), doi=ext.get("DOI"), arxiv=ext.get("ArXiv"), pmid=ext.get("PubMed"),
        pmcid=ext.get("PubMedCentral") and ("PMC" + str(ext["PubMedCentral"]).lstrip("PMC")), title=p.get("title"),
        authors=[parse_person(a.get("name", "")) for a in p.get("authors") or []], year=p.get("year") and str(p["year"]),
        container=(p.get("journal") or {}).get("name") or p.get("venue"), abstract=p.get("abstract"),
        pdf_urls=[(p.get("openAccessPdf") or {}).get("url")] if (p.get("openAccessPdf") or {}).get("url") else [],
        type=",".join(p.get("publicationTypes") or []) or None, match_score=p.get("matchScore"),
    )


def from_europepmc(r: dict) -> dict:
    authors = []
    for a in ((r.get("authorList") or {}).get("author") or []):
        if a.get("lastName"):
            authors.append({"family": a["lastName"], "given": a.get("firstName", "")})
        elif a.get("collectiveName"):
            authors.append({"family": a["collectiveName"], "given": "", "literal": True})
    ji = r.get("journalInfo") or {}
    pubtypes = (r.get("pubTypeList") or {}).get("pubType") or []
    corr = (r.get("commentCorrectionList") or {}).get("commentCorrection") or []
    retraction_notices = [c for c in corr if "retraction" in (c.get("type") or "").lower() and "of" not in (c.get("type") or "").lower()]
    ft = [u.get("url") for u in ((r.get("fullTextUrlList") or {}).get("fullTextUrl") or [])
          if u.get("availabilityCode") in ("OA", "F") and u.get("documentStyle") in ("pdf", "html")]
    return _cand(
        "europepmc", epmc_id=f"{r.get('source')}:{r.get('id')}", doi=r.get("doi"), pmid=r.get("pmid"), pmcid=r.get("pmcid"),
        title=(r.get("title") or "").rstrip(".") or None, authors=authors, year=r.get("pubYear"),
        container=(ji.get("journal") or {}).get("title"), volume=ji.get("volume"), issue=ji.get("issue"),
        pages=r.get("pageInfo"), abstract=_strip_tags(r.get("abstractText")), is_oa=r.get("isOpenAccess") == "Y",
        in_epmc=r.get("inEPMC") == "Y", pubtypes=pubtypes,
        is_retracted=True if any("retracted publication" in str(t).lower() for t in pubtypes) or retraction_notices else None,
        retraction_notices=[f"{c.get('source')}:{c.get('id')} {c.get('reference', '')}".strip() for c in retraction_notices],
        pdf_urls=ft, type="preprint" if r.get("source") == "PPR" else None,
    )


def from_pubmed_summary(uid: str, d: dict) -> dict:
    ids = {a.get("idtype"): a.get("value") for a in d.get("articleids", [])}
    ym = re.search(r"(1[5-9]\d\d|20\d\d)", d.get("pubdate", "") or "")
    return _cand(
        "pubmed", pmid=uid, doi=ids.get("doi"), pmcid=(ids.get("pmc") or "").upper() or None, title=(d.get("title") or "").rstrip("."),
        authors=[parse_person(a.get("name", "")) for a in d.get("authors", []) if a.get("authtype", "Author") == "Author"],
        year=ym.group(1) if ym else None, container=d.get("fulljournalname") or d.get("source"), volume=d.get("volume"),
        issue=d.get("issue"), pages=d.get("pages"), pubtypes=d.get("pubtype"),
        is_retracted=True if "Retracted Publication" in (d.get("pubtype") or []) else None,
    )


def from_csl(item: dict, source: str) -> dict:
    authors = [{"family": a.get("family") or a.get("literal", ""), "given": a.get("given", "")} for a in item.get("author", []) or []]
    dp = ((item.get("issued") or {}).get("date-parts") or [[None]])
    year = str(dp[0][0]) if dp and dp[0] and dp[0][0] else None
    title = item.get("title")
    if isinstance(title, list):
        title = title[0] if title else None
    cont = item.get("container-title")
    if isinstance(cont, list):
        cont = cont[0] if cont else None
    return _cand(source, doi=item.get("DOI"), title=title, authors=authors, year=year, container=cont, volume=item.get("volume"),
                 issue=item.get("issue"), pages=item.get("page"), type=item.get("type"), publisher=item.get("publisher"), url=item.get("URL"))


def from_datacite(d: dict) -> dict:
    a = d.get("attributes") or {}
    authors = []
    for c in a.get("creators") or []:
        if c.get("familyName"):
            authors.append({"family": c["familyName"], "given": c.get("givenName", "")})
        elif c.get("name"):
            authors.append(parse_person(c["name"]) if "," in c["name"] else {"family": c["name"], "given": "", "literal": True})
    return _cand("datacite", doi=a.get("doi"), title=((a.get("titles") or [{}])[0]).get("title"), authors=authors,
                 year=a.get("publicationYear") and str(a["publicationYear"]), container=a.get("publisher") if isinstance(a.get("publisher"), str) else (a.get("publisher") or {}).get("name"),
                 type=(a.get("types") or {}).get("resourceTypeGeneral"), url=a.get("url"))


def from_arxiv_entry(e: ET.Element) -> dict:
    A = "{http://www.w3.org/2005/Atom}"
    X = "{http://arxiv.org/schemas/atom}"
    aid = (e.findtext(A + "id") or "").rsplit("/abs/", 1)[-1]
    base = re.sub(r"v\d+$", "", aid)
    pdf = next((l.get("href") for l in e.findall(A + "link") if l.get("title") == "pdf"), None)
    if pdf and pdf.startswith("http://"):
        pdf = "https://" + pdf[len("http://"):]
    return _cand("arxiv", arxiv=base, title=re.sub(r"\s+", " ", e.findtext(A + "title") or "").strip(),
                 authors=[parse_person(a.findtext(A + "name") or "") for a in e.findall(A + "author")],
                 year=(e.findtext(A + "published") or "")[:4] or None, abstract=re.sub(r"\s+", " ", e.findtext(A + "summary") or "").strip(),
                 doi=e.findtext(X + "doi"), journal_ref=e.findtext(X + "journal_ref"), pdf_urls=[pdf] if pdf else [],
                 type="preprint", container="arXiv")


# ---------------------------------------------------------------------------
# Source queries
# ---------------------------------------------------------------------------

class Sources:
    def __init__(self, http: Http, enabled: list[str], mailto: str | None):
        self.http = http
        self.enabled = set(enabled)
        self.mailto = mailto
        self.s2_headers = {"x-api-key": os.environ["S2_API_KEY"]} if os.environ.get("S2_API_KEY") else {}

    def _mt(self, params):
        if self.mailto:
            params["mailto"] = self.mailto
        return params

    # Crossref
    def crossref_doi(self, doi):
        st, body = self.http.get(f"https://api.crossref.org/works/{urllib.parse.quote(doi, safe='/()._-;:')}", self._mt({}))
        if st == 200 and isinstance(body, dict) and body.get("message"):
            return st, from_crossref(body["message"])
        return st, None

    def crossref_search(self, ref, rows=5):
        q = ref.get("raw") if ref.get("source") in ("reference_list", "footnote", "thebibliography", "bbl") else None
        if not q:
            parts = [ref.get("title") or ""] + [a.get("family", "") for a in (ref.get("authors") or [])[:3]] + [ref.get("container") or "", ref.get("year") or ""]
            q = " ".join(p for p in parts if p)
        q = re.sub(r"https?://\S+|doi:\s*\S+", " ", q)[:600]
        if len(q.strip()) < 8:
            return None, []
        st, body = self.http.get("https://api.crossref.org/works", self._mt({"query.bibliographic": q, "rows": rows}))
        if st == 200 and isinstance(body, dict):
            return st, [from_crossref(m) for m in (body.get("message") or {}).get("items", [])]
        return st, []

    def crossref_journal(self, name):
        """Best-matching journal in Crossref's title list: (status, {'title','issn':[...]}|None)."""
        st, body = self.http.get("https://api.crossref.org/journals", self._mt({"query": name[:200], "rows": 10}))
        if st != 200 or not isinstance(body, dict):
            return st, None
        best, best_s = None, 0.0
        for it in (body.get("message") or {}).get("items", []):
            sc = journal_similarity(name, it.get("title"))
            if sc > best_s and it.get("ISSN"):
                best, best_s = it, sc
        if not best or best_s < 0.8:
            return st, None
        return st, {"title": best.get("title"), "issn": best.get("ISSN"), "similarity": round(best_s, 2)}

    def crossref_journal_works(self, issn, year, max_pages=4):
        """Every work Crossref has for one ISSN in one publication year (volume, pages, first author)."""
        items, cursor, st = [], "*", None
        for _ in range(max_pages):
            st, body = self.http.get(f"https://api.crossref.org/journals/{issn}/works", self._mt({
                "filter": f"from-pub-date:{year}-01-01,until-pub-date:{year}-12-31", "rows": 1000, "cursor": cursor,
                "select": "DOI,title,volume,issue,page,author,type"}))
            if st != 200 or not isinstance(body, dict):
                break
            msg = body.get("message") or {}
            got = msg.get("items", [])
            items += got
            cursor = msg.get("next-cursor")
            if len(got) < 1000 or not cursor:
                break
        return st, items

    def crossref_updates(self, doi):
        st, body = self.http.get("https://api.crossref.org/works", self._mt({"filter": f"updates:{doi}", "rows": 20}))
        out = []
        if st == 200 and isinstance(body, dict):
            for m in (body.get("message") or {}).get("items", []):
                for u in m.get("update-to", []) or []:
                    if clean_doi(u.get("DOI")) == doi:
                        dp = ((u.get("updated") or {}).get("date-parts") or [[None]])[0]
                        out.append({"type": (u.get("type") or "").lower(), "label": u.get("label"), "notice_doi": m.get("DOI"),
                                    "date": "-".join(f"{x:02d}" if isinstance(x, int) and x < 100 else str(x) for x in dp if x), "source": (u.get("source") or "crossref")})
        return st, out

    # OpenAlex
    def _oa_params(self, params):
        params = self._mt(params)
        if os.environ.get("OPENALEX_API_KEY"):
            params["api_key"] = os.environ["OPENALEX_API_KEY"]
        return params

    def openalex_doi(self, doi):
        st, body = self.http.get(f"https://api.openalex.org/works/doi:{urllib.parse.quote(doi, safe='/()._-;:')}", self._oa_params({}))
        return st, (from_openalex(body) if st == 200 and isinstance(body, dict) and body.get("id") else None)

    def openalex_search(self, ref):
        t = ref.get("title") or ""
        if len(t) < 8:
            return None, []
        t = re.sub(r"[,:;!?|&()\[\]\"']", " ", t)
        st, body = self.http.get("https://api.openalex.org/works", self._oa_params({"search": t[:300], "per_page": 5}))
        if st == 200 and isinstance(body, dict):
            return st, [from_openalex(w) for w in body.get("results", [])]
        return st, []

    # Semantic Scholar
    S2_FIELDS = "title,authors,year,venue,journal,externalIds,openAccessPdf,abstract,publicationTypes"

    def s2_id(self, ident):
        st, body = self.http.get(f"https://api.semanticscholar.org/graph/v1/paper/{urllib.parse.quote(ident, safe=':/._-()')}",
                                 {"fields": self.S2_FIELDS}, headers=self.s2_headers)
        return st, (from_s2(body) if st == 200 and isinstance(body, dict) and body.get("paperId") else None)

    def s2_match(self, ref):
        t = ref.get("title")
        if not t or len(t) < 8:
            return None, []
        st, body = self.http.get("https://api.semanticscholar.org/graph/v1/paper/search/match", {"query": t[:300], "fields": self.S2_FIELDS},
                                 headers=self.s2_headers)
        if st == 200 and isinstance(body, dict):
            return st, [from_s2(p) for p in body.get("data", [])]
        return st, []

    # Europe PMC
    def europepmc(self, query, rows=5):
        st, body = self.http.get("https://www.ebi.ac.uk/europepmc/webservices/rest/search",
                                 {"query": query, "format": "json", "resultType": "core", "pageSize": rows})
        if st == 200 and isinstance(body, dict):
            return st, [from_europepmc(r) for r in (body.get("resultList") or {}).get("result", [])]
        return st, []

    # PubMed (fallback when Europe PMC is unreachable)
    def pubmed_ids(self, ids):
        params = {"db": "pubmed", "id": ",".join(ids), "retmode": "json"}
        if os.environ.get("NCBI_API_KEY"):
            params["api_key"] = os.environ["NCBI_API_KEY"]
        st, body = self.http.get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi", params)
        if st == 200 and isinstance(body, dict):
            res = body.get("result") or {}
            return st, [from_pubmed_summary(u, res[u]) for u in res.get("uids", []) if u in res]
        return st, []

    def pubmed_title(self, title):
        params = {"db": "pubmed", "term": f"{title}[ti]", "retmode": "json", "retmax": 5}
        if os.environ.get("NCBI_API_KEY"):
            params["api_key"] = os.environ["NCBI_API_KEY"]
        st, body = self.http.get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi", params)
        if st == 200 and isinstance(body, dict):
            ids = (body.get("esearchresult") or {}).get("idlist") or []
            if ids:
                return self.pubmed_ids(ids)
        return st, []

    # arXiv
    def arxiv(self, id_list=None, title=None):
        params = {"max_results": 5}
        if id_list:
            params["id_list"] = id_list
        else:
            t = re.sub(r"[^\w\s]", " ", title or "")
            params["search_query"] = "ti:" + "+AND+ti:".join(w for w in t.split()[:12])
        url = "https://export.arxiv.org/api/query?" + "&".join(f"{k}={v}" if k == "search_query" else f"{k}={urllib.parse.quote(str(v))}" for k, v in params.items())
        st, body = self.http.get(url, kind="text")
        if st == 200 and body:
            try:
                root = ET.fromstring(body)
            except ET.ParseError:
                return st, []
            return st, [from_arxiv_entry(e) for e in root.findall("{http://www.w3.org/2005/Atom}entry") if e.findtext("{http://www.w3.org/2005/Atom}title")]
        return st, []

    # DataCite and doi.org
    def datacite(self, doi):
        st, body = self.http.get(f"https://api.datacite.org/dois/{urllib.parse.quote(doi, safe='')}")
        return st, (from_datacite(body["data"]) if st == 200 and isinstance(body, dict) and body.get("data") else None)

    def datacite_search(self, title):
        st, body = self.http.get("https://api.datacite.org/dois", {"query": f'titles.title:"{title[:200]}"', "page[size]": 5})
        if st == 200 and isinstance(body, dict):
            return st, [from_datacite(d) for d in body.get("data", [])]
        return st, []

    def doiorg(self, doi):
        st, body = self.http.get(f"https://doi.org/{urllib.parse.quote(doi, safe='/()._-;:')}",
                                 headers={"Accept": "application/vnd.citationstyles.csl+json"})
        if st == 200 and isinstance(body, dict) and (body.get("title") or body.get("DOI")):
            return st, from_csl(body, "doi.org")
        return st, None

    # Books
    def books(self, ref):
        out = []
        t = ref.get("title") or ""
        fam = (ref.get("authors") or [{}])[0].get("family", "") if ref.get("authors") else ""
        isbn = (ref.get("isbn") or "").replace("-", "").replace(" ", "")
        params = {"limit": 5}
        if isbn:
            params["isbn"] = isbn
        else:
            if len(t) < 4:
                return None, []
            params["title"] = t[:200]
            if fam:
                params["author"] = fam
        st, body = self.http.get("https://openlibrary.org/search.json", params)
        if st == 200 and isinstance(body, dict):
            for d in body.get("docs", [])[:5]:
                out.append(_cand("openlibrary", title=(d.get("title") or "") + (": " + d["subtitle"] if d.get("subtitle") else ""),
                                 authors=[parse_person(a) for a in d.get("author_name", [])[:8]],
                                 year=d.get("first_publish_year") and str(d["first_publish_year"]),
                                 publisher=(d.get("publisher") or [None])[0], isbn=(d.get("isbn") or [None])[0], type="book",
                                 url=f"https://openlibrary.org{d.get('key')}" if d.get("key") else None))
        if not out:
            q = f'isbn:{isbn}' if isbn else f'intitle:"{t[:150]}"' + (f"+inauthor:{fam}" if fam else "")
            st2, body2 = self.http.get("https://www.googleapis.com/books/v1/volumes", {"q": q, "maxResults": 5})
            if st2 == 200 and isinstance(body2, dict):
                for it in body2.get("items", []) or []:
                    v = it.get("volumeInfo") or {}
                    ym = re.search(r"\d{4}", v.get("publishedDate", "") or "")
                    out.append(_cand("googlebooks", title=(v.get("title") or "") + (": " + v["subtitle"] if v.get("subtitle") else ""),
                                     authors=[parse_person(a) for a in v.get("authors", [])], year=ym.group(0) if ym else None,
                                     publisher=v.get("publisher"), type="book", url=v.get("infoLink")))
            st = st or st2
        return st, out

    # URLs
    def url_status(self, url):
        st, body = self.http.get(url, kind="text", cache=True)
        title = None
        if st == 200 and isinstance(body, str):
            m = re.search(r"<title[^>]*>(.*?)</title>", body, flags=re.S | re.I)
            title = re.sub(r"\s+", " ", m.group(1)).strip()[:200] if m else None
        wb = None
        if st is None or st >= 400:
            s2, b2 = self.http.get("https://archive.org/wayback/available", {"url": url})
            if s2 == 200 and isinstance(b2, dict):
                snap = (b2.get("archived_snapshots") or {}).get("closest") or {}
                wb = snap.get("url")
        return {"url": url, "status": st, "page_title": title, "wayback": wb}


# ---------------------------------------------------------------------------
# Matching and discrepancy analysis
# ---------------------------------------------------------------------------

def journal_similarity(a: str | None, b: str | None) -> float:
    """Compare journal names, tolerating ISO abbreviations ('Nat Methods' ~ 'Nature Methods')."""
    if not a or not b:
        return 0.5
    ta = [t for t in norm_text(a).split() if t not in {"the", "of", "and"}]
    tb = [t for t in norm_text(b).split() if t not in {"the", "of", "and"}]
    if not ta or not tb:
        return 0.5
    if ta == tb:
        return 1.0
    short, long_ = (ta, tb) if len(" ".join(ta)) <= len(" ".join(tb)) else (tb, ta)
    j, hits = 0, 0
    for t in short:
        while j < len(long_) and not long_[j].startswith(t):
            j += 1
        if j < len(long_):
            hits += 1
            j += 1
    pref = hits / len(short)
    return max(pref * (0.95 if len(short) > 1 else 0.7), title_similarity(a, b))


def score_candidate(ref: dict, cand: dict) -> dict:
    ct, rt = cand.get("title") or "", ref.get("title") or ""
    if cand.get("subtitle") and rt and len(rt) > len(ct) + 5:
        ct = f"{ct}: {cand['subtitle']}"
    if rt:
        ts = title_similarity(rt, ct)
    else:  # only a raw string: share of candidate title tokens found in it
        toks = tokens(ct)
        raw = set(tokens(ref.get("raw", "")))
        ts = (sum(1 for t in toks if t in raw) / len(toks)) if toks else 0.0
    ra, ca = ref.get("authors") or [], cand.get("authors") or []
    if ra and ca:
        rf = ra[0].get("family", "")
        if same_surname(rf, ca[0].get("family")):
            au = 1.0
        elif any(same_surname(rf, a.get("family")) for a in ca[:12]):
            au = 0.6
        elif ra[0].get("literal") or ca[0].get("literal"):
            au = 0.5 if title_similarity(rf, ca[0].get("family", "")) > 0.6 else 0.2
        else:
            au = 0.0
    else:
        au = 0.5
    ry, cy = ref.get("year"), cand.get("year")
    if ry and cy:
        d = abs(int(ry) - int(cy)) if ry.isdigit() and cy.isdigit() else 9
        if ry in (cand.get("alt_years") or []):
            d = 0  # matches the print or the online-first year
        yr = 1.0 if d == 0 else (0.75 if d == 1 else (0.3 if d == 2 else 0.0))
    else:
        yr = 0.5
    ct, rt = norm_text(cand.get("title") or ""), norm_text(ref.get("title") or "")
    if re.match(r"(?:book )?review(?:ed)? of |review |a review of ", ct) and not re.match(r"(?:book )?review", rt):
        ts *= 0.6  # a review of the cited book is not the book
    total = 0.62 * ts + 0.23 * au + 0.15 * yr
    return {"total": round(total, 3), "title": round(ts, 3), "author": au, "year": yr}


def discrepancies(ref: dict, m: dict) -> list[dict]:
    out = []

    def add(field, severity, claimed, found, msg):
        out.append({"field": field, "severity": severity, "claimed": claimed, "found": found, "message": msg})

    rt, mt = ref.get("title"), m.get("title")
    if mt:
        mt = re.sub(r"^\s*(?:retracted|withdrawn|retraction)(?:\s+(?:article|paper))?\s*[:.\-]\s*", "", mt, flags=re.I)
    if rt and mt:
        full_mt = mt + (f": {m['subtitle']}" if m.get("subtitle") else "")
        ts = max(title_similarity(rt, mt), title_similarity(rt, full_mt))
        main_plus_sub = norm_text(rt).startswith(norm_text(mt)) and re.match(r"\s*[:.]", rt[len(mt):] if rt.lower().startswith(mt.lower()) else "x")
        if ts < 0.97 and norm_text(rt) not in (norm_text(mt), norm_text(full_mt)) and not main_plus_sub:
            if ts >= 0.85 and m.get("type") in ("software", "dataset"):
                pass  # repository release titles ("owner/repo: v1.0") rarely match the cited form
            else:
                add("title", "minor" if ts >= 0.8 else "major", rt, full_mt,
                    "Title wording differs from the published record." if ts >= 0.8 else "Title differs substantially from the matched record.")
    ry, my = ref.get("year"), m.get("year")
    if ry and my and ry != my and ry not in (m.get("alt_years") or []):
        d = abs(int(ry) - int(my)) if ry.isdigit() and my.isdigit() else 99
        add("year", "minor" if d == 1 else "major", ry, my,
            "Year off by one (often online-first vs print date)." if d == 1 else "Publication year is wrong.")
    ra, ma = ref.get("authors") or [], m.get("authors") or []
    if ra and ma:
        rf, mf = ra[0].get("family", ""), ma[0].get("family", "")
        if not same_surname(rf, mf) and not (ra[0].get("literal") and title_similarity(rf, mf) > 0.6):
            pos = next((i for i, a in enumerate(ma[:30]) if same_surname(rf, a.get("family"))), None)
            if pos is not None:
                add("authors", "major", rf, mf, f"First author is wrong: '{rf}' is author #{pos + 1}; the first author is '{mf}'.")
            else:
                add("authors", "major", rf, mf, f"First author '{rf}' does not appear in the author list (first author: '{mf}').")
        explicit = [a for a in ra if a.get("family", "").lower() not in ("others", "et al", "et al.")]
        has_etal = len(explicit) < len(ra) or "et al" in (ref.get("raw") or "")
        group_cited = len(explicit) == 1 and explicit[0].get("literal")  # "Wellcome Trust Case Control Consortium"
        if group_cited:
            pass
        elif not has_etal and len(ma) and abs(len(explicit) - len(ma)) >= 1 and len(explicit) < 20:
            missing = [a.get("family") for a in ma if not any(same_surname(a.get("family"), b.get("family")) for b in explicit)]
            extra = [a.get("family") for a in explicit if not any(same_surname(a.get("family"), b.get("family")) for b in ma)]
            if missing or extra:
                msg = f"Author list has {len(explicit)} names; the record has {len(ma)}."
                if missing:
                    msg += f" Missing: {', '.join(missing[:6])}{'...' if len(missing) > 6 else ''}."
                if extra:
                    msg += f" Not in record: {', '.join(extra[:6])}."
                add("authors", "minor", len(explicit), len(ma), msg)
        else:
            extra = [a.get("family") for a in explicit[:10] if not any(same_surname(a.get("family"), b.get("family")) for b in ma)]
            if extra:
                add("authors", "minor", ", ".join(extra), None, f"Listed author(s) not found in the record: {', '.join(extra)}.")
    rc, mc = ref.get("container"), m.get("container") or m.get("short_container")
    if rc and mc and ref.get("type") not in ("book", "chapter"):
        js = max([journal_similarity(rc, mc)] + ([journal_similarity(rc, m["short_container"])] if m.get("short_container") else []))
        preprint_match = m.get("source") == "arxiv" or m.get("type") in ("posted-content", "preprint") or _is_biorxiv_doi(m.get("doi"))
        if js < 0.6 and not ({"arxiv", "biorxiv", "medrxiv"} & set(norm_text(rc).split())):
            if preprint_match:
                add("container", "info", rc, mc, f"Matched the preprint ({mc}); the cited venue '{rc}' was not confirmed by the sources queried.")
            else:
                add("container", "major" if js < 0.3 else "minor", rc, mc, "Journal/venue differs from the matched record.")
    for f in ("volume", "issue"):
        if ref.get(f) and m.get(f) and str(ref[f]).strip() != str(m[f]).strip():
            add(f, "minor", ref[f], m[f], f"{f.capitalize()} differs.")
    rp, mp = ref.get("pages"), m.get("pages")
    if rp and mp:
        r0 = re.split(r"[-–]", str(rp))[0].strip().lstrip("e")
        m0 = re.split(r"[-–]", str(mp))[0].strip().lstrip("e")
        if r0 and m0 and r0 != m0:
            add("pages", "minor", rp, mp, "Page range differs.")
    if ref.get("doi") and m.get("doi") and clean_doi(ref["doi"]) != clean_doi(m["doi"]):
        add("doi", "major", ref["doi"], m["doi"], "The DOI given does not belong to this work.")
    if not ref.get("doi") and m.get("doi"):
        add("doi", "info", None, m["doi"], "No DOI given; one exists.")
    return out


def classify(ref: dict, best: dict | None, best_score: dict | None, doi_mismatch: dict | None, n_agree: int) -> tuple[str, str]:
    if best is None or best_score is None:
        return "not_found", "low"
    t, tot = best_score["title"], best_score["total"]
    if t >= 0.85 and tot >= 0.80:
        status = "verified"
    elif t >= 0.72 and tot >= 0.66 and (best_score["author"] > 0 or not ref.get("authors")):
        status = "probable_match"
    else:
        return "not_found", "low"
    conf = "high" if (t >= 0.93 and best_score["author"] >= 0.6 and n_agree >= 2) else ("medium" if status == "verified" else "low")
    return status, conf


# ---------------------------------------------------------------------------
# Per-reference pipeline
# ---------------------------------------------------------------------------

NONSCHOLARLY_TYPES = {"web", "software", "legal", "news", "patent", "manual"}


def _choose_doi(ref: dict, best: dict, scored: list) -> str | None:
    """Pick a DOI for a work whose best record has none (e.g. an arXiv match).

    A DOI is suggested only when it is trustworthy: given by two sources, or by a
    non-preprint record whose venue matches the cited one. Otherwise an arXiv match
    gets its canonical arXiv DOI.
    """
    votes: dict[str, set] = {}
    solid: set = set()
    for s, c in scored:
        d = c.get("doi")
        if not d or s["title"] < 0.9 or s["author"] < 0.6:
            continue
        votes.setdefault(d, set()).add(c["source"])
        if c.get("type") not in ("posted-content", "preprint") and journal_similarity(ref.get("container"), c.get("container")) >= 0.6:
            solid.add(d)
    agreed = [d for d, v in votes.items() if len(v) >= 2 or d in solid]
    if agreed:
        return sorted(agreed, key=lambda d: -len(votes[d]))[0]
    if best.get("arxiv"):
        return f"10.48550/arxiv.{best['arxiv']}"
    return None


def _enrich(merged: dict, src: "Sources", note) -> None:
    """Fill in abstract, PMCID, open-access links and retraction flags for the chosen DOI."""
    doi = merged.get("doi")
    if not doi:
        return
    agreeing = set(merged.get("sources_agreeing") or [])

    def absorb(c):
        if not c or clean_doi(c.get("doi")) != doi:
            return
        for k in ("pmid", "pmcid", "abstract", "oa_url", "landing_url", "openalex_id", "s2_id"):
            if not merged.get(k) and c.get(k):
                merged[k] = c[k]
        for u in c.get("pdf_urls") or []:
            if u not in merged.setdefault("pdf_urls", []):
                merged["pdf_urls"].append(u)
        if c.get("is_retracted"):
            merged["is_retracted"] = True
            merged.setdefault("retraction_sources", []).append(c["source"])
        for n in c.get("retraction_notices") or []:
            merged.setdefault("retraction_notices", []).append(n)

    if "openalex" not in agreeing and "openalex" in src.enabled:
        st, c = src.openalex_doi(doi)
        note("openalex", f"enrich doi:{doi}", st, int(bool(c)))
        absorb(c)
    if not merged.get("pmcid") and "europepmc" in src.enabled and not doi.startswith("10.48550/"):
        st, cs = src.europepmc(f'DOI:"{doi}"', 1)
        note("europepmc", f"enrich doi:{doi}", st, len(cs))
        for c in cs:
            absorb(c)
    if not merged.get("abstract") and "semanticscholar" in src.enabled:
        st, c = src.s2_id(f"DOI:{doi}")
        note("semanticscholar", f"enrich doi:{doi}", st, int(bool(c)))
        absorb(c)


def _page_range(pages) -> tuple[int, int] | None:
    """'1123-1131', '1123–31', '1123', 'e1003' -> (first, last) as integers, or None."""
    if not pages:
        return None
    m = re.match(r"\s*[A-Za-z]?(\d+)\s*(?:[-\u2010-\u2015]+\s*[A-Za-z]?(\d+))?", str(pages))
    if not m:
        return None
    a = int(m.group(1))
    if not m.group(2):
        return a, a
    b_s = m.group(2)
    b = int(b_s)
    if b < a and len(b_s) < len(m.group(1)):  # abbreviated end page: 1123-31
        b = int(m.group(1)[:len(m.group(1)) - len(b_s)] + b_s)
    return (a, b) if b >= a else (a, a)


def journal_occupancy(ref: dict, src: "Sources") -> dict | None:
    """For a reference that was not found: what does the cited journal actually hold
    at the cited volume and pages? A real journal, a plausible volume and pages that
    belong to other articles is the usual signature of a fabricated reference."""
    container, year = ref.get("container"), ref.get("year")
    if not container or not year or not str(year)[:4].isdigit():
        return None
    st, j = src.crossref_journal(container)
    out = {"journal_query": container, "status": st}
    if not j:
        out["journal_found"] = False
        out["summary"] = f"Crossref has no journal matching '{container}'." if st == 200 else "Crossref journal lookup failed."
        return out
    out.update(journal_found=True, journal=j["title"], issn=j["issn"])
    y = int(str(year)[:4])
    works = []
    for issn in j["issn"][:2]:
        st2, works = src.crossref_journal_works(issn, y)
        if works:
            break
    out["n_works_in_year"] = len(works)
    if not works:
        out["summary"] = f"Crossref lists no {y} articles for {j['title']}, so the cited volume and pages could not be checked."
        return out
    vol = str(ref.get("volume") or "").strip()
    in_vol = [w for w in works if vol and str(w.get("volume") or "").strip() == vol] if vol else works
    iss = str(ref.get("issue") or "").strip()
    if iss and any(w.get("issue") for w in in_vol):  # journals that restart page numbers each issue
        in_vol = [w for w in in_vol if str(w.get("issue") or "").strip() == iss]
    out["volume"] = vol or None
    out["issue"] = iss or None
    out["n_works_in_volume"] = len(in_vol) if vol else None
    cited = _page_range(ref.get("pages"))
    fam = ((ref.get("authors") or [{}])[0] or {}).get("family")

    def label(w):
        a = (w.get("author") or [{}])[0]
        first = a.get("family") or a.get("name") or "?"
        return {"doi": w.get("DOI"), "title": ((w.get("title") or [""])[0])[:200], "first_author": first,
                "volume": w.get("volume"), "pages": w.get("page")}

    overl = []
    if cited:
        for w in in_vol:
            pr = _page_range(w.get("page"))
            if pr and pr[0] <= cited[1] and cited[0] <= pr[1]:
                overl.append(label(w))
    out["cited_pages"] = ref.get("pages")
    out["overlapping"] = overl[:6]
    same_author = []
    if fam:
        for w in works:
            for a in (w.get("author") or [])[:1]:
                if a.get("family") and same_surname(a["family"], fam):
                    same_author.append(label(w))
    out["first_author_articles"] = same_author[:6]
    parts = []
    if vol and not in_vol:
        parts.append(f"Crossref has {len(works)} works from {j['title']} in {y} but none in volume {vol}" + (f" issue {iss}" if iss else "") + ".")
    elif overl:
        occ = "; ".join(f"pages {o['pages']} are '{o['title'][:90]}' ({o['first_author']} et al., {o['doi']})" for o in overl[:3])
        parts.append(f"In {j['title']} {y}" + (f" vol. {vol}" if vol else "") + (f"({iss})" if iss else "") + f", the cited pages {ref.get('pages')} belong to other articles: {occ}.")
    elif cited and in_vol and not any(w.get("page") for w in in_vol):
        held = [label(w) for w in in_vol[:3]]
        out["issue_contents"] = held
        parts.append(f"Crossref has no page numbers for {j['title']} {y}" + (f" vol. {vol}" if vol else "") + (f"({iss})" if iss else "")
                     + "; it holds " + "; ".join(f"'{h['title'][:90]}' ({h['first_author']} et al., {h['doi']})" for h in held)
                     + (f" and {len(in_vol) - 3} more" if len(in_vol) > 3 else "") + ".")
    elif cited:
        parts.append(f"No article in {j['title']} {y}" + (f" vol. {vol}" if vol else "") + f" covers pages {ref.get('pages')}.")
    if fam:
        parts.append(f"{len(same_author)} article(s) in {j['title']} {y} have a first author named {fam}"
                     + (": " + "; ".join(f"'{a['title'][:80]}' ({a['doi']})" for a in same_author[:3]) if same_author else "") + ".")
    out["summary"] = " ".join(parts)
    return out


def _is_biorxiv_doi(doi) -> bool:
    """bioRxiv/medRxiv DOIs are 10.1101/<digits> or 10.1101/2020.01.01.123456;
    Cold Spring Harbor journals share the prefix (10.1101/gr., 10.1101/gad.)."""
    return bool(re.match(r"10\.1101/(?:\d{6}|\d{4}\.\d{2}\.\d{2}\.)", clean_doi(doi) or ""))


def _find_published_version(pre: dict, src: "Sources") -> dict | None:
    """A journal article by the same first author, same or later year, with a similar
    title: the likely published version of a preprint that Crossref does not link."""
    fam = ((pre.get("authors") or [{}])[0] or {}).get("family")
    if not pre.get("title") or not fam:
        return None
    st, body = src.http.get("https://api.crossref.org/works", src._mt({
        "query.bibliographic": f"{pre['title']} {fam}"[:400], "filter": "type:journal-article", "rows": 8}))
    if st != 200 or not isinstance(body, dict):
        return None
    best, best_s = None, 0.0
    for it in (body.get("message") or {}).get("items", []):
        c = from_crossref(it)
        a0 = (c.get("authors") or [{}])[0].get("family")
        if not a0 or not same_surname(a0, fam) or not c.get("doi"):
            continue
        if pre.get("year") and c.get("year") and int(c["year"]) < int(pre["year"]):
            continue
        sim = title_similarity(pre["title"], c.get("title"))
        overlap = len(set(tokens(pre["title"])) & set(tokens(c.get("title") or ""))) / max(1, len(set(tokens(c.get("title") or ""))))
        sc = max(sim, overlap * 0.9)
        if sc > best_s:
            best, best_s = c, sc
    return best if best_s >= 0.6 else None


def check_reference(ref: dict, src: Sources) -> dict:
    res = {"ref_id": ref["ref_id"], "label": short_ref(ref), "queries": [], "errors": [], "candidates": []}
    cands: list[dict] = []

    def note(source, what, st, n):
        res["queries"].append({"source": source, "query": what, "status": st, "results": n})
        if st is None:
            res["errors"].append(f"{source}: unreachable")

    doi = clean_doi(ref.get("doi"))
    doi_record = None
    st = None
    on = src.enabled

    # 1. Identifiers.
    if doi:
        if "crossref" in on:
            st, c = src.crossref_doi(doi)
            note("crossref", f"doi:{doi}", st, int(bool(c)))
            if c:
                doi_record = c
        if doi_record is None and "doiorg" in on:
            st, c = src.doiorg(doi)
            note("doi.org", f"doi:{doi}", st, int(bool(c)))
            if c:
                doi_record = c
            elif st == 404:
                res["doi_registered"] = False
        if doi_record is None and "datacite" in on and st != 404:
            st, c = src.datacite(doi)
            note("datacite", f"doi:{doi}", st, int(bool(c)))
            doi_record = c
        if "openalex" in on:
            st, c = src.openalex_doi(doi)
            note("openalex", f"doi:{doi}", st, int(bool(c)))
            if c:
                cands.append(c)
                doi_record = doi_record or c
        if doi_record:
            cands.append(doi_record)
            res["doi_registered"] = True
    if ref.get("arxiv") and "arxiv" in on:
        st, cs = src.arxiv(id_list=ref["arxiv"])
        note("arxiv", f"id:{ref['arxiv']}", st, len(cs))
        cands += cs
    if ref.get("pmid"):
        if "europepmc" in on:
            st, cs = src.europepmc(f"EXT_ID:{ref['pmid']} AND SRC:MED", 1)
            note("europepmc", f"pmid:{ref['pmid']}", st, len(cs))
            cands += cs
            if st is None and "pubmed" in on:
                st, cs = src.pubmed_ids([ref["pmid"]])
                note("pubmed", f"pmid:{ref['pmid']}", st, len(cs))
                cands += cs

    # Does the DOI record match what the author wrote?
    doi_mismatch = None
    if doi_record:
        sc = score_candidate(ref, doi_record)
        if (ref.get("title") and sc["title"] < 0.6) or (not ref.get("title") and sc["total"] < 0.5):
            doi_mismatch = {"doi": doi, "resolves_to": short_ref(doi_record), "title": doi_record.get("title"), "score": sc}

    # 2. Searches (always when there is no DOI, or when the DOI looks wrong, or nothing matched).
    def best_now():
        scored = [(score_candidate(ref, c), c) for c in cands]
        scored.sort(key=lambda x: -x[0]["total"])
        return scored[0] if scored else (None, None)

    need_search = not doi_record or doi_mismatch is not None
    sc0, c0 = best_now()
    if sc0 is None or sc0["title"] < 0.85:
        need_search = True
    rtype = ref.get("type") or ""
    is_book = rtype in ("book", "chapter", "thesis") or bool(ref.get("isbn"))
    if need_search and rtype not in NONSCHOLARLY_TYPES:
        if "crossref" in on:
            st, cs = src.crossref_search(ref)
            note("crossref", "bibliographic search", st, len(cs))
            cands += cs
        sc0, c0 = best_now()
        if (sc0 is None or sc0["title"] < 0.9) and "openalex" in on:
            st, cs = src.openalex_search(ref)
            note("openalex", "title search", st, len(cs))
            cands += cs
        sc0, c0 = best_now()
        if (sc0 is None or sc0["title"] < 0.9) and "semanticscholar" in on:
            st, cs = src.s2_match(ref)
            note("semanticscholar", "title match", st, len(cs))
            cands += cs
        sc0, c0 = best_now()
        if (sc0 is None or sc0["title"] < 0.85) and ref.get("title") and "europepmc" in on:
            t = re.sub(r'["()\[\]:]', " ", ref["title"])[:250]
            st, cs = src.europepmc(f'TITLE:"{t}"')
            note("europepmc", "title search", st, len(cs))
            cands += cs
            if st is None and "pubmed" in on:
                st, cs = src.pubmed_title(t)
                note("pubmed", "title search", st, len(cs))
                cands += cs
        sc0, c0 = best_now()
        if (sc0 is None or sc0["title"] < 0.85) and ref.get("title") and "arxiv" in on:
            st, cs = src.arxiv(title=ref["title"])
            note("arxiv", "title search", st, len(cs))
            cands += cs
        sc0, c0 = best_now()
        if (sc0 is None or sc0["title"] < 0.85) and (is_book or not ref.get("container")) and "books" in on:
            st, cs = src.books(ref)
            note("books", "title/isbn search", st, len(cs))
            cands += cs
        sc0, c0 = best_now()
        if (sc0 is None or sc0["title"] < 0.85) and ref.get("title") and "datacite" in on and rtype in ("dataset", "software", "misc", ""):
            st, cs = src.datacite_search(ref["title"])
            note("datacite", "title search", st, len(cs))
            cands += cs

    # 3. Pick the best candidate (exclude the mismatched DOI record from winning).
    scored = []
    for c in cands:
        if doi_mismatch and c.get("doi") == doi and score_candidate(ref, c)["title"] < 0.6:
            continue
        scored.append((score_candidate(ref, c), c))

    def _third_party_copy(c):
        # Crossref holds re-deposits of well-known papers by unrelated publishers as
        # "posted-content". Prefer the original record when scores tie.
        return c.get("source") == "crossref" and c.get("type") == "posted-content" and not (c.get("doi") or "").startswith(("10.1101/", "10.48550/", "10.21203/", "10.20944/", "10.31219/", "10.31234/"))

    scored.sort(key=lambda x: -(x[0]["total"] - (0.04 if _third_party_copy(x[1]) else 0.0)))
    best_sc, best = (scored[0] if scored else (None, None))
    agree = 0
    if best is not None:
        agree = len({c["source"] for s, c in scored if s["title"] >= 0.85 and (not best.get("doi") or not c.get("doi") or c.get("doi") == best.get("doi"))})
    status, conf = classify(ref, best, best_sc, doi_mismatch, agree)

    # Merge information about the winning work from every agreeing source.
    merged = dict(best) if best else None
    if merged:
        for s, c in scored:
            if s["title"] < 0.85:
                continue
            if best.get("doi") and c.get("doi") and c["doi"] != best["doi"]:
                continue
            for k in ("pmid", "pmcid", "arxiv", "openalex_id", "s2_id", "abstract", "oa_url", "landing_url", "is_retracted"):
                if not merged.get(k) and c.get(k):
                    merged[k] = c[k]
            merged.setdefault("pdf_urls", [])
            for u in c.get("pdf_urls") or []:
                if u not in merged["pdf_urls"]:
                    merged["pdf_urls"].append(u)
            if c.get("is_retracted"):
                merged["is_retracted"] = True
                merged.setdefault("retraction_sources", []).append(c["source"])
            for n in c.get("retraction_notices") or []:
                merged.setdefault("retraction_notices", []).append(n)
        merged["sources_agreeing"] = sorted({c["source"] for s, c in scored if s["title"] >= 0.85})
        if not merged.get("doi"):
            merged["doi"] = _choose_doi(ref, merged, scored)
        _enrich(merged, src, note)

    # 4. Retractions, corrections, expressions of concern.
    notices = []
    if merged and merged.get("doi") and "crossref" in on and status != "not_found":
        st, ups = src.crossref_updates(merged["doi"])
        note("crossref", f"updates:{merged['doi']}", st, len(ups))
        notices += ups
    if merged and status != "not_found":
        title_flag = re.match(r"^\s*(retracted|withdrawn)\b\s*[:.\-]", merged.get("title") or "", re.I)
        if title_flag and not any(n["type"] in ("retraction", "withdrawal", "removal") for n in notices):
            notices.append({"type": "retraction", "label": "Title marked RETRACTED/WITHDRAWN", "source": merged["source"]})
        if merged.get("is_retracted") and not any(n["type"] in ("retraction", "withdrawal", "removal") for n in notices):
            notices.append({"type": "retraction", "label": "Flagged as retracted", "source": ",".join(merged.get("retraction_sources") or [merged["source"]])})
        have_retraction = any(n["type"] in ("retraction", "withdrawal", "removal") for n in notices)
        for n in dict.fromkeys(merged.get("retraction_notices") or []):
            if not have_retraction:
                notices.append({"type": "retraction", "label": n, "source": "europepmc"})
                have_retraction = True
        if merged.get("update_to"):  # the matched record is itself a notice
            notices.append({"type": "is_notice", "label": f"The cited DOI is itself a {merged['update_to'][0].get('type')} notice", "source": "crossref"})
    res["notices"] = notices
    res["retracted"] = any(n["type"] in ("retraction", "withdrawal", "removal") for n in notices)
    res["expression_of_concern"] = any("concern" in n["type"] for n in notices)
    res["corrected"] = any(n["type"] in ("correction", "erratum", "corrigendum") for n in notices)

    # 5. Versions: preprint vs published.
    if merged:
        if merged.get("is_preprint_of"):
            res["published_version"] = merged["is_preprint_of"]
        if merged.get("type") in ("posted-content", "preprint") or _is_biorxiv_doi(merged.get("doi")) or merged.get("source") == "arxiv":
            res["is_preprint"] = True
            if merged.get("journal_ref"):
                res["published_version"] = res.get("published_version") or [merged["journal_ref"]]
            if not res.get("published_version") and "crossref" in on:
                pv = _find_published_version(merged, src)
                if pv and clean_doi(pv["doi"]) != clean_doi(merged.get("doi")):
                    res["published_version"] = [pv["doi"]]
                    res["published_version_note"] = (f"Crossref does not link them, but {short_ref(pv)} in {pv.get('container')} "
                                                     f"(doi:{pv['doi']}) has the same first author and a similar title; check it is the same work.")

    res["status"] = status
    res["confidence"] = conf
    res["doi_mismatch"] = doi_mismatch
    if status == "not_found":
        merged = None  # the best candidate is not this work; keep it only in res["candidates"]
    res["matched"] = {k: v for k, v in (merged or {}).items() if k not in ("abstract",)} if merged else None
    res["abstract"] = (merged or {}).get("abstract")
    res["score"] = best_sc
    res["discrepancies"] = discrepancies(ref, merged) if merged and status != "not_found" else []
    if doi and doi_record and not doi_mismatch:
        # The cited DOI resolves to this work, so another DOI in the merged record is an
        # alternative (Zenodo concept vs version DOI, a re-deposit), not an error.
        for d in res["discrepancies"]:
            if d["field"] == "doi" and d["severity"] == "major" and d.get("claimed"):
                d["severity"] = "info"
                d["message"] = (f"The cited DOI resolves to this work. Databases also list {d['found']} "
                                "(for example a Zenodo concept DOI, another version or a second deposit); either is fine.")
    if doi_mismatch:
        right = (merged or {}).get("doi") if status != "not_found" else None
        res["discrepancies"].insert(0, {"field": "doi", "severity": "major", "claimed": doi, "found": right,
                                        "message": f"The DOI {doi} resolves to a different work: {doi_mismatch['resolves_to']}."
                                                   + (f" The cited work's DOI is {right}." if right and right != doi else "")})
        res["discrepancies"] = [d for i, d in enumerate(res["discrepancies"]) if not (i > 0 and d["field"] == "doi" and d["severity"] == "major")]
    if res.get("doi_registered") is False:
        res["discrepancies"].insert(0, {"field": "doi", "severity": "major", "claimed": doi, "found": None,
                                        "message": f"DOI {doi} is not registered (doi.org returns 404)."})
    res["candidates"] = [{"score": s, "source": c["source"], "label": short_ref(c), "doi": c.get("doi")} for s, c in scored[:4]]

    # Non-scholarly references: check the URL if there is one.
    if rtype in NONSCHOLARLY_TYPES or (status == "not_found" and ref.get("url")):
        if ref.get("url") and "url" in on:
            res["url_check"] = src.url_status(ref["url"])
        if status == "not_found" and rtype in NONSCHOLARLY_TYPES:
            res["status"] = "not_checked"
            res["note"] = "Web page, software, legal or similar source: verify with a web fetch/search."
    if res["status"] == "not_found" and "crossref" in on and rtype not in NONSCHOLARLY_TYPES and ref.get("container"):
        try:
            jc = journal_occupancy(ref, src)
        except Exception as exc:  # never let this extra check break the lookup
            jc = {"summary": f"Journal check failed: {exc}"}
        if jc:
            res["journal_check"] = jc
            note("crossref", f"journal:{ref.get('container')} {ref.get('year')}", jc.get("status"), jc.get("n_works_in_year") or 0)
    if all(q["status"] is None for q in res["queries"]) and res["queries"]:
        res["status"] = "lookup_failed"
        res["note"] = "Every source was unreachable; use the fallback tools described in references/lookup_sources.md."
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("workdir")
    ap.add_argument("--only", help="Comma-separated ref_ids to (re)check")
    ap.add_argument("--refresh", action="store_true", help="Ignore the HTTP cache")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--sources", default=",".join(ALL_SOURCES), help=f"Subset of: {','.join(ALL_SOURCES)}")
    ap.add_argument("--mailto", default=os.environ.get("CITECHECK_MAILTO"), help="Contact email for polite API pools (optional)")
    args = ap.parse_args(argv)

    wd = Path(args.workdir)
    ex = load_json(wd / "extraction.json")
    if not ex:
        raise SystemExit(f"{wd}/extraction.json not found; run extract_manuscript.py first.")
    if requests is None:
        raise SystemExit("This script needs the 'requests' package: pip install requests")
    refs = ex["references"]
    only = set(args.only.split(",")) if args.only else None
    todo = [r for r in refs if (not only or r["ref_id"] in only)]
    prior = load_json(wd / "lookup.json", {}) or {}
    results = prior.get("results", {}) if only else {}

    http = Http(wd / "cache" / "http", refresh=args.refresh, mailto=args.mailto)
    src = Sources(http, [s.strip() for s in args.sources.split(",") if s.strip()], args.mailto)
    t0 = time.time()
    done = 0
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futs = {pool.submit(check_reference, r, src): r for r in todo}
        for f in as_completed(futs):
            r = futs[f]
            try:
                res = f.result()
            except Exception as exc:  # keep going; record the failure
                res = {"ref_id": r["ref_id"], "label": short_ref(r), "status": "lookup_failed", "errors": [repr(exc)], "queries": [], "discrepancies": []}
            results[r["ref_id"]] = res
            done += 1
            flag = res["status"] + (" RETRACTED" if res.get("retracted") else "") + (" DOI-MISMATCH" if res.get("doi_mismatch") else "")
            eprint(f"[{done}/{len(todo)}] {r['ref_id']} {flag:<28} {res['label'][:70]}")

    out = {
        "generated_at": _dt.datetime.now().isoformat(timespec="seconds"),
        "sources_unreachable": http.host_down,
        "sources_used": sorted(http.host_ok),
        "results": dict(sorted(results.items())),
    }
    save_json(out, wd / "lookup.json")
    counts = {}
    for r in results.values():
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    print(f"Checked {len(todo)} references in {time.time() - t0:.0f}s: " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    print(f"Retracted: {sum(1 for r in results.values() if r.get('retracted'))} | DOI mismatches: {sum(1 for r in results.values() if r.get('doi_mismatch'))}")
    if http.host_down:
        print("UNREACHABLE SOURCES: " + "; ".join(f"{h} ({m})" for h, m in http.host_down.items()))
        print("For references these sources would have covered, use the fallbacks in references/lookup_sources.md.")
    print(f"Wrote {wd / 'lookup.json'}")


if __name__ == "__main__":
    main()

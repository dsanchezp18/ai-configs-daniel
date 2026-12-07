#!/usr/bin/env python3
"""Merge every check into a single report.

Usage:
    python build_report.py WORKDIR [--out-dir DIR] [--out-name NAME] [--no-html]

Inputs (all in WORKDIR; only extraction.json is required):
    extraction.json, lookup.json, fulltext_index.json,
    manual_lookup.json        existence checks done by hand / with other tools (overrides lookup.json)
    verify/verdicts_*.json    claim-support verdicts (lists of verdict objects)

Outputs, all with the same base name (default <manuscript stem>_citation_check):
    NAME.md     the written report
    NAME.csv    one row per citation-reference pair, plus rows for citations missing from the reference list
    NAME.html   the report as a standalone web page (no pandoc needed)
"""

from __future__ import annotations

import argparse
import csv
import datetime as _dt
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cc_common import load_json, short_ref  # noqa: E402
import md2html  # noqa: E402

SEV_ORDER = {"critical": 0, "major": 1, "minor": 2, "info": 3}
VERDICT_SEV = {"contradicted": "critical", "not_supported": "major", "partially_supported": "minor",
               "supported": None, "unverifiable": "info"}
VERDICT_LABEL = {"supported": "Supported", "partially_supported": "Partly supported", "not_supported": "Not supported",
                 "contradicted": "Contradicted", "unverifiable": "Could not verify"}
STATUS_LABEL = {"verified": "Found", "probable_match": "Probable match", "not_found": "NOT FOUND", "not_checked": "Not checked (web/software)",
                "lookup_failed": "Lookup failed", "unchecked": "Not checked"}
ISSUE_LABEL = {
    "overstatement": "claim is stronger than the source", "scope_mismatch": "source studied a different population, setting or condition",
    "numeric_mismatch": "numbers differ from the source", "misattribution": "finding belongs to a different work",
    "secondary_source": "source only repeats the claim from other work", "outdated": "superseded by later work",
    "retracted_source": "source is retracted", "quote_mismatch": "quotation does not match the source",
    "wrong_locator": "page/section locator is wrong", "reference_not_found": "cited work not found",
    "lookup_failed": "lookup sources unreachable", "causal_language": "causal claim from correlational evidence",
    "cherry_picking": "source's overall conclusion differs", "method_mismatch": "tool/method cited does not match what was used",
    "wrong_paper_same_authors": "likely a different paper by the same authors",
}


def _safe_stem(path: str) -> str:
    stem = Path(path).stem or "manuscript"
    return re.sub(r"[^\w.-]+", "_", stem).strip("_") or "manuscript"


def load_verdicts(wd: Path) -> list[dict]:
    out = []
    for p in sorted((wd / "verify").glob("verdicts_*.json")) if (wd / "verify").exists() else []:
        data = load_json(p, [])
        if isinstance(data, dict):
            data = data.get("verdicts", [])
        for v in data or []:
            v["_file"] = p.name
            out.append(v)
    # Later files (manual) win over auto for the same pair.
    best = {}
    for v in out:
        key = (v.get("cite_id"), v.get("ref_id"))
        if key not in best or best[key].get("_file") == "verdicts_auto.json":
            best[key] = v
    return list(best.values())


def md_escape(s) -> str:
    return str(s or "").replace("|", "\\|").replace("\n", " ")


def where(c: dict) -> str:
    bits = []
    if c.get("section"):
        bits.append(c["section"])
    if c.get("page"):
        bits.append(f"p. {c['page']}")
    if c.get("file") and c.get("line"):
        bits.append(f"{c['file']}:{c['line']}")
    elif c.get("line"):
        bits.append(f"line {c['line']}")
    return ", ".join(bits) or f"paragraph {c.get('paragraph')}"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("workdir")
    ap.add_argument("--out-name", default=None,
                    help="base filename for the three outputs (default: <manuscript stem>_citation_check)")
    ap.add_argument("--out-dir", default=None, help="where to write the outputs (default: WORKDIR)")
    ap.add_argument("--no-html", action="store_true")
    args = ap.parse_args(argv)
    wd = Path(args.workdir)

    ex = load_json(wd / "extraction.json")
    if not ex:
        raise SystemExit("extraction.json not found")
    lk_all = load_json(wd / "lookup.json", {}) or {}
    look = dict(lk_all.get("results", {}))
    manual = load_json(wd / "manual_lookup.json", {}) or {}
    for rid, m in manual.items():
        base = dict(look.get(rid) or {})
        base.update(m)
        base["manual"] = True
        look[rid] = base
    ft = load_json(wd / "fulltext_index.json", {}) or {}
    verdicts = load_verdicts(wd)
    refs = {r["ref_id"]: r for r in ex["references"]}
    cites = {c["cite_id"]: c for c in ex["citations"]}
    vmap = {(v.get("cite_id"), v.get("ref_id")): v for v in verdicts}

    # ------------------------------------------------------------------ findings
    findings = []

    def add(sev, ref_id, title, detail, fix=None, cite_ids=None, evidence=None, kind=None):
        findings.append({"severity": sev, "ref_id": ref_id, "title": title, "detail": detail, "fix": fix,
                         "cite_ids": cite_ids or [], "evidence": evidence, "kind": kind})

    cites_by_ref = defaultdict(list)
    for c in ex["citations"]:
        for rid in c["ref_ids"]:
            cites_by_ref[rid].append(c["cite_id"])

    for rid, r in refs.items():
        lk = look.get(rid)
        lab = short_ref(r)
        if not lk:
            continue
        st = lk.get("status")
        tried = sorted({q["source"] for q in lk.get("queries", []) if q.get("status") is not None})
        if st == "not_found":
            add("critical", rid, f"{lab}: cited work not found",
                "No matching record in " + (", ".join(tried) if tried else "the sources queried") +
                (". " + lk["note"] if lk.get("note") else ". It may be fabricated, or the citation details may be too garbled to match.") +
                ((" Journal check: " + lk["journal_check"]["summary"]) if (lk.get("journal_check") or {}).get("summary") else ""),
                "Confirm the work exists (find the PDF or publisher page) and correct the reference, or remove the citation.",
                cites_by_ref.get(rid), kind="existence")
        elif st == "probable_match":
            m = lk.get("matched") or {}
            add("minor", rid, f"{lab}: only a probable match", f"Closest record: {short_ref(m)}" + (f" (doi:{m['doi']})" if m.get("doi") else ""),
                "Check that this is the intended work and fix the reference details.", cites_by_ref.get(rid), kind="existence")
        elif st == "lookup_failed":
            add("info", rid, f"{lab}: lookup failed", lk.get("note") or "Sources unreachable.", None, cites_by_ref.get(rid), kind="existence")
        elif st == "not_checked":
            uc = lk.get("url_check") or {}
            det = lk.get("note") or "Non-scholarly source."
            if uc:
                det += f" URL status: {uc.get('status')}" + (f"; archived copy: {uc['wayback']}" if uc.get("wayback") else "")
            # A broken link is worth fixing; an unreachable host usually means this session's network blocked it.
            sev = "minor" if uc and (uc.get("status") or 0) >= 400 else "info"
            add(sev, rid, f"{lab}: web/software source", det, None, cites_by_ref.get(rid), kind="existence")
        if lk.get("retracted"):
            n = next((x for x in lk.get("notices", []) if x["type"] in ("retraction", "withdrawal", "removal")), {})
            add("critical", rid, f"{lab}: RETRACTED",
                f"{n.get('label') or 'Retraction'}" + (f", notice doi:{n['notice_doi']}" if n.get("notice_doi") else "") + (f" ({n['date']})" if n.get("date") else "") + ".",
                "Do not cite a retracted paper as evidence. If it is cited to discuss the retraction itself, say so in the text and cite the retraction notice too.",
                cites_by_ref.get(rid), kind="retraction")
        if lk.get("expression_of_concern"):
            add("major", rid, f"{lab}: expression of concern", "The publisher has issued an expression of concern.", "Mention it or cite other evidence.", cites_by_ref.get(rid), kind="retraction")
        if lk.get("corrected"):
            n = next((x for x in lk.get("notices", []) if x["type"] in ("correction", "erratum", "corrigendum")), {})
            add("info", rid, f"{lab}: has a correction", f"{n.get('label') or 'Correction'}" + (f", doi:{n['notice_doi']}" if n.get("notice_doi") else "") + ".",
                "Check that the cited result was not changed by the correction.", cites_by_ref.get(rid), kind="retraction")
        for d in lk.get("discrepancies", []):
            sev = d.get("severity", "minor")
            fix = None
            if sev == "info":
                pass
            elif d["field"] == "doi" and d.get("found"):
                fix = f"Use doi:{d['found']}."
            elif d.get("found") not in (None, "") and d["field"] in ("year", "title", "container", "volume", "issue", "pages"):
                fix = f"Change the {'journal' if d['field'] == 'container' else d['field']} to: {d['found']}."
            add(sev, rid, f"{lab}: {d['field']}", d["message"] + (f" Cited: {d['claimed']}. Record: {d['found']}." if d["field"] in ("year", "volume", "issue", "pages", "container") else ""),
                fix, [], kind="metadata")
        if lk.get("is_preprint") and lk.get("published_version"):
            add("info", rid, f"{lab}: published version exists", f"Cited as a preprint; published version: {', '.join(map(str, lk['published_version']))}." + (f" {lk['published_version_note']}" if lk.get("published_version_note") else ""),
                "Cite the published version unless the preprint is intended.", [], kind="metadata")

    for v in verdicts:
        sev = VERDICT_SEV.get(v.get("verdict"))
        rid, cid = v.get("ref_id"), v.get("cite_id")
        issues = v.get("issue_types") or []
        if sev is None and issues and v.get("verdict") == "supported":
            sev = "info" if issues == ["secondary_source"] else "minor"
        if not sev:
            continue
        if v.get("verdict") == "unverifiable" and ("reference_not_found" in issues or (look.get(rid) or {}).get("status") == "not_checked"):
            continue  # already reported as an existence finding
        r = refs.get(rid, {})
        c = cites.get(cid, {})
        lab = short_ref(r) if r else rid
        title = f"{lab}: {VERDICT_LABEL.get(v.get('verdict'), v.get('verdict'))}"
        if issues:
            title += " (" + "; ".join(ISSUE_LABEL.get(i, i.replace('_', ' ')) for i in issues) + ")"
        det = f"Claim ({where(c)}): \"{c.get('sentence', '')}\"\n\n" + (v.get("explanation") or "")
        add(sev, rid, title, det, v.get("suggested_fix"), [cid],
            evidence={"quote": v.get("evidence_quote"), "location": v.get("evidence_location"), "level": v.get("evidence_level"),
                      "confidence": v.get("confidence")}, kind="claim")

    for p in ex.get("consistency", []):
        sev = p.get("severity", "minor")
        rid = (p.get("ref_ids") or [None])[0]
        add(sev, rid, p["type"].replace("_", " ").capitalize(), p["message"], None, p.get("cite_ids"), kind="consistency")

    findings.sort(key=lambda f: (SEV_ORDER[f["severity"]], f["kind"] != "existence", f["ref_id"] or "zzz"))

    # ------------------------------------------------------------------ summary numbers
    st_counts = Counter((look.get(rid) or {}).get("status", "unchecked") for rid in refs)
    with_err = sum(1 for rid in refs if any(d.get("severity") == "major" for d in (look.get(rid) or {}).get("discrepancies", [])))
    v_counts = Counter(v.get("verdict") for v in verdicts)
    ev_counts = Counter(v.get("evidence_level") for v in verdicts)
    pairs = [(c["cite_id"], rid) for c in ex["citations"] for rid in c["ref_ids"]]
    unchecked_pairs = [p for p in pairs if p not in vmap]
    sev_counts = Counter(f["severity"] for f in findings)

    name = Path(ex["manuscript"]).name
    L = []
    L.append(f"# Citation check: {name}")
    L.append("")
    L.append(f"Checked {_dt.date.today().isoformat()}. {len(refs)} references, {len(ex['citations'])} in-text citations, "
             f"{len(pairs)} citation-reference pairs. Format: {ex['format']}, citation style: {ex['citation_style']}.")
    L.append("")
    L.append(f"**Findings:** {sev_counts.get('critical', 0)} critical, {sev_counts.get('major', 0)} major, {sev_counts.get('minor', 0)} minor, {sev_counts.get('info', 0)} for information.")
    L.append("")
    L.append("| Check | Result |")
    L.append("|---|---|")
    L.append("| References found | " + ", ".join(f"{STATUS_LABEL.get(k, k)}: {v}" for k, v in sorted(st_counts.items())) + " |")
    L.append(f"| References with a major metadata error | {with_err} |")
    L.append(f"| Retracted works cited | {sum(1 for rid in refs if (look.get(rid) or {}).get('retracted'))} |")
    if verdicts:
        L.append("| Claim support | " + ", ".join(f"{VERDICT_LABEL.get(k, k)}: {v}" for k, v in sorted(v_counts.items(), key=lambda x: list(VERDICT_LABEL).index(x[0]) if x[0] in VERDICT_LABEL else 9)) + " |")
        L.append("| Evidence read | " + ", ".join(f"{k.replace('_', ' ')}: {v}" for k, v in sorted(ev_counts.items(), key=lambda x: str(x[0]))) + " |")
    if unchecked_pairs:
        L.append(f"| Citation-reference pairs without a claim verdict | {len(unchecked_pairs)} |")
    L.append("")

    L.append("## Needs attention")
    L.append("")
    shown = [f for f in findings if f["severity"] != "info"]
    if not shown:
        L.append("Nothing above information level.")
    for sev in ("critical", "major", "minor"):
        group = [f for f in shown if f["severity"] == sev]
        if not group:
            continue
        L.append(f"### {sev.capitalize()} ({len(group)})")
        L.append("")
        for f in group:
            L.append(f"**{f['title']}**")
            L.append("")
            L.append(f["detail"])
            ev = f.get("evidence") or {}
            if ev.get("quote"):
                L.append("")
                L.append(f"> {ev['quote']}" + (f" ({ev['location']})" if ev.get("location") else ""))
            meta = []
            if ev.get("level"):
                meta.append(f"evidence: {ev['level'].replace('_', ' ')}")
            if ev.get("confidence"):
                meta.append(f"confidence: {ev['confidence']}")
            if f["cite_ids"]:
                meta.append("citations: " + ", ".join(f["cite_ids"][:8]) + (" ..." if len(f["cite_ids"]) > 8 else ""))
            if meta:
                L.append("")
                L.append("*" + "; ".join(meta) + "*")
            if f.get("fix"):
                L.append("")
                L.append(f"Suggested fix: {f['fix']}")
            L.append("")

    info = [f for f in findings if f["severity"] == "info"]
    if info:
        L.append("### For information")
        L.append("")
        for f in info:
            L.append(f"- {f['title']}: {f['detail']}" + (f" {f['fix']}" if f.get("fix") else ""))
        L.append("")

    L.append("## Reference by reference")
    L.append("")
    for rid, r in refs.items():
        lk = look.get(rid) or {}
        m = lk.get("matched") or {}
        flag = STATUS_LABEL.get(lk.get("status", "unchecked"), lk.get("status"))
        if lk.get("retracted"):
            flag += ", RETRACTED"
        L.append(f"### {rid}. {short_ref(r, 120)}")
        L.append("")
        L.append(f"Status: {flag}" + (f" ({lk.get('confidence')} confidence)" if lk.get("confidence") and lk.get("status") in ("verified", "probable_match") else "")
                 + (f". Matched: {short_ref(m, 140)}" + (f", doi:{m['doi']}" if m.get("doi") else "") if m else "")
                 + (f". Sources agreeing: {', '.join(m.get('sources_agreeing', []))}" if m.get("sources_agreeing") else "") + ".")
        if not m and lk.get("candidates"):
            cand = lk["candidates"][0]
            L.append(f"Closest record found (not a match): {cand['label']}" + (f", doi:{cand['doi']}" if cand.get("doi") else "")
                     + f" (title similarity {cand['score']['title']}).")
        if lk.get("manual"):
            L.append(f"Checked by hand: {lk.get('note', '')}")
        e = ft.get(rid) or {}
        if e:
            L.append(f"Text available: {e.get('level', 'none').replace('_', ' ')}" + (f" (from {e.get('source')})" if e.get("source") else "") + ".")
        discs = lk.get("discrepancies", [])
        if discs:
            L.append("")
            L.append("| Field | Cited | Record | Note |")
            L.append("|---|---|---|---|")
            for d in discs:
                L.append(f"| {d['field']} | {md_escape(d.get('claimed'))} | {md_escape(d.get('found'))} | {md_escape(d['message'])} |")
        rc = [cites[c] for c in cites_by_ref.get(rid, [])]
        if rc:
            L.append("")
            for c in rc:
                v = vmap.get((c["cite_id"], rid))
                vl = VERDICT_LABEL.get(v.get("verdict"), v.get("verdict")) if v else "no verdict"
                L.append(f"- {c['cite_id']} ({where(c)}), {vl}: \"{c.get('sentence', '')}\"")
                if v and v.get("explanation"):
                    L.append(f"  - {v['explanation']}")
                if v and v.get("evidence_quote"):
                    L.append(f"  - Source: \"{v['evidence_quote']}\"" + (f" ({v['evidence_location']})" if v.get("evidence_location") else ""))
        else:
            L.append("")
            L.append("- Not cited in the text.")
        L.append("")

    L.append("## How this check was done")
    L.append("")
    L.append(f"Citations and references were extracted from the {ex['format']} file ({ex['citation_style']} citations). "
             "Each reference was looked up by identifier and by bibliographic search, then compared field by field with the best-matching record. "
             "Claims were checked by reading the cited work's full text where an open-access or local copy was available, otherwise its abstract.")
    if lk_all.get("sources_used"):
        L.append("")
        L.append("Sources that answered: " + ", ".join(lk_all["sources_used"]) + ".")
    if lk_all.get("sources_unreachable"):
        L.append("")
        L.append("Sources that could not be reached: " + ", ".join(lk_all["sources_unreachable"]) + ".")
    if manual:
        L.append("")
        L.append(f"{len(manual)} reference(s) were checked by hand or with other tools (see 'Checked by hand' notes).")
    for w in ex.get("warnings", []):
        L.append("")
        L.append(f"Extraction warning: {w}")
    L.append("")
    L.append("Limitations: a claim marked 'Could not verify' was not checked against the source, usually because only the abstract or no text was available. "
             "'Not found' means none of the databases queried had a matching record, which is strong evidence of a problem for journal articles but weaker for books, reports, theses and gray literature. "
             "Verdicts are judgments made by reading the source; check the quoted passages before changing the manuscript.")
    L.append("")
    md = "\n".join(L)
    out_dir = Path(args.out_dir) if args.out_dir else wd
    out_dir.mkdir(parents=True, exist_ok=True)
    base = args.out_name or f"{_safe_stem(ex['manuscript'])}_citation_check"
    md_path, csv_path = out_dir / f"{base}.md", out_dir / f"{base}.csv"
    md_path.write_text(md, encoding="utf-8")

    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["cite_id", "ref_id", "reference", "location", "claim_sentence", "reference_status", "retracted", "metadata_issues",
                    "verdict", "issue_types", "evidence_level", "confidence", "evidence_quote", "explanation", "suggested_fix"])
        for cid, rid in pairs:
            c, r, lk, v = cites[cid], refs[rid], look.get(rid) or {}, vmap.get((cid, rid)) or {}
            w.writerow([cid, rid, short_ref(r, 200), where(c), c.get("sentence"), lk.get("status"), lk.get("retracted", False),
                        "; ".join(d["message"] for d in lk.get("discrepancies", []) if d.get("severity") in ("major", "minor")),
                        v.get("verdict"), ";".join(v.get("issue_types") or []), v.get("evidence_level"), v.get("confidence"),
                        v.get("evidence_quote"), v.get("explanation"), v.get("suggested_fix")])
        for c in ex["citations"]:
            for u in c.get("unresolved", []):
                w.writerow([c["cite_id"], "", u, where(c), c.get("sentence"), "missing_from_reference_list", "", "", "", "", "", "", "", "", ""])

    outs = [md_path, csv_path]
    if not args.no_html:
        html_path = out_dir / f"{base}.html"
        html_path.write_text(md2html.convert(md, title=f"Citation check: {name}"), encoding="utf-8")
        outs.append(html_path)
    print(f"Findings: {dict(sev_counts)}")
    if unchecked_pairs:
        print(f"Note: {len(unchecked_pairs)} citation-reference pairs have no claim verdict yet.")
    print("Wrote " + ", ".join(str(o) for o in outs))


if __name__ == "__main__":
    main()

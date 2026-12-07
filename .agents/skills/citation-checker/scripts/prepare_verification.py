#!/usr/bin/env python3
"""Group citation instances by reference, attach candidate passages, and split into batches.

Usage:
    python prepare_verification.py WORKDIR [--batch-size 8] [--top 4]

Reads extraction.json, lookup.json and fulltext_index.json. Writes:
    WORKDIR/verify/batch_NN.json      one file per batch of references to check
    WORKDIR/verify/batches.json       index of batches (what to hand to each subagent)
    WORKDIR/verify/verdicts_auto.json verdicts that need no reading (reference not found,
                                      no text available at all), so nobody wastes time on them

Each batch is self-contained: the claim text and context for every citation of each
reference, the reference's verified metadata, where its text is, and the top-ranked
passages for each claim. Verdicts for batch NN go in WORKDIR/verify/verdicts_NN.json.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cc_common import load_json, save_json, short_ref  # noqa: E402
from find_passages import rank  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("workdir")
    ap.add_argument("--batch-size", type=int, default=8, help="References per batch")
    ap.add_argument("--max-instances", type=int, default=30, help="Citation instances per batch (soft cap)")
    ap.add_argument("--top", type=int, default=4, help="Candidate passages per claim")
    args = ap.parse_args(argv)

    wd = Path(args.workdir)
    ex = load_json(wd / "extraction.json")
    look = (load_json(wd / "lookup.json", {}) or {}).get("results", {})
    ft = load_json(wd / "fulltext_index.json", {}) or {}
    refs = {r["ref_id"]: r for r in ex["references"]}
    labels = {rid: short_ref(r, 70) for rid, r in refs.items()}

    by_ref: dict[str, list] = {}
    for c in ex["citations"]:
        for rid in c["ref_ids"]:
            by_ref.setdefault(rid, []).append(c)

    tasks, auto = [], []
    for rid, insts in by_ref.items():
        r = refs[rid]
        lk = look.get(rid) or {}
        ev = ft.get(rid) or {}
        status = lk.get("status", "unchecked")
        m = lk.get("matched") or {}
        inst_out = []
        for c in insts:
            inst_out.append({
                "cite_id": c["cite_id"],
                "claim_clause": c.get("clause"),
                "sentence": c.get("sentence"),
                "context": c.get("context"),
                "section": c.get("section"),
                "location": {k: c[k] for k in ("page", "line", "file", "paragraph") if c.get(k) is not None},
                "marker": c.get("marker"),
                "prenote": c.get("prenote"),
                "locator": c.get("locator"),
                "co_cited": [labels[o] for o in c["ref_ids"] if o != rid],
                "n_cites_in_sentence": c.get("n_cites_in_sentence"),
                "note_text": c.get("note_text"),
            })
        level = ev.get("level", "none")
        if status in ("not_found", "lookup_failed") and level == "none":
            for c in insts:
                auto.append({"cite_id": c["cite_id"], "ref_id": rid, "verdict": "unverifiable", "evidence_level": "none",
                             "confidence": "high", "issue_types": ["reference_not_found"] if status == "not_found" else ["lookup_failed"],
                             "explanation": "The cited work could not be found, so the claim cannot be checked against it."
                             if status == "not_found" else "Every lookup source was unreachable; nothing to check against.",
                             "evidence_quote": None, "suggested_fix": None})
            continue
        text_path = ev.get("path") if level == "full_text" else ev.get("abstract_path")
        passages = {}
        if text_path and Path(text_path).exists():
            text = Path(text_path).read_text(encoding="utf-8", errors="replace")
            for c in inst_out:
                q = " ".join(x for x in [c["claim_clause"] or "", c["sentence"] or ""] if x)
                passages[c["cite_id"]] = rank(text, q, args.top)
        tasks.append({
            "ref_id": rid,
            "label": labels[rid],
            "reference_as_cited": {k: r.get(k) for k in ("title", "year", "container", "doi", "raw") if r.get(k)},
            "lookup_status": status,
            "matched_record": {k: m.get(k) for k in ("title", "year", "container", "doi", "type", "source") if m.get(k)},
            "retracted": lk.get("retracted", False),
            "notices": lk.get("notices", []),
            "is_preprint": lk.get("is_preprint", False),
            "evidence_level": level,
            "text_path": text_path,
            "abstract_path": ev.get("abstract_path"),
            "fulltext_source": ev.get("source") or ev.get("url"),
            "instances": inst_out,
            "candidate_passages": passages,
        })

    # Batches: keep each reference's instances together.
    tasks.sort(key=lambda t: t["ref_id"])
    # Spread references evenly: with 10 refs and batch size 8, make two batches of 5.
    n_batches = max(1, -(-len(tasks) // max(1, args.batch_size)))
    per = -(-len(tasks) // n_batches) if tasks else 1
    batches, cur, n_inst = [], [], 0
    for t in tasks:
        if cur and (len(cur) >= per or n_inst + len(t["instances"]) > args.max_instances):
            batches.append(cur)
            cur, n_inst = [], 0
        cur.append(t)
        n_inst += len(t["instances"])
    if cur:
        batches.append(cur)
    vdir = wd / "verify"
    vdir.mkdir(parents=True, exist_ok=True)
    for old in vdir.glob("batch_*.json"):
        old.unlink()
    index = []
    for i, b in enumerate(batches, 1):
        p = vdir / f"batch_{i:02d}.json"
        save_json({"batch": i, "verdicts_file": str(vdir / f"verdicts_{i:02d}.json"), "references": b}, p)
        index.append({"batch": i, "file": str(p), "verdicts_file": str(vdir / f"verdicts_{i:02d}.json"),
                      "refs": [t["ref_id"] for t in b], "instances": sum(len(t["instances"]) for t in b),
                      "evidence": sorted({t["evidence_level"] for t in b})})
    save_json(index, vdir / "batches.json")
    save_json(auto, vdir / "verdicts_auto.json")
    tot = sum(x["instances"] for x in index)
    print(f"{len(tasks)} references with {tot} citation instances to verify, in {len(batches)} batches; "
          f"{len(auto)} instances auto-marked unverifiable.")
    for x in index:
        print(f"  batch {x['batch']:02d}: {len(x['refs'])} refs, {x['instances']} instances, evidence {x['evidence']} -> {x['file']}")


if __name__ == "__main__":
    main()

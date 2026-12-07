#!/usr/bin/env python3
"""Rank the passages of a source text that best match a claim, or verify a quotation.

Usage:
    python find_passages.py --text WORKDIR/fulltext/r007.txt --claim "only 23% of replications..." [--top 5]
    python find_passages.py --text WORKDIR/fulltext/r007.txt --quote "exact words you plan to quote"

The ranking is lexical (BM25 with light stemming, plus a bonus for shared numbers), so it
finds candidates quickly. It does not judge support: read the passages, and widen the
window around a hit when the context matters.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cc_common import STOPWORDS, norm_text, split_sentences  # noqa: E402


def stem(w: str) -> str:
    for suf in ("ational", "ization", "ations", "ation", "ments", "ment", "ities", "ity", "ness", "ings", "ing", "ies", "ied",
                "edly", "ed", "ers", "er", "ly", "es", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def toks(s: str) -> list[str]:
    return [stem(t) for t in norm_text(s).split() if t not in STOPWORDS and len(t) > 1]


NUM_RE = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)\s*(%|percent|fold|x)?")


def numbers(s: str) -> set[str]:
    return {m.group(1) for m in NUM_RE.finditer(s) if not re.fullmatch(r"(19|20)\d\d", m.group(1))}


def make_passages(text: str, sents_per: int = 3, stride: int = 2) -> list[dict]:
    """Overlapping windows of sentences, tagged with the nearest preceding heading."""
    passages = []
    heading = None
    for block in re.split(r"\n\s*\n", text):
        b = block.strip()
        if not b:
            continue
        lines_b = b.split("\n")
        first = lines_b[0].strip()
        headerish = (first.startswith("#") or (len(first) < 80 and not re.search(r"[.,;:]$", first) and len(first.split()) <= 8
                                                and (first[:1].isupper() or first[:1].isdigit())))
        if headerish and (len(lines_b) == 1 or first.startswith("#") or len(lines_b[1]) > 2 * len(first)):
            heading = first.lstrip("# ").strip()
            if len(lines_b) == 1:
                continue
            b = "\n".join(lines_b[1:]).strip()
        flat = re.sub(r"\s+", " ", b)
        spans = split_sentences(flat)
        if not spans:
            continue
        base = text.find(b[:40]) if len(b) >= 40 else -1
        for i in range(0, max(1, len(spans) - sents_per + 1), stride):
            a, e = spans[i][0], spans[min(i + sents_per, len(spans)) - 1][1]
            passages.append({"text": flat[a:e].strip(), "section": heading, "offset": base})
    return passages


class BM25:
    def __init__(self, docs: list[list[str]], k1: float = 1.4, b: float = 0.75):
        self.docs = docs
        self.k1, self.b = k1, b
        self.avg = sum(len(d) for d in docs) / max(1, len(docs))
        df = Counter()
        for d in docs:
            df.update(set(d))
        n = len(docs)
        self.idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}
        self.tf = [Counter(d) for d in docs]

    def score(self, q: list[str], i: int) -> float:
        tf, dl = self.tf[i], len(self.docs[i])
        s = 0.0
        for t in set(q):
            if t in tf:
                f = tf[t]
                s += self.idf.get(t, 0) * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avg))
        return s


def rank(text: str, claim: str, top: int = 5) -> list[dict]:
    passages = make_passages(text)
    if not passages:
        return []
    docs = [toks(p["text"]) for p in passages]
    bm = BM25(docs)
    q = toks(claim)
    qn = numbers(claim)
    out = []
    for i, p in enumerate(passages):
        s = bm.score(q, i)
        shared = qn & numbers(p["text"])
        s += 1.5 * len(shared)
        out.append((s, i, shared))
    out.sort(key=lambda x: -x[0])
    res, seen, seen_text = [], set(), set()
    for s, i, shared in out:
        if s <= 0 or any(abs(i - j) <= 1 for j in seen) or passages[i]["text"] in seen_text:
            continue
        seen.add(i)
        seen_text.add(passages[i]["text"])
        p = passages[i]
        res.append({"score": round(s, 2), "section": p["section"], "text": p["text"][:1200], "shared_numbers": sorted(shared)})
        if len(res) >= top:
            break
    return res


def verify_quote(text: str, quote: str) -> dict:
    """Find the closest match to a quotation in the text (whitespace and case tolerant)."""
    flat = re.sub(r"\s+", " ", text)
    nq = re.sub(r"\s+", " ", quote).strip()
    i = flat.lower().find(nq.lower())
    if i >= 0:
        return {"found": True, "similarity": 1.0, "match": flat[i:i + len(nq)], "offset": i}
    # Fuzzy: slide a window anchored on rare words of the quote.
    words = [w for w in re.findall(r"\w+", nq.lower()) if len(w) > 5]
    best = (0.0, None, -1)
    low = flat.lower()
    for w in sorted(set(words), key=len, reverse=True)[:6]:
        for m in re.finditer(re.escape(w), low):
            a = max(0, m.start() - len(nq))
            window = flat[a:m.end() + len(nq)]
            sm = SequenceMatcher(None, nq.lower(), window.lower())
            blk = sm.find_longest_match(0, len(nq), 0, len(window))
            start = max(0, blk.b - blk.a)
            cand = window[start:start + len(nq)]
            r = SequenceMatcher(None, nq.lower(), cand.lower()).ratio()
            if r > best[0]:
                best = (r, cand, a + start)
    return {"found": best[0] >= 0.97, "similarity": round(best[0], 3), "match": best[1], "offset": best[2]}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--text", required=True)
    ap.add_argument("--claim")
    ap.add_argument("--quote")
    ap.add_argument("--top", type=int, default=5)
    args = ap.parse_args(argv)
    text = Path(args.text).read_text(encoding="utf-8", errors="replace")
    if args.quote:
        print(json.dumps(verify_quote(text, args.quote), indent=2, ensure_ascii=False))
    if args.claim:
        for r in rank(text, args.claim, args.top):
            print(f"--- score {r['score']} | section: {r['section']} | shared numbers: {r['shared_numbers']}")
            print(r["text"])
            print()


if __name__ == "__main__":
    main()

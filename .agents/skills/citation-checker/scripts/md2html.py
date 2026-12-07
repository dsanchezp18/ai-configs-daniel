#!/usr/bin/env python3
"""Minimal Markdown to HTML converter for the citation report.

Handles only what build_report.py writes: ATX headings, paragraphs, pipe tables,
block quotes, nested "-" lists, **bold**, *italic*, `code` and [links](url).
Used when pandoc is not installed so the HTML report always exists.

Usage:
    python md2html.py report.md report.html [--title "Citation check"]
"""

from __future__ import annotations

import argparse
import html
import re
from pathlib import Path

CSS = ("body{font-family:system-ui,-apple-system,Segoe UI,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem;line-height:1.5;color:#1f2328}"
       "table{border-collapse:collapse;margin:.5rem 0}td,th{border:1px solid #d0d7de;padding:.3rem .6rem;vertical-align:top}"
       "th{background:#f6f8fa}blockquote{border-left:4px solid #d0d7de;margin:.5rem 0;padding:.1rem 1rem;color:#57606a}"
       "h3{margin-top:1.6rem}code{background:#f6f8fa;padding:.1rem .3rem;border-radius:3px}")

_CODE = re.compile(r"`([^`]+)`")
_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")
_BOLD = re.compile(r"\*\*(.+?)\*\*")
_ITAL = re.compile(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])")


def inline(text: str) -> str:
    codes: list[str] = []

    def keep(m):
        codes.append(f"<code>{html.escape(m.group(1))}</code>")
        return f"\x00{len(codes) - 1}\x00"

    s = _CODE.sub(keep, text)
    s = s.replace("\\|", "|")
    s = html.escape(s, quote=False)
    s = _LINK.sub(lambda m: f'<a href="{html.escape(m.group(2))}">{m.group(1)}</a>', s)
    s = _BOLD.sub(r"<strong>\1</strong>", s)
    s = _ITAL.sub(r"<em>\1</em>", s)
    return re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], s)


def _cells(row: str) -> list[str]:
    row = row.strip()
    if row.startswith("|"):
        row = row[1:]
    if row.endswith("|") and not row.endswith("\\|"):
        row = row[:-1]
    return [c.strip() for c in re.split(r"(?<!\\)\|", row)]


def convert(md: str, title: str = "Citation check") -> str:
    lines = md.splitlines()
    out: list[str] = []
    para: list[str] = []
    i = 0

    def flush():
        if para:
            out.append(f"<p>{inline(' '.join(para))}</p>")
            para.clear()

    while i < len(lines):
        line = lines[i]
        if not line.strip():
            flush()
            i += 1
            continue
        m = re.match(r"(#{1,6})\s+(.*)", line)
        if m:
            flush()
            n = len(m.group(1))
            out.append(f"<h{n}>{inline(m.group(2).strip())}</h{n}>")
            i += 1
            continue
        if line.lstrip().startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|?\s*:?-{3,}", lines[i + 1]):
            flush()
            head = _cells(line)
            i += 2
            out.append("<table><thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr></thead><tbody>")
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                out.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in _cells(lines[i])) + "</tr>")
                i += 1
            out.append("</tbody></table>")
            continue
        if line.startswith(">"):
            flush()
            quote = []
            while i < len(lines) and lines[i].startswith(">"):
                quote.append(lines[i][1:].strip())
                i += 1
            out.append(f"<blockquote><p>{inline(' '.join(quote))}</p></blockquote>")
            continue
        if re.match(r"^\s*[-*]\s+", line):
            flush()
            depth = -1
            while i < len(lines) and (re.match(r"^\s*[-*]\s+", lines[i]) or (lines[i].startswith("    ") and lines[i].strip())):
                lm = re.match(r"^(\s*)[-*]\s+(.*)", lines[i])
                if not lm:  # continuation line of the previous item
                    out[-1] = out[-1][:-5] + " " + inline(lines[i].strip()) + "</li>"
                    i += 1
                    continue
                level = len(lm.group(1).replace("\t", "  ")) // 2
                while depth < level:
                    if depth >= 0 and out[-1].endswith("</li>"):
                        out[-1] = out[-1][:-5]  # nest inside the open item
                    out.append("<ul>")
                    depth += 1
                while depth > level:
                    out.append("</ul></li>")
                    depth -= 1
                out.append(f"<li>{inline(lm.group(2))}</li>")
                i += 1
            while depth > 0:
                out.append("</ul></li>")
                depth -= 1
            out.append("</ul>")
            continue
        para.append(line.strip())
        i += 1
    flush()
    body = "\n".join(out)
    return (f'<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f"<title>{html.escape(title)}</title>\n<style>{CSS}</style>\n</head>\n<body>\n{body}\n</body>\n</html>\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("dest")
    ap.add_argument("--title", default="Citation check")
    a = ap.parse_args(argv)
    Path(a.dest).write_text(convert(Path(a.src).read_text(encoding="utf-8"), a.title), encoding="utf-8")


if __name__ == "__main__":
    main()

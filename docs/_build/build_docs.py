"""Build the formal documents: Markdown -> HTML (pandoc) -> PDF (Chromium via Playwright) and DOCX (pandoc).
Output file names follow the course rule: "The Pharaohs_StatueTwin.pdf" in each milestone folder."""
from __future__ import annotations

import html
import re
import subprocess
import sys
from pathlib import Path

B = Path(__file__).resolve().parent
DOCS = B.parent
TEAM = [("Youssef Mohamed Abdelhamid Mohamed", "231006856"), ("Fatma Khalil Mohamed Khalil", "231014342"),
        ("Baraa Ayman Abdelshakour", "231014972"), ("Moustafa Waleed Mohamed Ezzat", "231014241"),
        ("Amal Youssef Salah", "231005601")]
DOCS_TO_BUILD = [("Milestone3/Milestone3.md", "Milestone 3"), ("Milestone4/Milestone4.md", "Milestone 4"),
                 ("SAD/SAD.md", "SAD v3.0"), ("Milestone1_updated/Milestone1_updated.md", "Milestone 1 (updated)"),
                 ("Milestone2_updated/Milestone2_updated.md", "Milestone 2 (updated)")]
# Run on Linux, or on any OS through the tool image (pandoc + Chromium):
#   docker run --rm -v "<repo>:/repo" -w /repo statuetwin/tools python docs/_build/build_docs.py [Milestone1 ...]


def front(md: str) -> tuple[dict, str]:
    m = re.match(r"---\n(.*?)\n---\n", md, re.S)
    meta = {k.strip(): v.strip().strip('"') for k, v in (l.split(":", 1) for l in m.group(1).splitlines())}
    return meta, md[m.end():]


def includes(md: str, base: Path) -> str:
    def rep(m):
        txt = (base / m.group(1)).read_text(encoding="utf-8")
        if "ADR-010-to-019" in m.group(1):          # demote headings inside the appendix
            txt = re.sub(r"^(#+) ", lambda h: "#" + h.group(1) + " ", txt, flags=re.M)
            txt = re.sub(r"^## Architecture decision records added in Milestone 3\n", "", txt, flags=re.M)
            # relative links inside the ADR file are not used
        return txt
    return re.sub(r"^!include (\S+)$", rep, md, flags=re.M)


def table_widths(md: str) -> str:
    """Give pipe-table columns widths in proportion to their text (pandoc reads widths from the dashes)."""
    lines = md.split("\n")
    out, i = [], 0
    sep = re.compile(r"^\|(\s*:?-{3,}:?\s*\|)+\s*$")
    while i < len(lines):
        if i + 1 < len(lines) and lines[i].startswith("|") and sep.match(lines[i + 1]):
            j = i + 2
            while j < len(lines) and lines[j].startswith("|"):
                j += 1
            rows = [[c.strip() for c in re.split(r"(?<!\\)\|", r.strip())[1:-1]] for r in [lines[i]] + lines[i + 2:j]]
            n = len(rows[0])
            lens = [max(8, min(60, max((len(r[k]) if k < len(r) else 0) for r in rows))) for k in range(n)]
            total = sum(lens)
            dashes = [max(3, round(60 * l / total)) for l in lens]
            out += [lines[i], "|" + "|".join("-" * d for d in dashes) + "|"] + lines[i + 2:j]
            i = j
        else:
            out.append(lines[i])
            i += 1
    return "\n".join(out)


def cover(meta: dict) -> str:
    rows = "".join(f"<tr><td>{html.escape(n)}</td><td>{i}</td></tr>" for n, i in TEAM)
    return f"""<div class="cover">
<div class="band"><div class="course">CSE4203 Software Architecture · Team The Pharaohs</div>
<div class="title">StatueTwin</div><div class="sub">{html.escape(meta['milestone'])}</div></div>
<div class="meta"><table>
<tr><td><b>Document</b></td><td>{html.escape(meta['title'])}</td></tr>
<tr><td><b>Date</b></td><td>{html.escape(meta['date'])}</td></tr>
<tr><td><b>Course instructor</b></td><td>Dr. Nada Mahmoud Hassan</td></tr>
<tr><td><b>Teaching assistant</b></td><td>Eng. Mohamed Fareh</td></tr>
</table>
<h3>Team members</h3><table class="members"><thead><tr><th>Name</th><th>Student ID</th></tr></thead><tbody>{rows}</tbody></table>
<p class="note">Member responsibilities are listed in the contribution table at the end of this document.
All AI stage outputs shown are prototype fixtures; no trained model was run.</p></div>
<div class="note">The Pharaohs · StatueTwin · {html.escape(meta['date'])}</div></div>"""


def build(rel: str, label: str):
    src = DOCS / rel
    meta, body = front(src.read_text(encoding="utf-8"))
    body = table_widths(includes(body, src.parent))
    tmp_md = src.parent / f".{src.stem}.build.md"
    tmp_md.write_text(f"---\npagetitle: \"{meta['title']}\"\n---\n" + body, encoding="utf-8")
    (B / "cover.html").write_text(cover(meta), encoding="utf-8")
    out_html = src.parent / f"{src.stem}.html"
    subprocess.run(["pandoc", str(tmp_md), "-f", "markdown+pipe_tables+implicit_figures", "-t", "html5", "--standalone",
                    "--template", str(B / "template.html"), "--toc", "--toc-depth=2", "--embed-resources",
                    "--resource-path", str(src.parent), "-H", str(B / "style.inline.html"),
                    "-V", f"cover={cover(meta)}", "-o", str(out_html)], check=True)
    pdf = src.parent / "The Pharaohs_StatueTwin.pdf"
    subprocess.run(["node", str(B / "pdf.mjs"), str(out_html), str(pdf), f"The Pharaohs · StatueTwin · {label}"],
                   check=True)
    # DOCX: same content; title block instead of the HTML cover
    team = "\n".join(f"| {n} | {i} |" for n, i in TEAM)
    docx_md = src.parent / f".{src.stem}.docx.md"
    docx_md.write_text(f"""---
title: "{meta['title']}"
subtitle: "{meta['milestone']} · CSE4203 Software Architecture · Team The Pharaohs"
date: "{meta['date']}"
---

**Course instructor:** Dr. Nada Mahmoud Hassan · **Teaching assistant:** Eng. Mohamed Fareh

| Team member | Student ID |
|---|---|
{team}

""" + body, encoding="utf-8")
    subprocess.run(["pandoc", str(docx_md), "-f", "markdown+pipe_tables+implicit_figures", "-t", "docx", "--toc",
                    "--resource-path", str(src.parent), "-o", str(src.parent / "The Pharaohs_StatueTwin.docx")],
                   check=True)
    tmp_md.unlink()
    docx_md.unlink()
    print("built", pdf)


if __name__ == "__main__":
    import team_tables
    team_tables.main()
    (B / "style.inline.html").write_text("<style>\n" + (B / "style.css").read_text(encoding="utf-8") + "\n</style>\n", encoding="utf-8")
    for rel, label in DOCS_TO_BUILD:
        if len(sys.argv) == 1 or any(a in rel for a in sys.argv[1:]):
            build(rel, label)

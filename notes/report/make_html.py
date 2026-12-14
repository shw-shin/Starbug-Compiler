#!/usr/bin/env python3
"""make_html.py: build notes/report/report.html, a single shareable page holding both
report.md (English) and report.ko.md (Korean) with a language switch.
- Markdown -> HTML with python-markdown (tables, fenced code, heading ids).
- ```mermaid blocks become <pre class="mermaid"> (rendered by mermaid in the page).
- Links to other repository files become plain path text (the page stands alone);
  in-page anchors are kept. Figures stay relative (figures/*.png), so the page works
  from notes/report/ and when published with the figures beside it.
Usage: source scripts/env.sh; python3 notes/report/make_html.py
"""
import html, os, re
import markdown
from markdown.extensions.toc import TocExtension, slugify_unicode

HERE = os.path.dirname(os.path.abspath(__file__))

def convert(path, lang):
    src = open(path, encoding="utf-8").read()
    src = src.split("\n", 3)[3] if src.startswith("# ") else src      # drop title + language line
    blocks = []
    def keep(m):
        blocks.append(m.group(1))
        return f"\n\nMERMAIDBLOCK{len(blocks) - 1}\n\n"
    src = re.sub(r"```mermaid\n(.*?)```", keep, src, flags=re.S)
    out = markdown.markdown(src, extensions=["tables", "fenced_code", "sane_lists",
                                             TocExtension(slugify=slugify_unicode, toc_depth="2-3")])
    for i, b in enumerate(blocks):
        out = out.replace(f"<p>MERMAIDBLOCK{i}</p>", f'<div class="scroll"><pre class="mermaid">{html.escape(b)}</pre></div>')
    # repository links -> plain text; keep #anchors and http(s)
    out = re.sub(r'<a href="(?!#|https?:)([^"]*)">(.*?)</a>', r'<span class="path">\2</span>', out)
    out = re.sub(r"(<table>.*?</table>)", r'<div class="scroll">\1</div>', out, flags=re.S)
    out = re.sub(r'<p><img alt="([^"]*)" src="([^"]*)" /></p>', r'<figure><img alt="\1" src="\2" loading="lazy"></figure>', out)
    return f'<article class="doc" lang="{lang}" data-lang="{lang}">{out}</article>'

en = convert(os.path.join(HERE, "report.md"), "en")
ko = convert(os.path.join(HERE, "report.ko.md"), "ko")

page = open(os.path.join(HERE, "report_template.html"), encoding="utf-8").read()
page = page.replace("<!--DOC_EN-->", en).replace("<!--DOC_KO-->", ko)
open(os.path.join(HERE, "report.html"), "w", encoding="utf-8").write(page)
print("wrote report.html", len(page), "bytes")

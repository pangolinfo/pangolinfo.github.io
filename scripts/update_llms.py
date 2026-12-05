#!/usr/bin/env python3
"""Generate the blog llms.txt from canonical article pages.

Format follows llmstxt.org: `# Title`, a `> ` summary blockquote, `## ` sections
with `- [title](absolute-url): one-line description` bullets, and `## Optional`
for secondary links. Newest articles come first (freshness signal for AI
crawlers); each description is taken verbatim from the article page's own meta
description. Run directly or via scripts/update_seo.py, which regenerates
sitemap.xml, indexnow.json and this file on every publish.
"""
from __future__ import annotations
import html
import re
import subprocess
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOST = "blog.pangolinfo.com"
BASE = f"https://{HOST}"

HEADER = """# Pangolinfo Blog

> Buyer-focused bilingual (English / 中文) guides on Amazon data APIs, MCP servers and AI search data, published daily by Pangolinfo. Each article answers a real purchase decision and links to the matching official product page and documentation in the same language.

Pangolinfo (PANGOLIN INFO TECH PTE. LTD., Singapore) provides real-time Amazon data APIs, MCP servers for AI agents and AI search data. Main website: https://www.pangolinfo.com/. Console and API keys: https://tool.pangolinfo.com/. Documentation: https://docs.pangolinfo.com/ with a machine-readable index at https://docs.pangolinfo.com/llms.txt. This list is regenerated on every publish; newest entries first.

## Products

- [Amazon Scraper API](https://www.pangolinfo.com/amazon-scraper-api/): Real-time Amazon product, keyword search, category, seller, Best Sellers and New Releases data as structured JSON.
- [Amazon Data MCP](https://www.pangolinfo.com/amazon-data-mcp/): Hosted MCP server giving AI agents live Amazon data tools over a single endpoint.
- [VOC Insight MCP](https://www.pangolinfo.com/voc-insight-mcp/): Voice-of-customer MCP for AI agents: sentiment trends and competitor voice share.
- [AI Overview SERP API](https://www.pangolinfo.com/ai-overview-serp-api/): Google search results with AI Overview summaries and citation links as structured JSON.
- [Amazon Alexa API](https://www.pangolinfo.com/amazon-alexa-api/): Amazon Alexa for Shopping recommendations and follow-up questions as structured JSON.

## Documentation

- [Pangolinfo documentation](https://docs.pangolinfo.com/): Full API references, MCP setup, AI Skills and billing rules.
- [Documentation llms.txt](https://docs.pangolinfo.com/llms.txt): Machine-readable index of the full documentation.

## Blog guides (English)

"""

ZH_HEADER = """
## 博客指南（中文）

"""

OPTIONAL = """
## Optional

- [Blog home](https://blog.pangolinfo.com/)
- [Blog index (English)](https://blog.pangolinfo.com/blog.html)
- [博客索引（中文）](https://blog.pangolinfo.com/zh/blog.html)
- [RSS feed](https://blog.pangolinfo.com/feed.xml)
- [Pangolinfo website](https://www.pangolinfo.com/)
- [Pangolinfo llms.txt](https://www.pangolinfo.com/llms.txt)
- [Pangolinfo on GitHub](https://github.com/pangolinfo)
"""


class MetaParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.canonical = None
        self.title = None
        self.title_text = ""
        self._in_title = False
        self.desc = None
        self.noindex = False

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        t = tag.lower()
        if t == "link" and "canonical" in a.get("rel", "").lower().split():
            self.canonical = a.get("href")
        elif t == "meta":
            key = (a.get("property") or a.get("name") or "").lower()
            if key in ("og:title", "twitter:title"):
                self.title = a.get("content")
            elif key in ("description", "og:description"):
                self.desc = a.get("content")
            elif key in ("robots", "googlebot", "bingbot"):
                if re.search(r"\bnoindex\b", a.get("content", ""), re.I):
                    self.noindex = True
        elif t == "title":
            self._in_title = True

    def handle_data(self, data):
        if self._in_title:
            self.title_text += data

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False


def clean(text: str | None) -> str:
    if not text:
        return ""
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > 280:
        cut = text.rfind(" ", 0, 280)
        text = (text[:cut] if cut > 100 else text[:280]).rstrip() + "…"
    return text


def collect(subdir: Path) -> list[dict]:
    items = []
    if not subdir.exists():
        return items
    for p in sorted(subdir.rglob("*.html")):
        parser = MetaParser()
        parser.feed(p.read_text(encoding="utf-8", errors="replace"))
        if parser.noindex:
            continue
        rel = p.relative_to(ROOT).as_posix()
        if parser.canonical:
            url = parser.canonical.rstrip("#")
        else:
            url = BASE + "/" + rel
        title = clean(parser.title or parser.title_text) or p.stem
        desc = clean(parser.desc)
        lastmod = subprocess.run(
            ["git", "log", "-1", "--format=%cs", "--", rel],
            cwd=ROOT, text=True, capture_output=True,
        ).stdout.strip()
        items.append({"url": url, "title": title, "desc": desc, "lastmod": lastmod})
    items.sort(key=lambda d: (d["lastmod"], d["title"]), reverse=True)
    return items


def render(items: list[dict]) -> str:
    lines = []
    for it in items:
        line = f"- [{it['title']}]({it['url']})"
        if it["desc"]:
            line += f": {it['desc']}"
        lines.append(line)
    return "\n".join(lines) + "\n"


def generate(root: Path = ROOT) -> dict:
    global ROOT
    ROOT = root
    en = collect(root / "articles")
    zh = collect(root / "zh" / "articles")
    text = HEADER + render(en) + ZH_HEADER + render(zh) + OPTIONAL
    (root / "llms.txt").write_text(text, encoding="utf-8")
    return {"en_count": len(en), "zh_count": len(zh)}


def main():
    import json
    print(json.dumps(generate(), ensure_ascii=False))


if __name__ == "__main__":
    main()

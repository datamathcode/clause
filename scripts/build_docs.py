#!/usr/bin/env python3
"""Build the /docs/ subpath of the clause website from Markdown.

Reads ``site/docs/docs.json`` and the Markdown pages it names, and writes the
static HTML pages, the client-side search index and ``llms.txt`` next to them
under ``site/docs/``. Standard library only.

    python3 scripts/build_docs.py            # write the pages
    python3 scripts/build_docs.py --check    # exit 1 if the committed output is stale

The diagnostics and builtin tables are generated from ``clause reference`` /
``clause errors`` (the compiler's own tables), so the docs cannot disagree with
the checker: ``{{errors_table}}`` and ``{{builtins_table}}`` are replaced before
the Markdown is converted.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "site" / "docs"
SITE = "https://clause.datamathcode.dev"
GH = "https://github.com/datamathcode/clause/blob/main"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from highlight import highlight  # noqa: E402


# -- directive tables (from the compiler) ------------------------------------


def _reference():
    sys.path.insert(0, str(ROOT / "src"))
    from clause import reference  # noqa: PLC0415

    return reference


def builtins_table() -> str:
    rows = ["| builtin | signature |", "|---|---|"]
    for b in _reference().reference()["builtins"]:
        sig = b["signature"].replace("|", "\\|")
        rows.append(f"| `{b['name']}` | `{sig}` |")
    return "\n".join(rows)


def errors_table() -> str:
    rows = ["| code | kind | meaning | fix |", "|---|---|---|---|"]
    for e in _reference().errors()["errors"]:
        meaning = e.get("text", "").replace("|", "\\|")
        fix = "yes" if e.get("fix") else "no"
        rows.append(f"| `{e['id']}` | {e.get('kind', '')} | {meaning} | {fix} |")
    return "\n".join(rows)


DIRECTIVES = {"{{builtins_table}}": builtins_table, "{{errors_table}}": errors_table}


# -- Markdown subset ---------------------------------------------------------


def escape(text: str) -> str:
    return html.escape(text, quote=False)


def slugify(text: str) -> str:
    s = re.sub(r"`([^`]*)`", r"\1", text).lower()
    s = re.sub(r"[^a-z0-9\s-]", "", s)
    s = re.sub(r"\s+", "-", s.strip())
    return s or "section"


def unique_slug(text: str, used: set[str]) -> str:
    base = slugify(text)
    slug, n = base, 2
    while slug in used:
        slug = f"{base}-{n}"
        n += 1
    used.add(slug)
    return slug


def inline(text: str) -> str:
    """Inline Markdown: code spans, links, bold, italic."""
    parts: list[str] = []

    def stash_code(m: re.Match) -> str:
        parts.append("<code>" + escape(m.group(1)) + "</code>")
        return f"\x00{len(parts) - 1}\x00"

    s = re.sub(r"`([^`]+)`", stash_code, text)
    s = escape(s)
    s = re.sub(r"&lt;(https?://[^\s&]+)&gt;", r'<a href="\1">\1</a>', s)
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", s)
    return re.sub(r"\x00(\d+)\x00", lambda m: parts[int(m.group(1))], s)


def split_row(line: str) -> list[str]:
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    cells, cur = [], ""
    escaped = False
    for ch in line:
        if escaped:
            cur += "\\" + ch if ch != "|" else "|"
            escaped = False
        elif ch == "\\":
            escaped = True
        elif ch == "|":
            cells.append(cur.strip())
            cur = ""
        else:
            cur += ch
    cells.append(cur.strip())
    return cells


def table_html(header: list[str], rows: list[list[str]]) -> str:
    out = ['<div class="table-wrap"><table><thead><tr>']
    out += [f'<th scope="col">{inline(c)}</th>' for c in header]
    out.append("</tr></thead><tbody>")
    for row in rows:
        out.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in row) + "</tr>")
    out.append("</tbody></table></div>")
    return "".join(out)


BLOCK_START = re.compile(
    r"^(#{1,4}\s|```|>\s?|\||-{3,}\s*$|\s*([-*]|\d+\.)\s+)")


def render_markdown(text: str) -> tuple[str, list[tuple[int, str, str]]]:
    lines = text.splitlines()
    n = len(lines)
    i = 0
    out: list[str] = []
    toc: list[tuple[int, str, str]] = []
    used: set[str] = set()

    while i < n:
        line = lines[i]
        if not line.strip():
            i += 1
            continue

        fence = re.match(r"^```(\w+)?\s*$", line)
        if fence:
            lang = fence.group(1) or ""
            j = i + 1
            body = []
            while j < n and not re.match(r"^```\s*$", lines[j]):
                body.append(lines[j])
                j += 1
            cls = f' class="language-{lang}"' if lang else ""
            out.append(f"<pre><code{cls}>{highlight(chr(10).join(body), lang)}</code></pre>")
            i = j + 1
            continue

        heading = re.match(r"^(#{1,4})\s+(.*)$", line)
        if heading:
            level = len(heading.group(1))
            text_h = heading.group(2).strip()
            hid = unique_slug(text_h, used)
            out.append(f'<h{level} id="{hid}">{inline(text_h)}</h{level}>')
            if level in (2, 3):
                toc.append((level, hid, text_h))
            i += 1
            continue

        if re.match(r"^-{3,}\s*$", line):
            out.append("<hr>")
            i += 1
            continue

        if (line.lstrip().startswith("|") and i + 1 < n
                and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1])):
            header = split_row(line)
            i += 2
            rows = []
            while i < n and lines[i].lstrip().startswith("|"):
                rows.append(split_row(lines[i]))
                i += 1
            out.append(table_html(header, rows))
            continue

        if line.lstrip().startswith(">"):
            block = []
            while i < n and lines[i].lstrip().startswith(">"):
                block.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            callout = re.match(r"^\[!(NOTE|TIP|WARNING)\]\s*$", block[0].strip())
            if callout:
                body = " ".join(x.strip() for x in block[1:] if x.strip())
                out.append(f'<div class="callout"><span>{inline(body)}</span></div>')
            else:
                body = " ".join(x.strip() for x in block if x.strip())
                out.append(f"<blockquote><p>{inline(body)}</p></blockquote>")
            continue

        item = re.match(r"^\s*(?:([-*])|(\d+)\.)\s+(.*)$", line)
        if item:
            ordered = item.group(2) is not None
            items = []
            while i < n:
                m = re.match(r"^\s*(?:([-*])|(\d+)\.)\s+(.*)$", lines[i])
                if not m or (m.group(2) is not None) != ordered:
                    break
                items.append(m.group(3))
                i += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{inline(t)}</li>" for t in items) + f"</{tag}>")
            continue

        para = []
        while i < n and lines[i].strip() and not BLOCK_START.match(lines[i]):
            para.append(lines[i].strip())
            i += 1
        if not para:  # a line that looks like a block start but matched nothing above
            para = [lines[i].strip()]
            i += 1
        out.append(f"<p>{inline(' '.join(para))}</p>")

    return "\n".join(out), toc


# -- page assembly -----------------------------------------------------------


BRAND = (
    '<a class="brand" href="/" aria-label="clause — home">'
    '<picture><source media="(prefers-color-scheme: dark)" '
    'srcset="/assets/brand/clause-logo-dark.svg">'
    '<img src="/assets/brand/clause-logo-light.svg" alt="clause" height="30" width="90">'
    "</picture></a>"
)

HEADER = f"""  <header class="site-header">
    <div class="wrap nav">
      {BRAND}
      <nav class="nav-links" aria-label="Main">
        <a href="/docs/" aria-current="page">Docs</a>
        <a href="/use-cases.html">Use Cases</a>
        <a href="/docs/eval/">Eval</a>
        <a class="nav-gh" href="https://github.com/datamathcode/clause">GitHub ↗</a>
      </nav>
    </div>
  </header>"""

FOOTER = """  <footer class="site-footer">
    <div class="wrap footer-inner">
      <span>
        <a href="https://github.com/datamathcode/clause">clause</a> —
        MIT licensed · built by DMC Labs
      </span>
      <nav aria-label="Project links">
        <a href="https://github.com/datamathcode/clause">GitHub</a>
        <a href="https://pypi.org/project/clause-lang/">PyPI</a>
        <a href="/use-cases.html">Use Cases</a>
        <a href="/docs/">Docs</a>
        <a href="https://github.com/datamathcode/clause/blob/main/docs/superpowers/specs/2026-12-28-clause-design.md">Spec</a>
        <a href="https://github.com/datamathcode/clause/blob/main/eval/RESULTS.md">Eval</a>
        <a href="https://github.com/datamathcode/clause/blob/main/SECURITY.md">Security</a>
        <a href="https://github.com/datamathcode/clause/blob/main/CODE_OF_CONDUCT.md">Code of Conduct</a>
      </nav>
    </div>
  </footer>"""


def page_url(slug: str) -> str:
    return "/docs/" if slug == "index" else f"/docs/{slug}/"


def load_manifest() -> dict:
    return json.loads((DOCS / "docs.json").read_text(encoding="utf-8"))


def flatten(manifest: dict) -> list[dict]:
    pages = []
    for group in manifest["groups"]:
        for page in group["pages"]:
            page = dict(page)
            page["group"] = group["label"]
            page["url"] = page_url(page["slug"])
            pages.append(page)
    return pages


def sidebar_html(manifest: dict, current: str) -> str:
    parts = ['<nav class="docs-nav" aria-label="Documentation">']
    for group in manifest["groups"]:
        parts.append(f'<p class="docs-group">{escape(group["label"])}</p><ul>')
        for p in group["pages"]:
            cur = ' aria-current="page"' if p["slug"] == current else ""
            parts.append(f'<li><a href="{page_url(p["slug"])}"{cur}>{escape(p["nav"])}</a></li>')
        parts.append("</ul>")
    parts.append("</nav>")
    return "".join(parts)


def toc_html(toc: list[tuple[int, str, str]]) -> str:
    if not toc:
        return ""
    items = "".join(
        f'<li class="toc-h{lvl}"><a href="#{hid}">{escape(re.sub(r"`", "", txt))}</a></li>'
        for lvl, hid, txt in toc
    )
    return (f'<aside class="docs-toc" aria-label="On this page">'
            f'<p class="docs-toc-title">On this page</p><ul>{items}</ul></aside>')


def pager_html(pages: list[dict], slug: str) -> str:
    idx = next(i for i, p in enumerate(pages) if p["slug"] == slug)
    prev = pages[idx - 1] if idx > 0 else None
    nxt = pages[idx + 1] if idx + 1 < len(pages) else None
    bits = ['<nav class="docs-pager" aria-label="Previous and next">']
    if prev:
        bits.append(f'<a class="pager-prev" href="{prev["url"]}">← {escape(prev["nav"])}</a>')
    if nxt:
        bits.append(f'<a class="pager-next" href="{nxt["url"]}">{escape(nxt["nav"])} →</a>')
    bits.append("</nav>")
    return "".join(bits)


def render_page(manifest: dict, pages: list[dict], page: dict) -> tuple[str, list[tuple[int, str, str]]]:
    md = (DOCS / page["file"]).read_text(encoding="utf-8")
    for key, fn in DIRECTIVES.items():
        if key in md:
            md = md.replace(key, fn())
    body, toc = render_markdown(md)
    title = page["title"]
    url = page["url"]

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(title)} — clause docs</title>
  <meta name="description" content="{escape(page['description'])}">
  <link rel="canonical" href="{SITE}{url}">
  <link rel="icon" href="/assets/brand/favicon.svg" type="image/svg+xml">
  <link rel="icon" href="/assets/brand/favicon-32.png" sizes="32x32" type="image/png">
  <link rel="apple-touch-icon" href="/assets/brand/apple-touch-icon.png">
  <meta property="og:type" content="article">
  <meta property="og:site_name" content="clause">
  <meta property="og:title" content="{escape(title)} — clause docs">
  <meta property="og:description" content="{escape(page['description'])}">
  <meta property="og:url" content="{SITE}{url}">
  <meta property="og:image" content="{SITE}/assets/brand/clause-social-preview.png">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="theme-color" content="#f8fafc" media="(prefers-color-scheme: light)">
  <meta name="theme-color" content="#0d1117" media="(prefers-color-scheme: dark)">
  <link rel="stylesheet" href="/styles.css">
  <link rel="stylesheet" href="/docs/docs.css">
</head>
<body class="docs-page">
  <a class="skip-link" href="#main">Skip to content</a>
{HEADER}
  <div class="docs-shell">
    <aside class="docs-side">
      <label class="docs-search-label" for="docs-search">Search docs</label>
      <input class="docs-search" id="docs-search" type="search" placeholder="Search" autocomplete="off">
      <ul class="docs-hits" id="docs-hits" hidden></ul>
      {sidebar_html(manifest, page["slug"])}
    </aside>
    <main class="docs-main" id="main">
      <article class="docs-article">
{body}
        <p class="docs-edit">
          <a href="{GH}/site/docs/{page['file']}">Markdown</a>
          <span>·</span>
          <a href="https://github.com/datamathcode/clause/edit/main/site/docs/{page['file']}">Edit on GitHub</a>
        </p>
      </article>
      {pager_html(pages, page["slug"])}
    </main>
    {toc_html(toc)}
  </div>
{FOOTER}
  <script src="/docs/docs.js" defer></script>
</body>
</html>
""", toc


def search_index(pages: list[dict], tocs: dict[str, list[tuple[int, str, str]]]) -> str:
    entries = []
    for p in pages:
        entries.append({
            "title": p["title"],
            "url": p["url"],
            "description": p["description"],
            "headings": [{"id": hid, "text": re.sub(r"`", "", txt), "level": lvl}
                         for lvl, hid, txt in tocs.get(p["slug"], [])],
        })
    return json.dumps({"pages": entries}, ensure_ascii=False, sort_keys=True, indent=1) + "\n"


def llms_txt(manifest: dict, pages: list[dict]) -> str:
    out = ["# clause documentation", "",
           "> clause is a small, total, deterministic language for contracts that decide.", ""]
    for group in manifest["groups"]:
        out.append(f"## {group['label']}")
        out.append("")
        for p in group["pages"]:
            out.append(f"- [{p['title']}]({SITE}{page_url(p['slug'])}): {p['description']}")
            out.append(f"  Markdown: {SITE}/docs/{p['file']}")
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def build() -> dict[Path, str]:
    manifest = load_manifest()
    pages = flatten(manifest)
    outputs: dict[Path, str] = {}
    tocs: dict[str, list[tuple[int, str, str]]] = {}
    for page in pages:
        html_text, toc = render_page(manifest, pages, page)
        tocs[page["slug"]] = toc
        out = DOCS / "index.html" if page["slug"] == "index" else DOCS / page["slug"] / "index.html"
        outputs[out] = html_text
    outputs[DOCS / "search-index.json"] = search_index(pages, tocs)
    outputs[DOCS / "llms.txt"] = llms_txt(manifest, pages)
    return outputs


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="exit 1 when committed files differ from a fresh build")
    args = ap.parse_args(argv)

    outputs = build()
    stale = []
    for path, text in sorted(outputs.items()):
        old = path.read_text(encoding="utf-8") if path.is_file() else None
        if old != text:
            stale.append(path)
            if not args.check:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")

    if args.check:
        if stale:
            print("docs output is stale; run python3 scripts/build_docs.py:", file=sys.stderr)
            for p in stale:
                print(f"  {p.relative_to(ROOT)}", file=sys.stderr)
            return 1
        print("docs output is current")
        return 0

    print(f"wrote {len(stale)} file(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

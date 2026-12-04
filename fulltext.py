"""Web full texts (html/{slug}.html), kept in step with the records:

  sync_heads(records, highwire)   citation tags, link-preview tags and JSON-LD in each
                                  file's <head> are regenerated from the record (they were
                                  hand-written and drifted); fonts and the shared stylesheet
                                  are served from this site
  build_markdown(records)         p/{slug}/fulltext.md: the same full text as clean Markdown
                                  for AI agents (needs pandoc and BeautifulSoup; skipped
                                  with a notice when either is missing)
"""
import collections
import hashlib
import json
import os
import re
import shutil
import subprocess

BASE = "https://publications.barandiaran.net"
ROOT = os.path.dirname(os.path.abspath(__file__))
HTML = os.path.join(ROOT, "html")
FONT_IMPORT = re.compile(r"@import url\('https://fonts\.googleapis\.com/[^']*'\);\s*")
SCHEMA_TYPE = {"journalArticle": "ScholarlyArticle", "book": "Book", "bookSection": "Chapter",
               "conferencePaper": "ScholarlyArticle", "report": "Report", "thesis": "Thesis",
               "preprint": "ScholarlyArticle", "document": "CreativeWork"}


def _esc(s):
    import html
    return html.escape(s or "", quote=True)


def sync_heads(records, highwire, card_path):
    """Returns the number of files rewritten."""
    files = {r["slug"]: os.path.join(HTML, r["slug"] + ".html") for r in records if "html" in r["_local"]}
    docs = {s: open(p, encoding="utf-8").read() for s, p in files.items()}
    # the stylesheet most files share goes to html/reading.css (once)
    styles = collections.Counter()
    for d in docs.values():
        m = re.search(r"<style>(.*?)</style>", d, re.S)
        if m:
            styles[FONT_IMPORT.sub("", m.group(1)).strip()] += 1
    shared = ""
    css_path = os.path.join(HTML, "reading.css")
    if styles and styles.most_common(1)[0][1] > 1:
        shared = styles.most_common(1)[0][0]
        if not os.path.exists(css_path) or open(css_path, encoding="utf-8").read().strip() != shared:
            with open(css_path, "w", encoding="utf-8") as f:
                f.write(shared + "\n")
    changed = 0
    for r in records:
        slug = r["slug"]
        if slug not in docs:
            continue
        d = old = docs[slug]
        d = re.sub(r"\s*<!--META-START-->.*?<!--META-END-->", "", d, flags=re.S)
        d = re.sub(r'\s*<meta name="citation_[a-z_]+" content="[^"]*">', "", d)
        d = re.sub(r'\s*<link rel="icon"[^>]*>', "", d)
        card = card_path(slug)
        node = {"@context": "https://schema.org", "@type": SCHEMA_TYPE.get(r["type"], "CreativeWork"),
                "@id": r["id"], "name": r["title"], "url": f"{BASE}/html/{slug}.html",
                "mainEntityOfPage": r["id"], "encodingFormat": "text/html"}
        if r.get("license"):
            node["license"] = r["license"]
        block = "\n".join([
            "<!--META-START-->",
            highwire(r),
            '<meta property="og:type" content="article">',
            f'<meta property="og:title" content="{_esc(r["title"])}">',
            f'<meta property="og:url" content="{BASE}/html/{slug}.html">',
            *([f'<meta property="og:image" content="{BASE}/{card}">',
               '<meta name="twitter:card" content="summary_large_image">'] if card else []),
            f'<link rel="alternate" type="text/markdown" href="../p/{slug}/fulltext.md" title="Full text as Markdown">',
            *([f'<link rel="license" href="{_esc(r["license"])}">'] if r.get("license") else []),
            '<link rel="icon" href="../img/favicon-32.png" sizes="32x32">',
            '<script type="application/ld+json">' + json.dumps(node, ensure_ascii=False).replace("</", "<\\/") + "</script>",
            "<!--META-END-->"])
        d = re.sub(r'(<link rel="canonical"[^>]*>)', lambda m: block + "\n" + m.group(1), d, count=1)
        # fonts from this site; shared stylesheet
        m = re.search(r"<style>(.*?)</style>", d, re.S)
        if m:
            css = FONT_IMPORT.sub("", m.group(1)).strip()
            links = '<link rel="stylesheet" href="../fonts.css">\n'
            if shared and css == shared:
                d = d[:m.start()] + links + '<link rel="stylesheet" href="reading.css">' + d[m.end():]
            else:
                d = d[:m.start()] + links + "<style>\n" + css + "\n</style>" + d[m.end():]
            d = d.replace(links + links, links)
        if "../fonts.css" not in d:
            d = d.replace("</head>", '<link rel="stylesheet" href="../fonts.css">\n</head>', 1)
        d = re.sub(r'(<link rel="stylesheet" href="\.\./fonts\.css">\n)+', '<link rel="stylesheet" href="../fonts.css">\n', d)
        # a way back to the publication's page
        if f'../p/{slug}/' not in d.split("</header>")[0]:
            d = d.replace('<div class="topbar">', f'<div class="topbar"><a href="../p/{slug}/">← Publication page</a> &nbsp;·&nbsp; ', 1)
        if d != old:
            with open(files[slug], "w", encoding="utf-8") as f:
                f.write(d)
            changed += 1
    return changed


def _markdown(r, src):
    from bs4 import BeautifulSoup, NavigableString
    soup = BeautifulSoup(src, "html.parser")
    body = soup.find(class_="wrap") or soup.body
    licence = ""
    m = re.search(r'Licence:\s*<a href="([^"]+)">([^<]+)</a>', src)
    if m:
        licence = f"[{m.group(2)}]({m.group(1)})"
    for sel in (".topbar", "nav.toc", "header.paper-header", ".keywords", ".footer", "footer", "script", "style",
                "a.fn-back", ".note-preprint"):
        for el in body.select(sel):
            el.decompose()
    for el in body.select("span.pg"):                       # page markers of the PDF
        el.replace_with(NavigableString(f" [{el.get_text(strip=True)}] "))
    for el in body.select("sup.fn-ref"):                    # footnote calls
        n = el.get_text(strip=True).rstrip(".")
        el.replace_with(NavigableString(f"[^{n}]"))
    for ol in body.select("ol.fn-list"):                    # footnote texts
        for li in ol.find_all("li", recursive=False):
            num = li.find(class_="fn-num")
            n = num.get_text(strip=True).rstrip(".") if num else ""
            if num:
                num.decompose()
            p = soup.new_tag("p")
            p.append(NavigableString(f"[^{n}]: "))
            for c in list(li.contents):
                p.append(c.extract())
            ol.insert_before(p)
        ol.decompose()
    for el in body.select("span.secnum"):
        el.replace_with(NavigableString(el.get_text(strip=True) + ". "))
    for a in body.find_all("a"):
        href = a.get("href", "")
        if href.startswith("#") or a.find("img"):
            a.unwrap()
        elif href.startswith("../"):
            a["href"] = BASE + "/" + href[3:]
    for img in body.find_all("img"):
        if not re.match(r"https?:", img.get("src", "")):
            img["src"] = f"{BASE}/html/{img['src']}"
    out = subprocess.run(["pandoc", "-f", "html", "-t", "gfm-raw_html", "--wrap=none"],
                         input=str(body), capture_output=True, text=True, check=True).stdout
    out = re.sub(r"\\\[\^(\w+)\\\]", r"[^\1]", out)
    out = re.sub(r"\\\[(p\. \d+)\\\]", r"[\1]", out)
    out = re.sub(r"^(#+ \d+(?:\.\d+)*)\\\.", r"\1.", out, flags=re.M)   # "## 1\." -> "## 1."
    out = re.sub(r"[ \t]+\n", "\n", out)
    out = re.sub(r"\n{3,}", "\n\n", out).strip()
    names = r["authors"] or r["editors"]
    who = ", ".join((f"{a['given']} {a['family']}".strip()) if "family" in a else a["literal"] for a in names)
    head = [f"# {r['title']}", "", who, "",
            f"- **Citation:** {r['_citation_md']}",
            f"- **Publication page:** {r['id']}"]
    if "pdf" in r["links"]:
        head.append(f"- **PDF:** {r['links']['pdf']}")
    head.append(f"- **Web version:** {r['links']['html']}")
    if licence:
        head.append(f"- **Licence of the text:** {licence}")
    head += ["- **About this file:** Markdown full text generated from the web version, with notes and "
             "references. Markers such as [p. 12] give the page of the PDF where the following text is found.", ""]
    return "\n".join(head) + "\n" + out + "\n"


def build_markdown(records):
    """Writes p/{slug}/fulltext.md for every record with a web full text.
    Returns the set of slugs that have one (existing files count when the tools are missing)."""
    have = {r["slug"] for r in records
            if os.path.exists(os.path.join(ROOT, "p", r["slug"], "fulltext.md"))}
    try:
        import bs4  # noqa: F401
        ok = shutil.which("pandoc") is not None
    except ImportError:
        ok = False
    todo = [r for r in records if "html" in r["_local"]]
    if not ok:
        if todo:
            print("  ! Markdown full texts not regenerated: needs pandoc and python3-bs4 (existing files kept)")
        return have & {r["slug"] for r in todo}
    done = set()
    for r in todo:
        src = open(os.path.join(HTML, r["slug"] + ".html"), encoding="utf-8").read()
        try:
            md = _markdown(r, src)
        except Exception as ex:   # one odd file must not stop the build
            print(f"  ! fulltext.md of {r['slug']} not written: {ex}")
            continue
        d = os.path.join(ROOT, "p", r["slug"])
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "fulltext.md"), "w", encoding="utf-8") as f:
            f.write(md)
        done.add(r["slug"])
    return done


def text_licence(slug):
    """Licence stated in the web full text ('Licence: <a href=…>CC BY 4.0</a>'), as (label, url)."""
    p = os.path.join(HTML, slug + ".html")
    if not os.path.exists(p):
        return "", ""
    m = re.search(r'Licence:\s*<a href="([^"]+)">([^<]+)</a>', open(p, encoding="utf-8").read())
    return (m.group(2).strip(), m.group(1)) if m else ("", "")

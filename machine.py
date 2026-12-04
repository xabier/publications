"""Site-wide files for machines, written by build_pages.run():

  sitemap.xml               built from the records (not from directory listings)
  feed.xml                  Atom feed of recently added / updated publications
  publications.schema.json  JSON Schema of publications.json and p/{slug}/index.json
  all.bib.txt               all.bib under a name every server sends as text
"""
import datetime
import json
import os
import shutil
from xml.sax.saxutils import escape as x

BASE = "https://publications.barandiaran.net"
ROOT = os.path.dirname(os.path.abspath(__file__))
SCHEMA_VERSION = "2.0"


def _write(name, text):
    with open(os.path.join(ROOT, name), "w", encoding="utf-8") as f:
        f.write(text)


def _mdate(path):
    """Modification date (UTC) of a file of the site, '' when it does not exist."""
    p = os.path.join(ROOT, path)
    if not os.path.exists(p):
        return ""
    return datetime.datetime.fromtimestamp(os.path.getmtime(p), tz=datetime.timezone.utc).strftime("%Y-%m-%d")


def record_lastmod(r):
    """When a publication's page last changed in substance: the Zotero record or one of
    the hand-written or full-text files behind it (not the daily rebuild)."""
    s = r["slug"]
    dates = [r.get("date_modified", ""), _mdate(f"data/summaries/{s}.html"), _mdate(f"data/figures/{s}.html"),
             _mdate(f"data/presentations/{s}.html")]
    dates += [_mdate(p) for p in r["_local"].values()]
    dates += [_mdate(m["path"]) for m in r.get("_materials", []) if m.get("path")]
    return max(d for d in dates + ["2026-07-10"] if d)


def build_sitemap(records):
    urls = []
    newest = max(record_lastmod(r) for r in records)
    urls.append(("/", newest))
    import explore
    for p in explore.sitemap_paths():           # concept map: page and its two twins
        urls.append((p, newest))
    for r in records:
        lm = record_lastmod(r)
        urls.append((f"/p/{r['slug']}/", lm))
        for k in ("html", "pdf", "postprint", "txt"):
            if k in r["_local"]:
                urls.append(("/" + r["_local"][k], _mdate(r["_local"][k])))
        if "fulltext_markdown" in r["links"]:
            urls.append((f"/p/{r['slug']}/fulltext.md", lm))
        for m in r.get("_materials", []):
            if m.get("path") and m["kind"] in ("translation", "slides"):
                urls.append(("/" + m["path"], _mdate(m["path"])))
    for fn in ["llms.txt", "llms-full.txt"] + sorted(
            f for f in os.listdir(ROOT) if f.startswith("llms-full-") and f.endswith(".txt")) + \
            ["publications.json", "publications.csl.json", "all.bib", "all.ris", "feed.xml"]:
        if os.path.exists(os.path.join(ROOT, fn)):
            urls.append((f"/{fn}", newest))
    L = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    seen = set()
    for loc, lastmod in urls:
        if loc in seen:
            continue
        seen.add(loc)
        L.append(f"  <url><loc>{BASE}{x(loc)}</loc><lastmod>{lastmod}</lastmod></url>")
    L.append("</urlset>")
    _write("sitemap.xml", "\n".join(L) + "\n")
    return len(seen)


def build_feed(records, owner, limit=40):
    """Atom feed: the publications most recently added to (or changed in) the list."""
    def key(r):
        return (r.get("date_added") or "", r.get("date") or r.get("year") or "")
    recent = sorted(records, key=key, reverse=True)[:limit]
    updated = max((r.get("date_modified") or r.get("date_added") or "2026-07-10") for r in records)
    L = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<feed xmlns="http://www.w3.org/2005/Atom">',
         f"  <title>{x(owner)} — Publications</title>",
         "  <subtitle>New and updated entries of the publication list</subtitle>",
         f'  <link rel="self" type="application/atom+xml" href="{BASE}/feed.xml"/>',
         f'  <link rel="alternate" type="text/html" href="{BASE}/"/>',
         f"  <id>{BASE}/</id>",
         f"  <updated>{updated}T00:00:00Z</updated>",
         f"  <author><name>{x(owner)}</name><uri>{BASE}/</uri></author>",
         "  <rights>Metadata: CC BY-SA 4.0 / GNU FDL 1.3</rights>"]
    for r in recent:
        names = r["authors"] or r["editors"]
        who = "".join("<author><name>" + x((f"{a['given']} {a['family']}".strip()) if "family" in a else a["literal"])
                      + "</name></author>" for a in names)
        summary = (("[Summary by the site, not by the authors] " if r.get("abstract_source") == "site" else "")
                   + r["abstract"]) if r["abstract"] else r["citation_apa"]
        if len(summary) > 600:
            summary = summary[:600].rsplit(" ", 1)[0] + "…"
        L += ["  <entry>",
              f"    <title>{x(r['title'])}</title>",
              f'    <link rel="alternate" type="text/html" href="{r["id"]}"/>',
              f'    <link rel="alternate" type="text/markdown" href="{r["links"]["markdown"]}"/>',
              f"    <id>{r['id']}</id>",
              f"    <published>{(r.get('date_added') or updated)}T00:00:00Z</published>",
              f"    <updated>{(r.get('date_modified') or r.get('date_added') or updated)}T00:00:00Z</updated>",
              f"    {who}",
              f"    <category term=\"{x(r['type_label'])}\"/>",
              *(f"    <category term=\"{x(s['label'])}\"/>" for s in r.get("subjects", [])),
              f"    <summary>{x(r['citation_apa'])}\n\n{x(summary) if r['abstract'] else ''}</summary>",
              "  </entry>"]
    L.append("</feed>")
    _write("feed.xml", "\n".join(L) + "\n")
    return len(recent)


def copy_bib_txt():
    shutil.copyfile(os.path.join(ROOT, "all.bib"), os.path.join(ROOT, "all.bib.txt"))


_S = {"type": "string"}
_PERSON = {"type": "object", "description": "A person: family and given name, or a single literal name.",
           "properties": {"family": _S, "given": _S, "literal": _S}}
ITEM_SCHEMA = {
    "type": "object",
    "required": ["slug", "id", "type", "title", "year", "links"],
    "properties": {
        "slug": {**_S, "description": "Stable identifier, '{year}-{first title words}'. Never changes once published."},
        "id": {**_S, "format": "uri", "description": "Landing page; also the @id of the work in JSON-LD."},
        "citekey": {**_S, "description": "BibTeX key used in all.bib and citations/{slug}.bib."},
        "type": {"enum": ["journalArticle", "book", "bookSection", "conferencePaper", "report", "thesis",
                          "preprint", "document"], "description": "Zotero item type."},
        "type_label": _S, "title": _S,
        "authors": {"type": "array", "items": _PERSON}, "author_string": _S,
        "editors": {"type": "array", "items": _PERSON},
        "year": {**_S, "description": "Four digits, as a string."},
        "date": {**_S, "description": "Publication date: YYYY, YYYY-MM or YYYY-MM-DD."},
        "date_added": {**_S, "description": "Date the record entered the list (YYYY-MM-DD)."},
        "date_modified": {**_S, "description": "Date the record's metadata last changed (YYYY-MM-DD)."},
        "venue": {**_S, "description": "Journal, book or proceedings title."},
        "series": _S, "volume": _S, "issue": _S, "pages": _S, "publisher": _S, "place": _S, "note": _S,
        "isbn": _S, "issn": _S,
        "doi": {**_S, "description": "Bare DOI, without resolver prefix; '' when none."},
        "url": {**_S, "description": "Publisher or repository address."},
        "language": {**_S, "description": "ISO 639-1 code of the publication's language."},
        "abstract": _S,
        "abstract_source": {"enum": ["authors", "site", ""],
                            "description": "'authors': the publication's own abstract. 'site': the publication has "
                                           "none; `abstract` then holds a short summary written for this site with AI "
                                           "assistance, not to be cited as the authors' abstract."},
        "keywords": {"type": "array", "items": _S, "description": "The authors' own keywords."},
        "subjects": {"type": "array", "description": "Topics of the site's own ten-topic taxonomy.",
                     "items": {"type": "object", "properties": {"id": _S, "label": _S, "url": _S}}},
        "topics": {"type": "array", "items": _S,
                   "description": "Deprecated: labels of `subjects`, only for records without author keywords."},
        "keywords_note": _S,
        "rights": {**_S, "description": "Rights statement of the publication, as recorded; '' when not recorded."},
        "license": {**_S, "description": "URL of the open licence of the publication itself, when known. "
                                         "The site's metadata is CC BY-SA 4.0 / GNU FDL 1.3 regardless."},
        "license_label": _S,
        "part_of": {**_S, "description": "Slug of the book on this site that contains this chapter."},
        "has_parts": {"type": "array", "items": _S, "description": "Slugs of this book's chapters on this site."},
        "featured": {"type": "boolean"},
        "has_summary": {"type": "boolean"}, "has_figures": {"type": "boolean"},
        "talks": {"type": "array"}, "materials": {"type": "array"}, "reviews": {"type": "array"},
        "presentation": {"type": ["object", "null"]},
        "citation_apa": _S,
        "links": {"type": "object", "description": "Absolute URLs. Keys: landing, markdown, json, pdf, postprint, "
                  "html (web full text), fulltext_markdown (the same full text as Markdown), txt (script for "
                  "text-to-speech, references omitted), audio, podcast, bibtex, ris, publisher.",
                  "additionalProperties": {**_S, "format": "uri"}},
        "summary_html": {**_S, "description": "Only in p/{slug}/index.json: extended summary as HTML."},
        "presentation_html": {**_S, "description": "Only in p/{slug}/index.json."},
    },
}


def write_schema():
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": f"{BASE}/publications.schema.json",
        "title": "publications.json of publications.barandiaran.net",
        "description": "Absent values are empty strings or empty lists. Each item is also served alone at "
                       "p/{slug}/index.json.",
        "type": "object",
        "required": ["schema_version", "count", "items"],
        "properties": {
            "schema_version": _S, "title": _S, "homepage": _S, "generated": _S,
            "license": {"type": "array", "items": _S, "description": "Licences of this metadata."},
            "schema": _S, "count": {"type": "integer"},
            "subjects": {"type": "array", "description": "The topic taxonomy: id, label, url of the filtered list."},
            "items": {"type": "array", "items": {"$ref": "#/$defs/item"}},
        },
        "$defs": {"item": ITEM_SCHEMA},
    }
    _write("publications.schema.json", json.dumps(schema, ensure_ascii=False, indent=1) + "\n")

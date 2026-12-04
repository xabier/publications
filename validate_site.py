#!/usr/bin/env python3
"""Checks the built site for the gaps and inconsistencies that are easy to let in and
hard to see. Runs at the end of build_site.py (warnings only); on its own:

    python3 validate_site.py            # report
    python3 validate_site.py --strict   # exit status 1 when anything is reported

Data problems (a missing language, a DOI in the wrong field, two spellings of one
author) are fixed in Zotero; file problems (a file no record points to) in the site
folder or in data/site.json. Known exceptions are listed in data/site.json:
  "keep_files"   {path: reason}   files kept although no record links them
  "name_variants_ok"  [family names]   people whose given name really is recorded two ways
"""
import collections
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
BASE = "https://publications.barandiaran.net"


def _load(name, default=None):
    p = os.path.join(ROOT, name)
    if not os.path.exists(p):
        return default
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def check():
    """Returns a list of (group, message)."""
    out = []
    add = lambda g, m: out.append((g, m))
    pub = _load("publications.json")
    if not pub:
        return [("build", "publications.json is missing: run build_site.py")]
    items = pub["items"]
    site = _load("data/site.json", {})
    slugs = {i["slug"] for i in items}

    # ---- records
    for i in items:
        s = i["slug"]
        if not i.get("language"):
            add("Zotero", f"{s}: no language")
        if i["doi"] and not re.match(r"10\.\d{4,9}/\S+$", i["doi"]):
            add("Zotero", f"{s}: DOI is not a bare DOI ({i['doi']})")
        if not i["doi"] and re.search(r"doi\.org/|/10\.\d{4,9}/", i["url"]):
            add("Zotero", f"{s}: the URL contains a DOI but the DOI field is empty ({i['url']})")
        if re.search(r"\s\s|\s$|^\s", i["title"]):
            add("Zotero", f"{s}: stray spaces in the title")
        if i["title"].endswith(".") and not i["title"].endswith("..."):
            add("Zotero", f"{s}: the title ends with a full stop")
        if i["venue"].endswith("."):
            add("Zotero", f"{s}: the venue ends with a full stop ({i['venue']})")
        if not i["authors"] and not i["editors"]:
            add("Zotero", f"{s}: neither authors nor editors")
        if not i["keywords"] and not i.get("subjects"):
            add("Topics", f"{s}: no author keywords and no topic matched (data/site.json → topics)")
        if not i["doi"] and i["url"].startswith("http://"):
            add("Links", f"{s}: old http address, likely to break ({i['url']})")
    dois = collections.Counter(i["doi"].lower() for i in items if i["doi"])
    for d, n in dois.items():
        same = [i for i in items if i["doi"].lower() == d]
        books = {i["slug"] for i in same if i["type"] == "book"}
        if n > 1 and len(books) == 1 and all(i["slug"] in books or i.get("part_of") in books for i in same):
            continue   # chapters without a DOI of their own carry their book's
        if n > 1:
            add("Zotero", f"DOI {d} is used by {n} records: "
                          + ", ".join(i["slug"] for i in items if i["doi"].lower() == d))
    # one person, one spelling
    ok = set(site.get("name_variants_ok", []))
    fam = collections.defaultdict(set)
    for i in items:
        for a in i["authors"] + i["editors"]:
            if "family" in a:
                fam[a["family"]].add(a["given"])
    for f, given in sorted(fam.items()):
        if len(given) > 1 and f not in ok:
            first = {re.sub(r"[^a-záéíóúñàèòç]", "", g.lower())[:1] for g in given}
            if len(first) == 1:   # same initial: probably the same person
                add("Zotero", f"author {f}: given name written {len(given)} ways ({'; '.join(sorted(given))})")
    n_abs = sum(1 for i in items if not i["abstract"])
    if n_abs:
        add("Content", f"{n_abs} records have no abstract: " + ", ".join(i["slug"] for i in items if not i["abstract"]))
    n_lic = sum(1 for i in items if "pdf" in i["links"] and not i.get("license") and not i.get("rights"))
    if n_lic:
        add("Content", f"{n_lic} records with a PDF state no rights or licence: to review "
                       f"(python3 validate_site.py --rights lists them; fill Rights in Zotero)")
    n_sum = sum(1 for i in items if i.get("abstract_source") == "site")
    if n_sum:
        add("Content", f"{n_sum} records show a summary written for the site in place of an abstract "
                       f"(data/site-summaries/): replace with the authors' abstract in Zotero when there is one")

    # ---- every format carries the same records
    def count(name, pattern):
        p = os.path.join(ROOT, name)
        return len(re.findall(pattern, open(p, encoding="utf-8").read(), re.M)) if os.path.exists(p) else -1
    counts = {"publications.json": len(items),
              "publications.csl.json": len(_load("publications.csl.json", [])),
              "all.bib": count("all.bib", r"^@\w+\{"), "all.ris": count("all.ris", r"^TY  - "),
              "llms.txt": len(set(re.findall(r"\]\(" + re.escape(BASE) + r"/p/([^/]+)/index\.md\)",
                                             open(os.path.join(ROOT, "llms.txt"), encoding="utf-8").read())))}
    if len(set(counts.values())) > 1:
        add("Build", "the formats disagree on the number of records: " + ", ".join(f"{k} {v}" for k, v in counts.items()))
    keys = re.findall(r"^@\w+\{([^,]+),", open(os.path.join(ROOT, "all.bib"), encoding="utf-8").read(), re.M)
    for k, n in collections.Counter(keys).items():
        if n > 1:
            add("Build", f"BibTeX key {k} is used {n} times")

    # ---- files nobody points to, pointers to no file
    linked = set()
    for i in items:
        for v in i["links"].values():
            if v.startswith(BASE + "/"):
                linked.add(v[len(BASE) + 1:])
        for m in i.get("materials", []):
            if m.get("url", "").startswith(BASE + "/"):
                linked.add(m["url"][len(BASE) + 1:])
    for path in sorted(linked):
        if not os.path.exists(os.path.join(ROOT, path)) and not path.endswith("/"):
            add("Files", f"{path}: linked by a record but missing")
    keep = site.get("keep_files", {})
    for folder in ("pdfs", "html", "txt", "audio", "podcasts", "slides", "videos", "citations"):
        d = os.path.join(ROOT, folder)
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            path = f"{folder}/{fn}"
            if path in linked or path in keep or not os.path.isfile(os.path.join(d, fn)):
                continue
            if folder == "html" and (fn.endswith((".png", ".jpg", ".jpeg", ".webp", ".svg", ".css"))):
                continue   # figures and stylesheet of the web full texts
            add("Files", f"{path}: no record links to this file (link it, remove it, or list it in "
                         f"data/site.json → keep_files)")
    pdir = os.path.join(ROOT, "p")
    redirects = set(site.get("redirects", {}))
    for name in sorted(os.listdir(pdir)):
        if name not in slugs and name not in redirects:
            add("Files", f"p/{name}/: landing page of no record")

    # ---- pages
    for i in items:
        p = os.path.join(pdir, i["slug"], "index.html")
        if not os.path.exists(p):
            add("Build", f"p/{i['slug']}/index.html is missing")
            continue
        doc = open(p, encoding="utf-8").read()
        for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', doc, re.S):
            try:
                json.loads(m.group(1).replace("<\\/", "</"))
            except ValueError as ex:
                add("Build", f"p/{i['slug']}/: JSON-LD does not parse ({ex})")
        bad = re.findall(r'href="([^"]*\s[^"]*)"', doc)
        if bad:
            add("Build", f"p/{i['slug']}/: link with a raw space ({bad[0]})")
        if doc.count("<h1") != 1:
            add("Build", f"p/{i['slug']}/: {doc.count('<h1')} top-level headings")

    # ---- concept map (/explore/)
    twin = _load("explore/concepts.json")
    lay = _load("data/explore/layout.json", {}).get("concepts", {})
    if not twin or not os.path.exists(os.path.join(ROOT, "explore", "index.html")):
        add("Explore", "explore/ is missing or incomplete: run build_site.py (needs pdftotext)")
    else:
        on_map = [c for c in twin["concepts"] if "position" in c]
        new = [c["label"] for c in on_map if c["label"] not in lay]
        if new:
            add("Explore", f"{len(new)} concept(s) are on the map but not in the layout, so they sit beside their closest "
                           f"concepts for now ({', '.join(new[:8])}{'…' if len(new) > 8 else ''}). To redraw the map: "
                           "python3 explore_layout.py, then --write (every concept moves)")
        stray = [c["label"] for c in on_map if c.get("group") is None]
        if len(stray) > 3:
            add("Explore", f"{len(stray)} concepts on the map belong to no named group: check data/site.json explore.groups")
        used = {p["id"].rstrip("/").rsplit("/", 1)[-1] for c in twin["concepts"] for p in c["publications"]}
        none = sorted(slugs - used)
        if none:
            add("Explore", f"{len(none)} publication(s) with no concept at all: {', '.join(none[:6])}")
        gone = sorted(used - slugs)
        if gone:
            add("Explore", f"explore/concepts.json names publications that are not in the list: {', '.join(gone[:6])}")
        if twin.get("generated") != pub.get("generated"):
            add("Explore", f"explore/ was built on {twin.get('generated')}, the list on {pub.get('generated')}: "
                           "see the 'explore:' line of the last build")
        page = open(os.path.join(ROOT, "explore", "index.html"), encoding="utf-8").read()
        if re.search(r"__[A-Z0-9_]+__", page.split('<script type="application/json"')[0]):
            add("Explore", "explore/index.html: a placeholder of the template was not filled")
        home = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
        if 'href="explore/"' not in home:
            add("Explore", "the home page does not link to explore/")
    return out


def report(strict=False):
    found = check()
    if not found:
        print("Checks: all passed")
        return 0
    groups = collections.OrderedDict()
    for g, m in found:
        groups.setdefault(g, []).append(m)
    print(f"Checks: {len(found)} to look at  (python3 validate_site.py to see them again)")
    for g, msgs in groups.items():
        print(f"  [{g}]")
        for m in msgs[:40]:
            print(f"    - {m}")
        if len(msgs) > 40:
            print(f"    … and {len(msgs) - 40} more")
    return 1 if strict else 0


def rights_to_review():
    """Publications offered as PDF whose record states no rights or licence."""
    items = _load("publications.json")["items"]
    todo = [i for i in items if "pdf" in i["links"] and not i.get("license") and not i.get("rights")]
    for i in todo:
        print(f"{i['year']}  {i['type_label']:16}  {(i['venue'] or i['publisher'])[:38]:38}  {i['slug']}")
    print(f"{len(todo)} publications with a PDF and no rights statement. Fill the Rights field in Zotero "
          f"(for an open licence: 'CC BY 4.0', 'CC BY-SA 4.0'… or its creativecommons.org address).")


if __name__ == "__main__":
    if "--rights" in sys.argv:
        rights_to_review()
        sys.exit(0)
    sys.exit(report(strict="--strict" in sys.argv))

#!/usr/bin/env python3
"""Title, authors, DOI and keywords inside the PDF files themselves.

Many PDFs carry no embedded title or author, or a leftover of their production
("disser.dvi", "Subject:"). A reference manager or indexer that meets the file on
its own, without the landing page, then mislabels it. This writes the record's
metadata into the PDF (document information and XMP), leaving the pages untouched.

    python3 pdfmeta.py            # list the PDFs whose embedded title or author is missing or wrong
    python3 pdfmeta.py --fix      # write the metadata into those files (only those)
    python3 pdfmeta.py --fix --all   # into every PDF of a publication

Run it after adding a PDF to pdfs/ (once per file: a rewritten PDF is stored again
in git). Needs pikepdf (pip install pikepdf). Reads publications.json: run
build_site.py first. Encrypted or damaged files are reported and left alone.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
BASE = "https://publications.barandiaran.net"


def norm(s):
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())


def people(item):
    names = item["authors"] or item["editors"]
    return [f"{a['family']}, {a['given']}" if "family" in a else a["literal"] for a in names]


def targets(items):
    for it in items:
        for k in ("pdf", "postprint"):
            url = it["links"].get(k, "")
            if url.startswith(BASE + "/"):
                yield it, url[len(BASE) + 1:]


def state(pdf, item):
    """'' when the embedded title and author are right, else what is wrong."""
    info = pdf.docinfo
    title = str(info.get("/Title", "") or "")
    author = str(info.get("/Author", "") or "")
    want = norm(item["title"])[:25]
    if not title.strip():
        return "no title"
    if want not in norm(title):
        return f"title is “{title[:50]}”"
    if not author.strip():
        return "no author"
    fam = norm((item["authors"] or item["editors"] or [{}])[0].get("family", ""))
    if fam and fam not in norm(author):
        return f"author is “{author[:40]}”"
    return ""


def write(pdf, item):
    who = people(item)
    with pdf.open_metadata(set_pikepdf_as_editor=False) as meta:
        meta["dc:title"] = item["title"]
        meta["dc:creator"] = who
        if item["abstract"] and item.get("abstract_source") != "site":
            meta["dc:description"] = item["abstract"]
        if item["keywords"]:
            meta["dc:subject"] = item["keywords"]
            meta["pdf:Keywords"] = ", ".join(item["keywords"])
        meta["dc:identifier"] = f"doi:{item['doi']}" if item["doi"] else item["id"]
        meta["dc:source"] = item["id"]
        if item.get("language"):
            meta["dc:language"] = [item["language"]]
        if item.get("license"):
            meta["dc:rights"] = item["license"]
        elif item.get("rights"):
            meta["dc:rights"] = item["rights"]
    pdf.docinfo["/Title"] = item["title"]
    pdf.docinfo["/Author"] = "; ".join(who)          # the form Zotero splits into authors
    pdf.docinfo["/Subject"] = item["citation_apa"]
    if item["keywords"]:
        pdf.docinfo["/Keywords"] = ", ".join(item["keywords"])


def main():
    try:
        import pikepdf
    except ImportError:
        sys.exit("pikepdf is needed: pip install pikepdf")
    fix, every = "--fix" in sys.argv, "--all" in sys.argv
    items = json.load(open(os.path.join(ROOT, "publications.json"), encoding="utf-8"))["items"]
    wrong = done = skipped = 0
    for it, path in targets(items):
        full = os.path.join(ROOT, path)
        if not os.path.exists(full):
            continue
        try:
            pdf = pikepdf.open(full)
        except Exception as ex:
            print(f"  ! {path}: cannot be opened ({ex})")
            skipped += 1
            continue
        why = state(pdf, it)
        if not why and not every:
            pdf.close()
            continue
        wrong += bool(why)
        if not fix:
            print(f"  {path}: {why}")
            pdf.close()
            continue
        if pdf.is_encrypted:
            print(f"  ! {path}: encrypted, left as it is ({why})")
            skipped += 1
            pdf.close()
            continue
        pages = len(pdf.pages)
        tmp = full + ".meta-tmp"
        try:
            write(pdf, it)
            pdf.save(tmp)
            pdf.close()
            with pikepdf.open(tmp) as check:
                assert len(check.pages) == pages and not state(check, it)
            os.replace(tmp, full)
            done += 1
        except Exception as ex:
            print(f"  ! {path}: not changed ({ex})")
            skipped += 1
            if os.path.exists(tmp):
                os.remove(tmp)
    if fix:
        print(f"PDF metadata written into {done} files" + (f"; {skipped} left alone" if skipped else ""))
    else:
        print(f"{wrong} PDFs with missing or wrong embedded title/author"
              + (" (python3 pdfmeta.py --fix writes them)" if wrong else ""))


if __name__ == "__main__":
    main()

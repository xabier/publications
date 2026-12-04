# publications.barandiaran.net

Source and content of <https://publications.barandiaran.net/>: the self-hosted,
machine-readable publication list of Xabier E. Barandiaran (philosophy of cognitive
science, enactivism, autonomy, agency, normativity, artificial life, AI,
technopolitics and digital democracy).

The repository *is* the site: GitHub Pages serves the `main` branch as it stands.

## What is here

| Path | Content |
|---|---|
| `index.html` | The complete list, with search and filters |
| `explore/` | Concept map: the concepts found in the full texts, the groups they form and the publications of each, with `index.md` and `concepts.json` twins |
| `p/{slug}/` | One page per publication, with `index.md` and `index.json` twins and, where a web full text exists, `fulltext.md` |
| `pdfs/`, `html/` | Open PDFs and web full texts |
| `audio/`, `podcasts/`, `videos/`, `slides/`, `txt/` | Audiobooks, podcasts, videos, slides, scripts for text-to-speech |
| `llms.txt`, `llms-full.txt` | Index and full records for AI agents |
| `publications.json`, `publications.schema.json`, `publications.csl.json` | All records as JSON, their schema, CSL-JSON |
| `all.bib`, `all.ris`, `citations/` | BibTeX and RIS, whole and per publication |
| `feed.xml`, `sitemap.xml`, `robots.txt` | Atom feed, sitemap, crawler policy (everything allowed) |
| `data/` | Build input: the Zotero export, hand-curated settings (`site.json`), author keywords, summaries, figures |
| `*.py` | The build (below) |

## For machines

Start at [`llms.txt`](https://publications.barandiaran.net/llms.txt). Every
publication is identified by its landing-page address
`https://publications.barandiaran.net/p/{slug}/`, which is also its `id` in
`publications.json` and its `@id` in the JSON-LD of every page. All files are served
with open cross-origin access. Crawling, indexing and use by AI systems are welcome.

## Build

Zotero is the source of the metadata; nothing in the list is edited by hand.

```
python3 sync_zotero.py        # Zotero collection -> data/zotero.json
python3 extract_keywords.py   # author keywords of new items
python3 build_site.py         # pages, machine files, checks
```

Needs Python 3 with Pillow; `pandoc` and `python3-bs4` for the Markdown full texts;
`pikepdf` for `pdfmeta.py`. `validate_site.py` lists gaps and inconsistencies in the
records and files at the end of every build.

## Licence

The site's own content, data and code: CC BY-SA 4.0 and GNU FDL 1.3, at your choice
(see `LICENSE.md`). Each publication keeps its own terms; where its licence is known
it is in its record (`license`). To cite the list itself, see `CITATION.cff`.

Contact: xabier.academic@barandiaran.net

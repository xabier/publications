#!/usr/bin/env python3
"""
Concept map of the publications: /explore/

  count    which concepts each publication uses: full text of pdfs/{slug}.pdf plus title,
           abstract and keywords. Vocabulary: the authors' keywords, citelib.LEXICON and
           data/explore/vocabulary.json.
  relate   ties between concepts: publications in common, weighted by how much each uses them.
  place    positions and groups from data/explore/layout.json, which explore_layout.py writes
           (ForceAtlas2 + Louvain, needs networkx; run it when the map should be redrawn).
           Concepts that appeared since then are placed beside their closest concepts and
           reported by validate_site.py.
  write    explore/index.html (from data/explore/template.html), explore/index.md,
           explore/concepts.json, img/explore-map.svg, and the announcement in the header
           of the home page.

build_pages.run() calls run() once publications.json is written. Standard library + pdftotext.
Texts and counts are cached in private/cache/explore/ (not in git).

  python3 explore.py            rebuild /explore/ from publications.json
  python3 explore.py --candidates    recurrent phrases of the texts that are not concepts yet
"""
import collections
import datetime
import hashlib
import html
import json
import math
import os
import re
import subprocess
import sys

import citelib

ROOT = os.path.dirname(os.path.abspath(__file__))
BASE = "https://publications.barandiaran.net"
DATA = os.path.join(ROOT, "data", "explore")
CACHE = os.path.join(ROOT, "private", "cache", "explore")
W, H = 1200, 820            # canvas of the layout
MIN_MAP = 2                 # a concept is on the map when at least this many publications use it
RAMP = ["#d9a3a0", "#c77974", "#b0504c", "#8f2420", "#5e0b0b"]   # early to recent, one hue
STATS = {}                  # filled by run(); read by validate_site.py and build_pages.py


def _load(path, default=None):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else default


def _write(path, text):
    """Write only when the content changed, so untouched files keep their date."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path) and open(path, encoding="utf-8").read() == text:
        return False
    open(path, "w", encoding="utf-8").write(text)
    return True


# ============================================================ count

def _text(slug):
    """Text of the PDF, cached. '' when there is no PDF; None when pdftotext is missing."""
    pdf = os.path.join(ROOT, "pdfs", f"{slug}.pdf")
    if not os.path.exists(pdf):
        return ""
    cache = os.path.join(CACHE, "txt", f"{slug}.txt")
    if os.path.exists(cache) and os.path.getmtime(cache) >= os.path.getmtime(pdf):
        return open(cache, encoding="utf-8").read()
    try:
        t = subprocess.run(["pdftotext", pdf, "-"], capture_output=True, text=True, errors="ignore").stdout
    except FileNotFoundError:
        return None
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    open(cache, "w", encoding="utf-8").write(t)
    return t


def _body(t):
    """Drop the reference list (titles of cited works are not the paper's own concepts)."""
    last = None
    for m in re.finditer(r"\n\s*(References|REFERENCES|Bibliography|Referencias|Bibliograf[ií]a|Works Cited)\s*\n", t):
        last = m
    if last and last.start() > len(t) * 0.55:
        t = t[:last.start()]
    t = t.replace("-\n", "")            # undo end-of-line hyphenation
    t = re.sub(r"(?:https?://|www\.)\S+|\bdoi:\s*\S+|\S+@\S+", " ", t)          # links, DOIs, e-mail addresses
    t = re.sub(r"creative\s+commons|science\s+commons|wikimedia\s+commons", " ", t, flags=re.I)  # licence names
    return re.sub(r"\s+", " ", t)


def _pattern(term):
    toks = re.split(r"[\s\-‐–/]+", term.strip().lower())
    out = []
    for i, tk in enumerate(toks):
        tk = re.escape(tk)
        tk = re.sub(r"i[sz]ation", "i[sz]ation", tk)
        tk = re.sub(r"i[sz]e$", "i[sz]e", tk)
        tk = (tk.replace("behavior", "behaviou?r").replace("behaviour", "behaviou?r")
                .replace("modeling", "modell?ing").replace("modelling", "modell?ing"))
        if i == len(toks) - 1:
            if tk.endswith("ies"):
                tk = tk[:-3] + "(?:y|ies)"
            elif tk.endswith("y") and len(tk) > 3:
                tk = tk[:-1] + "(?:y|ies)"
            elif tk.endswith("s") and not tk.endswith("ss") and len(tk) > 4:
                tk = tk[:-1] + "s?"
            else:
                tk = tk + "(?:s|es)?"
        out.append(tk)
    return r"(?<![\w])" + r"[\s\-‐–]*".join(out) + r"(?![\w])"


def vocabulary(items):
    """concept label -> {'pats': [regex], 'src': {'keyword'|'vocabulary'|'variant'|'text'}}"""
    V = _load(os.path.join(DATA, "vocabulary.json"), {})
    merge = V.get("merge", {})
    vocab = {}

    def add(label, pats, source):
        key = merge.get(label.lower(), label)
        key = key[0].upper() + key[1:]
        e = vocab.setdefault(key, {"pats": [], "src": set()})
        e["pats"] += pats
        e["src"].add(source)

    for it in items:
        for k in it["keywords"]:
            if 3 <= len(k) <= 45:
                add(k, [_pattern(k)], "keyword")
    for label, pats in citelib.LEXICON.items():
        add(label, [p if p.startswith(r"\b") else r"(?<![\w])" + p for p in pats], "vocabulary")
    for label, pats in V.get("extra", {}).items():
        add(label, [r"(?<![\w])" + p + r"(?![\w])" if not p.startswith(r"\b") else p for p in pats], "variant")
    for label, pats in V.get("text", {}).items():
        add(label, [r"(?<![\w])" + p + r"(?![\w])" for p in pats], "text")
    low = {}                                 # the same label written with other capitals, hyphens or a plural
    for k in list(vocab):
        l = re.sub(r"[\s\-]+", " ", k.lower()).rstrip("s") if not k.lower().endswith("ss") else k.lower()
        if l in low and low[l] != k:
            vocab[low[l]]["pats"] += vocab[k]["pats"]
            vocab[low[l]]["src"] |= vocab[k]["src"]
            del vocab[k]
        else:
            low[l] = k
    for v in vocab.values():
        v["pats"] = list(dict.fromkeys(v["pats"]))
    return vocab, set(V.get("head_only", []))


def count(items):
    """-> (concepts, docs). concepts: label -> {'src', 'rate', 'pubs': {slug: (n, per10k, in_head)}}"""
    vocab, head_only = vocabulary(items)
    sigs = {k: hashlib.sha1("|".join(v["pats"]).encode()).hexdigest()[:10] for k, v in vocab.items()}
    cpath = os.path.join(CACHE, "counts.json")
    cache = _load(cpath, {})
    if "sigs" not in cache:                  # cache of the first version: one signature for the whole vocabulary
        whole = hashlib.sha1(json.dumps({k: v["pats"] for k, v in sorted(vocab.items())}, ensure_ascii=False).encode()).hexdigest()
        cache = {"sigs": sigs if cache.get("vocabulary") == whole else {}, "pubs": cache.get("pubs", {}) if cache.get("vocabulary") == whole else {}}
    # a publication is read again when its text changes; a concept is counted again, everywhere, when its patterns change
    changed = [k for k in vocab if cache["sigs"].get(k) != sigs[k]]
    comp = {}

    def rx(k):
        if k not in comp:
            comp[k] = re.compile("|".join(vocab[k]["pats"]), re.I)
        return comp[k]

    docs, fresh, touched = {}, 0, False
    for it in items:
        slug = it["slug"]
        raw = _text(slug) if "pdf" in it["links"] else ""
        if raw is None:                  # no pdftotext here: do not count from titles alone
            STATS.update(pdftotext_missing=True)
            return None, None
        head = " ".join([it["title"], it["abstract"] if it.get("abstract_source") != "site" else "", " ".join(it["keywords"])])
        key = hashlib.sha1((raw + "\x00" + head).encode("utf-8", "ignore")).hexdigest()
        hit = cache["pubs"].get(slug)
        todo = list(vocab) if not hit or hit["key"] != key else changed
        if todo:
            body = _body(raw)
            words = len(body.split())
            cnt = {} if len(todo) == len(vocab) else {k: v for k, v in hit["counts"].items() if k in vocab and k not in todo}
            for c in todo:
                n = len(rx(c).findall(body)) if words else 0
                h = bool(rx(c).search(head))
                if n or h:
                    cnt[c] = [n, int(h)]
            fresh += len(todo) == len(vocab)
            hit = cache["pubs"][slug] = {"key": key, "words": words, "counts": cnt}
            touched = True
        elif any(k not in vocab for k in hit["counts"]):
            hit["counts"] = {k: v for k, v in hit["counts"].items() if k in vocab}
            touched = True
        docs[slug] = hit
    for slug in list(cache["pubs"]):
        if slug not in docs:
            del cache["pubs"][slug]
            touched = True
    if touched or cache["sigs"] != sigs:
        cache["sigs"] = sigs
        cache.pop("vocabulary", None)
        os.makedirs(CACHE, exist_ok=True)
        json.dump(cache, open(cpath, "w", encoding="utf-8"), ensure_ascii=False)
    STATS["recounted_concepts"] = len(changed)
    total_words = sum(d["words"] for d in docs.values()) or 1
    concepts = {}
    for c in vocab:
        m = {s: d["counts"][c] for s, d in docs.items() if c in d["counts"]}
        rate = sum(v[0] for v in m.values()) * 10000 / total_words
        pubs = {}
        for s, (n, h) in m.items():
            per = n * 10000 / max(docs[s]["words"], 1)
            # in the title, abstract or keywords; or used clearly more than the publications do on average
            if h or (c not in head_only and n >= 4 and per >= max(3, 1.5 * rate)):
                pubs[s] = (n, round(per, 2), h)
        if pubs:
            concepts[c] = {"src": sorted(vocab[c]["src"]), "rate": round(rate, 2), "pubs": pubs}
    STATS.update(recounted=fresh, pdftotext_missing=False, words=sum(d["words"] for d in docs.values()),
                 with_text=sum(1 for d in docs.values() if d["words"] > 300),
                 no_text=[s for s, d in docs.items() if d["words"] <= 300])
    return concepts, docs


# ============================================================ relate

def _weight(v):
    n, per, h = v
    return (math.log1p(per) if n else 0.6) * (1.6 if h else 1.0) + (0.6 if h and n else 0)


def relate(labels, concepts):
    """Cosine similarity of the concepts' publication profiles. -> (sim, shared) as dicts of dicts."""
    vec = {c: {s: _weight(v) for s, v in concepts[c]["pubs"].items()} for c in labels}
    norm = {c: math.sqrt(sum(x * x for x in vec[c].values())) for c in labels}
    sim = {c: {} for c in labels}
    shared = {c: {} for c in labels}
    for i, a in enumerate(labels):
        va = vec[a]
        for b in labels[i + 1:]:
            vb = vec[b]
            common = va.keys() & vb.keys()
            if not common:
                continue
            s = sum(va[k] * vb[k] for k in common) / (norm[a] * norm[b])
            sim[a][b] = sim[b][a] = s
            shared[a][b] = shared[b][a] = len(common)
    return sim, shared


def _strongest(c, sim, shared, k, floor):
    cand = [(s, o) for o, s in sim[c].items() if s >= floor and shared[c][o] >= 2]
    return [o for s, o in sorted(cand, key=lambda x: (-x[0], x[1]))[:k]]


# ============================================================ place

def _hull(pts):
    pts = sorted(set(pts))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


def place(labels, sim, site):
    """-> ({label: {'x','y','g','k','g2'}}, groups, new_labels)"""
    lay = _load(os.path.join(DATA, "layout.json"), {"concepts": {}})
    pos = lay.get("concepts", {})
    named = site.get("explore", {}).get("groups", [])
    gmap = {}                                       # group number of the layout -> index of the named group
    for n, g in enumerate(named):
        if g["anchor"] in pos:
            gmap[pos[g["anchor"]]["g"]] = n
    out, new = {}, []
    for c in labels:
        if c in pos:
            p = pos[c]
            e = {"x": p["x"], "y": p["y"], "g": gmap.get(p["g"], -1), "k": int(bool(p.get("core")))}
            if e["g"] < 0:
                e["k"] = 0
            elif not e["k"] and p.get("alt") and p["alt"][1] >= 0.3 and p["alt"][0] in gmap:
                e["g2"] = gmap[p["alt"][0]]
            out[c] = e
    for c in labels:                                # arrived after the layout was drawn: beside its closest concepts
        if c in out:
            continue
        near = [o for s, o in sorted(((s, o) for o, s in sim[c].items() if o in pos), key=lambda x: (-x[0], x[1]))[:3]]
        new.append(c)
        if not near:
            seed = int(hashlib.sha1(c.encode()).hexdigest()[:6], 16)
            out[c] = {"x": 40 + seed % (W - 300), "y": H - 24, "g": -1, "k": 0}
            continue
        ws = [sim[c][o] + 0.01 for o in near]
        x = sum(pos[o]["x"] * w for o, w in zip(near, ws)) / sum(ws)
        y = sum(pos[o]["y"] * w for o, w in zip(near, ws)) / sum(ws)
        seed = int(hashlib.sha1(c.encode()).hexdigest()[:6], 16)
        ang = seed % 360 * math.pi / 180
        x = min(max(x + 34 * math.cos(ang), 20), W - 160)
        y = min(max(y + 24 * math.sin(ang), 24), H - 24)
        out[c] = {"x": round(x, 1), "y": round(y, 1), "g": gmap.get(pos[near[0]]["g"], -1), "k": 0}
    groups = []
    for n, g in enumerate(named):
        mem = [c for c in labels if out[c]["g"] == n]
        core = [c for c in mem if out[c]["k"]] or mem
        if not mem:
            continue
        groups.append({"i": n, "name": g["name"], "members": mem, "core": core, "near": g.get("label_near")})
    return out, groups, new


# ============================================================ write

def _short_authors(it):
    a = [p["family"] for p in it.get("authors", [])] or [p["family"] for p in it.get("editors", [])]
    if not a:
        return ""
    if len(a) > 3:
        return a[0] + " et al."
    return ", ".join(a[:-1]) + (" & " if len(a) > 1 else "") + a[-1]


def _thumbnail(order, concepts, where, groups, edges, bins):
    """Small picture of the map for the home page: areas, ties and circles, no names."""
    L = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="Map of concepts">',
         f'<rect width="{W}" height="{H}" fill="#fff"/>']
    for g in groups:
        pts = _hull([(where[c]["x"], where[c]["y"]) for c in g["core"] if concepts[c]["n"] >= 3])
        if len(pts) >= 3:
            d = "M" + "L".join(f"{x:.0f} {y:.0f}" for x, y in pts) + "Z"
            L.append(f'<path d="{d}" fill="#8a6f6f" fill-opacity=".09" stroke="#8a6f6f" stroke-opacity=".09" '
                     f'stroke-width="70" stroke-linejoin="round"/>')
    show = {c for c in order if concepts[c]["n"] >= 3}
    for a, b, s in edges:
        if a in show and b in show:
            L.append(f'<line x1="{where[a]["x"]:.0f}" y1="{where[a]["y"]:.0f}" x2="{where[b]["x"]:.0f}" '
                     f'y2="{where[b]["y"]:.0f}" stroke="#cfc6c6" stroke-width="2"/>')
    for c in sorted(show, key=lambda c: (-concepts[c]["n"], c)):      # a fixed order: the file must not change between builds
        r = (4 + 2.0 * math.sqrt(concepts[c]["n"])) * 1.45
        L.append(f'<circle cx="{where[c]["x"]:.0f}" cy="{where[c]["y"]:.0f}" r="{r:.1f}" fill="{RAMP[bins[c]]}" '
                 f'stroke="#fff" stroke-width="3"/>')
    L.append("</svg>")
    return "\n".join(L) + "\n"


def teaser_html():
    """The announcement for the header of the home page (wide screens: card with the picture; phones: one line)."""
    if not STATS.get("concepts"):
        return ""
    kicker = STATS.get("announce") or ""
    return ('<a class="explore-teaser" href="explore/">'
            '<img src="img/explore-map.svg" alt="" width="212" height="145">'
            '<span class="explore-teaser-text">'
            f'<span class="explore-teaser-kicker">{html.escape(kicker + " · " if kicker else "")}Concept map</span> '
            f'<span class="explore-teaser-line">{STATS["concepts"]} concepts across {STATS["publications"]} publications, '
            f'in {STATS["groups_words"]} themes</span> '
            '<span class="explore-teaser-go">Explore the map&nbsp;&rarr;</span></span></a>')


def inject_teaser(doc):
    """Put the announcement in the header of index.html (after the profile links)."""
    doc = re.sub(r"\s*<!--EXPLORE-START-->.*?<!--EXPLORE-END-->", "", doc, flags=re.S)
    t = teaser_html()
    if not t:
        return doc
    block = "\n    <!--EXPLORE-START-->" + t + "<!--EXPLORE-END-->"
    if "<!--PROFILES-END-->" in doc:
        return doc.replace("<!--PROFILES-END-->", "<!--PROFILES-END-->" + block, 1)
    return re.sub(r'(<header class="site-header">)', lambda m: m.group(1) + block, doc, count=1)


NUMBER_WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]


def run(items=None, today=None):
    """Build /explore/. `items` are the records of publications.json."""
    today = today or datetime.date.today().isoformat()
    site = _load(os.path.join(ROOT, "data", "site.json"), {})
    if items is None:
        items = _load(os.path.join(ROOT, "publications.json"))["items"]
    template = os.path.join(DATA, "template.html")
    if not os.path.exists(template):
        print("explore: data/explore/template.html is missing, /explore/ not built")
        return STATS
    counted, docs = count(items)
    if counted is None:
        print("explore: pdftotext is not installed, /explore/ left as it was")
        return STATS
    by_slug = {it["slug"]: it for it in items}
    pidx = {it["slug"]: i for i, it in enumerate(items)}
    for c in counted.values():
        c["n"] = len(c["pubs"])
    order = sorted(counted, key=lambda c: (-counted[c]["n"], c))
    on_map = [c for c in order if counted[c]["n"] >= MIN_MAP]
    sim, shared = relate(on_map, counted)
    where, groups, new = place(on_map, sim, site)
    edges = {}
    for c in on_map:                      # drawn: the four strongest ties of each concept
        for o in _strongest(c, sim, shared, 4, 0.3):
            edges[tuple(sorted((c, o)))] = round(sim[c][o], 2)
    edges = [(a, b, s) for (a, b), s in sorted(edges.items())]
    n_ties = sum(1 for a in on_map for b, s in sim[a].items() if a < b and s >= 0.2 and shared[a][b] >= 2)

    # ---- topics of the site a concept leans to, period of use
    topics = []
    for it in items:
        for sj in it["subjects"]:
            if sj["id"] not in [t[0] for t in topics]:
                topics.append([sj["id"], sj["label"]])
    tix = {t[0]: i for i, t in enumerate(topics)}
    base = collections.Counter(sj["id"] for it in items for sj in it["subjects"])
    years = [int(it["year"]) for it in items]
    y0, y1 = min(years), max(years)
    span = (y1 - y0 + 1) / len(RAMP)
    bins, tops = {}, {}
    for c in order:
        cnt = collections.Counter(sj["id"] for s in counted[c]["pubs"] for sj in by_slug[s]["subjects"])
        n = counted[c]["n"]
        ranked = sorted(cnt.items(), key=lambda x: (-(x[1] / n) * math.log(1 + len(items) / base[x[0]]), x[0]))
        tops[c] = [tix[t] for t, k in ranked if k / n >= 0.34][:3]
        ys = [int(by_slug[s]["year"]) for s in counted[c]["pubs"]]
        bins[c] = max(0, min(len(RAMP) - 1, int((sum(ys) / len(ys) - y0) // span)))

    # ---- data of the page
    SRC = {"keyword": "k", "vocabulary": "v", "variant": "v", "text": "t"}
    idx = {c: i for i, c in enumerate(order)}
    page_groups = []
    for g in groups:
        e = {"name": g["name"], "n": len(g["members"]), "core": len(g["core"]),
             "pubs": len({s for c in g["core"] for s in counted[c]["pubs"]}),
             "top": (g["core"] + [c for c in g["members"] if c not in g["core"]])[:6],
             "x": round(sum(where[c]["x"] for c in g["core"]) / len(g["core"]), 1),
             "y": round(sum(where[c]["y"] for c in g["core"]) / len(g["core"]), 1)}
        if g["near"] in idx:
            e["near"] = idx[g["near"]]
        page_groups.append(e)
    gpos = {g["i"]: n for n, g in enumerate(groups)}          # named group -> its place in the page's list
    data = {"meta": {"pubs": len(items), "withText": STATS["with_text"], "words": STATS["words"], "y0": y0, "y1": y1,
                     "w": W, "h": H, "ties": n_ties, "topics": [[t[0], t[1], 0, base[t[0]]] for t in topics]},
            "pubs": [[it["slug"], it["title"], int(it["year"]), it["type_label"], _short_authors(it), it["language"],
                      [tix[sj["id"]] for sj in it["subjects"]]] for it in items],
            "concepts": [], "edges": [[idx[a], idx[b], s] for a, b, s in edges], "groups": page_groups}
    for c in order:
        e = {"l": c, "n": counted[c]["n"], "s": "".join(sorted({SRC[s] for s in counted[c]["src"]})), "t": tops[c],
             "p": [[pidx[s], v[0], int(v[2])] for s, v in counted[c]["pubs"].items()]}
        if c in where:
            p = where[c]
            e.update({"x": p["x"], "y": p["y"], "g": gpos.get(p["g"], -1), "k": p["k"] if p["g"] in gpos else 0,
                      "r": [[idx[o], round(sim[c][o], 2), shared[c][o]] for o in _strongest(c, sim, shared, 8, 0.2)]})
            if "g2" in p and p["g2"] in gpos:
                e["g2"] = gpos[p["g2"]]
        data["concepts"].append(e)

    n_groups = len(page_groups)
    STATS.update(concepts=len(order), on_map=len(on_map), publications=len(items), groups=n_groups,
                 groups_words=NUMBER_WORDS[n_groups] if n_groups < len(NUMBER_WORDS) else str(n_groups),
                 ties=n_ties, new=new, announce=site.get("explore", {}).get("announce", ""),
                 layout=bool(_load(os.path.join(DATA, "layout.json"))))

    # ---- machine-readable twin
    gname = {n: g["name"] for n, g in enumerate(page_groups)}
    twin = {"title": "Concept map of the publications of " + site.get("owner", {}).get("name", ""),
            "homepage": f"{BASE}/explore/", "generated": today, "publications": f"{BASE}/publications.json",
            "license": "https://creativecommons.org/licenses/by-sa/4.0/",
            "method": {"counting": "A concept counts for a publication when it is in the title, abstract or keywords, or when "
                                   "the full text uses it at least four times and at 1.5 times its average rate or more. "
                                   "Reference lists, links and licence notices are not counted.",
                       "similarity": "Cosine similarity of the concepts' weighted publication profiles; ties need two "
                                     "publications in common.",
                       "groups": "Louvain communities on all ties with similarity of 0.2 or more, consensus of 60 runs.",
                       "position": f"ForceAtlas2 on the same network, on a {W} by {H} canvas.",
                       "origin": {"keyword": "keyword given by the authors", "vocabulary": "topic vocabulary of the site",
                                  "variant": "spelling or translation of a concept", "text": "recurrent phrase of the texts"}},
            "groups": [{"name": g["name"], "concepts": g["n"], "always_together": g["core"]} for g in page_groups],
            "concepts": [], "ties": [{"a": a, "b": b, "similarity": s} for a, b, s in edges]}
    for c in order:
        ys = [int(by_slug[s]["year"]) for s in counted[c]["pubs"]]
        e = {"label": c, "publications_count": counted[c]["n"], "first_year": min(ys), "last_year": max(ys),
             "origin": counted[c]["src"],
             "publications": [{"id": f"{BASE}/p/{s}/", "occurrences_in_text": v[0], "in_title_abstract_or_keywords": bool(v[2])}
                              for s, v in sorted(counted[c]["pubs"].items(), key=lambda x: (-int(by_slug[x[0]]["year"]), x[0]))]}
        if c in where:
            p = data["concepts"][idx[c]]
            e["group"] = gname.get(p["g"])
            e["on_group_border"] = bool(p["g"] >= 0 and not p["k"])
            if "g2" in p:
                e["also_close_to"] = gname[p["g2"]]
            e["position"] = [p["x"], p["y"]]
            e["related"] = [{"label": order[r[0]], "similarity": r[1], "publications_in_common": r[2]} for r in p["r"]]
        twin["concepts"].append(e)
    out = os.path.join(ROOT, "explore")
    # one concept and one tie per line: readable, and a change shows as a few lines in git
    one = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))
    head = json.dumps({k: v for k, v in twin.items() if k not in ("concepts", "ties")}, ensure_ascii=False, indent=1)
    _write(os.path.join(out, "concepts.json"),
           head[:-2] + ',\n "concepts": [\n  ' + ",\n  ".join(one(c) for c in twin["concepts"])
           + '\n ],\n "ties": [\n  ' + ",\n  ".join(one(t) for t in twin["ties"]) + "\n ]\n}\n")

    # ---- Markdown twin
    M = [f"# Concept map of the publications of {site.get('owner', {}).get('name', '')}", "",
         f"> {len(order)} concepts found in {len(items)} publications ({y0}-{y1}) and how they go together. "
         f"Interactive map: {BASE}/explore/ . Full data, with the publications of every concept: "
         f"[concepts.json]({BASE}/explore/concepts.json). Generated {today}.", "",
         "A concept counts for a publication when it is in the title, abstract or keywords, or when the full text uses it "
         "at least four times and clearly more often than the publications do on average. Two concepts are tied when "
         "largely the same publications use both. The groups are communities of that network (Louvain, consensus of 60 runs).",
         "", "## Groups", ""]
    for n, g in enumerate(page_groups):
        mem = [c for c in on_map if data["concepts"][idx[c]]["g"] == n]
        M.append(f"### {g['name']}")
        M.append("")
        M.append(f"{g['n']} concepts, {g['pubs']} publications. " + ", ".join(f"{c} ({counted[c]['n']})" for c in mem) + ".")
        M.append("")
    M += ["## Concepts", "", "Concept, number of publications, years, group, and the concepts it most goes with.", ""]
    for c in order:
        ys = [int(by_slug[s]["year"]) for s in counted[c]["pubs"]]
        line = f"- **{c}**: {counted[c]['n']} publication{'s' if counted[c]['n'] != 1 else ''}, " \
               + (f"{min(ys)}-{max(ys)}" if min(ys) != max(ys) else str(min(ys)))
        if c in where:
            p = data["concepts"][idx[c]]
            if p["g"] >= 0:
                line += f"; group: {gname[p['g']]}"
            if p["r"]:
                line += "; with: " + ", ".join(order[r[0]] for r in p["r"][:5])
        else:
            line += "; in: " + ", ".join(f"[{by_slug[s]['title']}]({BASE}/p/{s}/index.md)" for s in counted[c]["pubs"])
        M.append(line)
    _write(os.path.join(out, "index.md"), "\n".join(M) + "\n")

    # ---- page and picture
    jsonld = {"@context": "https://schema.org", "@type": ["WebPage", "Dataset"], "@id": f"{BASE}/explore/",
              "url": f"{BASE}/explore/", "name": "Concept map of the publications of " + site.get("owner", {}).get("name", ""),
              "description": f"{len(order)} concepts across {len(items)} publications ({y0}-{y1}), the ties between them "
                             f"and the {n_groups} groups they form.",
              "inLanguage": "en", "dateModified": today, "isPartOf": {"@id": f"{BASE}/#website"},
              "creator": {"@id": f"{BASE}/#person"}, "license": "https://creativecommons.org/licenses/by-sa/4.0/",
              "isBasedOn": f"{BASE}/publications.json",
              "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": f"{BASE}/explore/concepts.json"},
                               {"@type": "DataDownload", "encodingFormat": "text/markdown", "contentUrl": f"{BASE}/explore/index.md"}]}
    page = open(template, encoding="utf-8").read()
    rep = {"__NCONCEPTS__": str(len(order)), "__NPUBS__": str(len(items)), "__Y0__": str(y0), "__Y1__": str(y1),
           "__NGROUPS__": STATS["groups_words"], "__NGROUPS_CAP__": STATS["groups_words"].capitalize(),
           "__NTIES__": f"{n_ties:,}",
           "__ANALYTICS__": (f'<script data-goatcounter="https://{site["goatcounter"]}.goatcounter.com/count" async '
                             f'src="//gc.zgo.at/count.js"></script><script src="../track.js" defer></script>'
                             if site.get("goatcounter") else ""),
           "__JSONLD__": json.dumps(jsonld, ensure_ascii=False).replace("</", "<\\/"),
           "__DATA__": json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")}
    for k, v in rep.items():
        page = page.replace(k, v)
    _write(os.path.join(out, "index.html"), page)
    _write(os.path.join(ROOT, "img", "explore-map.svg"),
           _thumbnail(on_map, counted, where, groups, edges, bins))
    print(f"explore/: {len(order)} concepts ({len(on_map)} on the map, {n_ties} ties, {n_groups} groups) · "
          f"texts read for {STATS['with_text']} of {len(items)} publications · read again: {STATS['recounted']} publications, "
          f"{STATS['recounted_concepts']} concepts"
          + (f" · NOT IN THE LAYOUT: {', '.join(new)}" if new else ""))
    return STATS


def llms_lines():
    """Lines for llms.txt (build_pages.build_llms)."""
    if not os.path.exists(os.path.join(ROOT, "explore", "index.md")):
        return []
    n = f"{STATS['concepts']} concepts" if STATS.get("concepts") else "the concepts"
    return [f"- Concept map: [explore/index.md]({BASE}/explore/index.md) lists {n} found in the full texts, the groups "
            f"they form and what each goes with; [explore/concepts.json]({BASE}/explore/concepts.json) has the "
            f"publications of every concept. Interactive version: {BASE}/explore/"]


def sitemap_paths():
    return [p for p in ("/explore/", "/explore/index.md", "/explore/concepts.json")
            if os.path.exists(os.path.join(ROOT, p.strip("/"), "index.html") if p.endswith("/") else os.path.join(ROOT, p.strip("/")))]


def candidates(top=60):
    """Recurrent two- and three-word phrases of the English texts that no concept covers yet."""
    items = _load(os.path.join(ROOT, "publications.json"))["items"]
    vocab, _ = vocabulary(items)
    comp = [re.compile("|".join(v["pats"]), re.I) for v in vocab.values()]
    stop = set("the of and to in a is that for with as are this by be which from we it an on not or can its their has have "
               "these at but our such was more than other also may between into how what been were they will one all i e g "
               "et al if there no both only when some any would each those then within most while through over two new "
               "first use used using does do thus so however see fig figure section case way order terms p pp vol".split())
    junk = re.compile(r"\b(org|http|https|www|university|press|doi|department|volume|article|same|different|carried|takes?|"
                      r"give|made|even|wide|about|under|licensed|increasingly|philosophy|society|country|research|journal|"
                      r"conference|proceedings|eds?|vol)\b")
    cnt, df = collections.Counter(), collections.defaultdict(set)
    for it in items:
        if it["language"] != "en":
            continue
        w = re.findall(r"[a-z][a-z\-]+", _body(_text(it["slug"]) or "").lower())
        for n in (2, 3):
            for i in range(len(w) - n + 1):
                g = w[i:i + n]
                if g[0] in stop or g[-1] in stop or any(len(x) < 3 for x in g) or (n == 3 and g[1] in stop and g[1] != "of"):
                    continue
                ph = " ".join(g)
                cnt[ph] += 1
                df[ph].add(it["slug"])
    cand = [(ph, c, len(df[ph])) for ph, c in cnt.items() if c >= 25 and 3 <= len(df[ph]) <= 40
            and not junk.search(ph) and not any(rx.search(ph) for rx in comp)]
    cand.sort(key=lambda x: -x[1] * math.log(1 + x[2]))
    for ph, c, d in cand[:top]:
        print(f"{ph}: {c} times in {d} publications")


if __name__ == "__main__":
    if "--candidates" in sys.argv:
        candidates()
    else:
        run()

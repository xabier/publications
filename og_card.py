#!/usr/bin/env python3
"""Social-preview cards (og:image): one 1200x630 PNG per landing page, plus one
for the homepage. Messengers and social networks (Telegram, Mastodon, Bluesky,
WhatsApp, Signal...) show the card as the large image of a shared link.

Called by build_pages.run(); a card is redrawn only when its text or the design
(VERSION) changes, so a normal rebuild touches no image.

    cards/{slug}.png     type and year / title / subtitle / authors
    cards/index.png      homepage
    data/cards.json      what each card was drawn from (skip unchanged ones)

Needs Pillow (pip install pillow) and the two Libre Baskerville files in fonts/
(SIL Open Font License, see fonts/OFL.txt). Without Pillow the build still
works: existing cards are kept and new pages simply get no card.
"""

import hashlib
import json
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
CARDS = os.path.join(ROOT, "cards")
FONTS = os.path.join(ROOT, "fonts")
MANIFEST = os.path.join(ROOT, "data", "cards.json")
VERSION = 1            # bump to redraw every card after a design change

W, H, M = 1200, 630, 72
MAROON, TEXT, LIGHT, RULE = "#800000", "#2b2b2b", "#6b6b6b", "#e2dede"
SITE = "Xabier E. Barandiaran — Publications"
HOST = "publications.barandiaran.net"

HOME = ("Publications",
        "Xabier E. Barandiaran: Philosophy, autonomy, mind, life, machines, politics",
        "Books, articles, chapters, conference papers, reports and theses")


def _font(size, weight=400, italic=False):
    from PIL import ImageFont
    name = "LibreBaskerville-Italic-wght.ttf" if italic else "LibreBaskerville-wght.ttf"
    f = ImageFont.truetype(os.path.join(FONTS, name), size)
    f.set_variation_by_axes([weight])
    return f


def _wrap(d, text, f, width, words=None):
    lines, cur = [], ""
    for w in (words or text.split()):
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= width or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _clip(d, lines, n, f, width):
    """At most n lines; the last one ends in an ellipsis when text was cut."""
    if len(lines) <= n:
        return lines
    lines = lines[:n]
    last = lines[-1]
    while last and d.textlength(last + "…", font=f) > width:
        last = last.rsplit(" ", 1)[0] if " " in last else last[:-1]
    lines[-1] = last.rstrip(" ,;:") + "…"
    return lines


def _byline(d, names, suffix, f, width):
    """All the names if they fit on two lines, otherwise the first few + 'et al.'"""
    for n in range(len(names), 0, -1):
        units = [x + "," for x in names[:n]]         # a name is never split across lines
        units[-1] = names[n - 1] + (" et al." if n < len(names) else "") + suffix
        if any(d.textlength(u, font=f) > width for u in units):
            units = " ".join(units).split()          # (unless it is longer than a line)
        lines = _wrap(d, "", f, width, units)
        if len(lines) <= 2 or n == 1:
            return _clip(d, lines, 2, f, width)
    return []


def draw(out, kicker, title, names, suffix=""):
    """names: list of people (or a single descriptive line for the homepage)."""
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 16], fill=MAROON)
    x, fk = M, _font(25, 700)
    for ch in kicker.upper():                       # letter-spaced
        d.text((x, 58), ch, font=fk, fill=MAROON)
        x += d.textlength(ch, font=fk) + 3
    fy = H - 92                                      # footer
    d.line([M, fy, W - M, fy], fill=RULE, width=2)
    ff = _font(26)
    d.text((M, fy + 24), SITE, font=ff, fill=TEXT)
    d.text((W - M - d.textlength(HOST, font=ff), fy + 24), HOST, font=ff, fill=MAROON)

    # body: title in bold, subtitle (after the first colon) lighter, then the
    # authors; the type size steps down until everything fits
    main, _, sub = title.partition(": ")
    top, bottom, width = 118, fy - 26, W - 2 * M
    fa = _font(31, italic=True)
    la = _byline(d, names, suffix, fa, width) if names else []
    ha = 31 * 1.4
    for size in range(66, 33, -2):
        fm, fs = _font(size, 700), _font(max(30, round(size * 0.62)))
        lm, ls = _wrap(d, main, fm, width), (_wrap(d, sub, fs, width) if sub else [])
        hm, hs = size * 1.22, fs.size * 1.32
        total = len(lm) * hm + (16 + len(ls) * hs if ls else 0) + (26 + len(la) * ha if la else 0)
        if total <= bottom - top:
            break
    else:                                            # still too long at the smallest size
        room = bottom - top - (26 + len(la) * ha if la else 0)
        lm = _clip(d, lm, max(1, min(len(lm), int(room // hm))), fm, width)
        room -= len(lm) * hm + 16
        ls = _clip(d, ls, max(0, int(room // hs)), fs, width) if ls and room >= hs else []
        total = len(lm) * hm + (16 + len(ls) * hs if ls else 0) + (26 + len(la) * ha if la else 0)
    y = top + (bottom - top - total) / 2
    for line in lm:
        d.text((M, y), line, font=fm, fill=TEXT)
        y += hm
    if ls:
        y += 16
        for line in ls:
            d.text((M, y), line, font=fs, fill=TEXT)
            y += hs
    y += 26
    for line in la:
        d.text((M, y), line, font=fa, fill=LIGHT)
        y += ha
    # three flat colours + antialiasing: a 64-colour palette is visually identical
    # and a third of the size
    img.quantize(colors=64, dither=Image.Dither.NONE).save(out, optimize=True)


def _spec(r):
    """(kicker, title, names, suffix) for a publication record of build_pages."""
    def name(p):
        return p["literal"] if "literal" in p else f"{p['given']} {p['family']}".strip()
    people, suffix = r["authors"], ""
    if not people and r["editors"]:
        people, suffix = r["editors"], (" (eds.)" if len(r["editors"]) > 1 else " (ed.)")
    kicker = " · ".join(x for x in (r["type_label"], r["year"]) if x)
    return kicker, r["title"], [name(p) for p in people], suffix


def path(slug):
    """cards/{slug}.png relative to the site root, or '' if there is no card."""
    return f"cards/{slug}.png" if os.path.exists(os.path.join(CARDS, f"{slug}.png")) else ""


def build(records):
    """Draw the missing or outdated cards. Returns (drawn, total)."""
    try:
        import PIL  # noqa: F401
    except ImportError:
        print("og_card: Pillow not installed (pip install pillow): preview cards not updated")
        return 0, 0
    os.makedirs(CARDS, exist_ok=True)
    try:
        with open(MANIFEST, encoding="utf-8") as fh:
            seen = json.load(fh)
    except (OSError, ValueError):
        seen = {}
    todo = {"index": (HOME[0], HOME[1], [HOME[2]], "")}
    todo.update({r["slug"]: _spec(r) for r in records})
    now, drawn = {}, 0
    for slug, spec in todo.items():
        h = hashlib.sha1(json.dumps([VERSION, spec], ensure_ascii=False).encode("utf-8")).hexdigest()[:16]
        out = os.path.join(CARDS, f"{slug}.png")
        if seen.get(slug) != h or not os.path.exists(out):
            draw(out, *spec)
            drawn += 1
        now[slug] = h
    for fn in os.listdir(CARDS):                     # cards of pages that no longer exist
        if fn.endswith(".png") and fn[:-4] not in now:
            try:
                os.remove(os.path.join(CARDS, fn))
            except OSError:
                pass
    if now != seen:
        with open(MANIFEST, "w", encoding="utf-8") as fh:
            json.dump(now, fh, ensure_ascii=False, indent=1, sort_keys=True)
            fh.write("\n")
    return drawn, len(now)


if __name__ == "__main__":
    import build_site
    build_site.main()

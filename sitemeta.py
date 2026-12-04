"""Shared helpers for the build: DOI, language and licence normalisation and
small text clean-ups. Used by build_site.py, build_pages.py, citelib.py,
fulltext.py and validate_site.py."""
import re

# Zotero "Language" values -> ISO 639-1
LANG = {"en": "en", "english": "en", "eng": "en", "en-us": "en", "en-gb": "en",
        "es": "es", "español": "es", "spanish": "es", "spanish, español": "es", "spa": "es", "castellano": "es",
        "ca": "ca", "català": "ca", "catalan": "ca", "cat": "ca",
        "it": "it", "italiano": "it", "italian": "it", "ita": "it",
        "eu": "eu", "euskara": "eu", "basque": "eu",
        "fr": "fr", "français": "fr", "french": "fr", "pt": "pt", "português": "pt", "portuguese": "pt",
        "de": "de", "deutsch": "de", "german": "de"}
LANG_NAME = {"en": "English", "es": "Spanish", "ca": "Catalan", "it": "Italian", "eu": "Basque",
             "fr": "French", "pt": "Portuguese", "de": "German"}
BABEL = {"en": "english", "es": "spanish", "ca": "catalan", "it": "italian", "eu": "basque",
         "fr": "french", "pt": "portuguese", "de": "german"}


def lang_code(s):
    """ISO 639-1 code for a Zotero Language value ('' when empty or unknown)."""
    return LANG.get((s or "").strip().lower(), "")


_DOI = r"10\.\d{4,9}/[^\s\"<>?#]+"


def clean_doi(doi, url=""):
    """A bare DOI (no resolver prefix, original case). When the DOI field is empty
    and the URL is a doi.org address, the DOI is taken from the URL."""
    d = re.sub(r"(?i)^\s*(https?://(dx\.)?doi\.org/|doi:\s*)", "", (doi or "").strip()).strip()
    if not d and url:
        m = re.match(r"(?i)\s*https?://(?:dx\.)?doi\.org/(" + _DOI + r")\s*$", url)
        if m:
            d = m.group(1)
    return d if re.match(_DOI + r"$", d) else ""


def clean_abstract(s):
    """One paragraph, without a leading 'Abstract.' / 'Resumen:' label."""
    s = re.sub(r"\s+", " ", s or "").strip()
    return re.sub(r"(?i)^(abstract|resumen|summary)\s*[.:—-]\s*", "", s)


_STOP = {
    "en": set("the of and to in is that for with as are this by be which from we it an on not".split()),
    "es": set("el la los las de del y en que para con una un por se es como al sus más este esta".split()),
    "ca": set("el la els les de del i en que per amb una un es com al dels més aquest aquesta és".split()),
    "it": set("il la i le di del e in che per con una un si come alla dei della gli sono nel più".split()),
}


def guess_lang(text, default=""):
    """Language of a passage by function words; `default` when the text is short or unclear."""
    words = re.findall(r"[a-zà-ÿ']+", (text or "").lower())
    if len(words) < 12:
        return default
    score = {l: sum(1 for w in words if w in s) for l, s in _STOP.items()}
    ranked = sorted(score, key=score.get, reverse=True)
    best, second = ranked[0], ranked[1]
    if score[best] >= 4 and score[best] > 1.25 * score[second]:
        return best
    return default


_LICENSES = [
    (r"creativecommons\.org/licenses/by-sa/4\.0|cc[ _-]?by[ _-]?sa[ _-]?4", "CC BY-SA 4.0", "https://creativecommons.org/licenses/by-sa/4.0/"),
    (r"creativecommons\.org/licenses/by-nc-nd/4\.0|cc[ _-]?by[ _-]?nc[ _-]?nd[ _-]?4", "CC BY-NC-ND 4.0", "https://creativecommons.org/licenses/by-nc-nd/4.0/"),
    (r"creativecommons\.org/licenses/by-nc-sa/4\.0|cc[ _-]?by[ _-]?nc[ _-]?sa[ _-]?4", "CC BY-NC-SA 4.0", "https://creativecommons.org/licenses/by-nc-sa/4.0/"),
    (r"creativecommons\.org/licenses/by-nc/4\.0|cc[ _-]?by[ _-]?nc[ _-]?4", "CC BY-NC 4.0", "https://creativecommons.org/licenses/by-nc/4.0/"),
    (r"creativecommons\.org/licenses/by/4\.0|cc[ _-]?by[ _-]?4", "CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/"),
    (r"creativecommons\.org/licenses/by/3\.0|cc[ _-]?by[ _-]?3", "CC BY 3.0", "https://creativecommons.org/licenses/by/3.0/"),
    (r"creativecommons\.org/publicdomain/zero|cc0", "CC0 1.0", "https://creativecommons.org/publicdomain/zero/1.0/"),
]


def license_of(rights):
    """(label, url) of a recognised open licence in a rights statement, else ("", "").
    Only exact, versioned licences are recognised: 'Copyleft' or '© The Author(s)'
    stay as the rights text without a licence URL."""
    s = (rights or "").lower()
    for pat, label, url in _LICENSES:
        if re.search(pat, s):
            return label, url
    return "", ""

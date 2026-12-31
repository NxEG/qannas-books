#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
قناص الكتب وال PDF — collector.

Builds/refreshes data/books.json from sources whose material can legally be
redistributed or linked for free reading:

  * Internet Archive  — institutional scans of works published before 1929 and
                         items the Archive marks NOT_IN_COPYRIGHT / public domain.
  * OpenStax           — open university textbooks (CC BY / CC BY-NC-SA), PDF.
  * arXiv              — open-access preprints, PDF, author licence.

No HTML scraping of search pages: every source is queried through its own
public API, with a polite rate limit and an identifying User-Agent.

Only the Python standard library is used so the daily GitHub Action needs no
install step.
"""
import concurrent.futures as cf
import datetime as dt
import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
BOOKS = os.path.join(DATA, "books.json")
CACHE = os.path.join(DATA, "meta_cache.json")
UPDATES = os.path.join(DATA, "updates.json")

UA = "QannasBooksBot/1.0 (+https://nxeg.github.io/qannas-books/; catalogue maintenance)"
TODAY = dt.date.today().isoformat()

# ---------------------------------------------------------------- helpers


def fetch(url, tries=3, timeout=45, sleep=1.2):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(sleep * (i + 1))
    raise last


def fetch_json(url, **kw):
    return json.loads(fetch(url, **kw))


def clean(text, limit=None):
    if text is None:
        return ""
    if isinstance(text, (list, tuple)):
        text = " ".join(str(t) for t in text if t)
    text = html.unescape(str(text))
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if limit and len(text) > limit:
        cut = text[:limit]
        cut = cut[: cut.rfind(" ")] if " " in cut else cut
        text = cut.rstrip(" ,;:.") + "…"
    return text


def norm_key(s):
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())


# ---------------------------------------------------------------- language


LANG_MAP = {
    "arabic": ("ar", "العربية"), "english": ("en", "الإنجليزية"),
    "french": ("fr", "الفرنسية"), "german": ("de", "الألمانية"),
    "spanish": ("es", "الإسبانية"), "italian": ("it", "الإيطالية"),
    "latin": ("la", "اللاتينية"), "persian": ("fa", "الفارسية"),
    "turkish": ("tr", "التركية"), "urdu": ("ur", "الأردية"),
    "hebrew": ("he", "العبرية"), "greek": ("el", "اليونانية"),
    "russian": ("ru", "الروسية"), "dutch": ("nl", "الهولندية"),
    "portuguese": ("pt", "البرتغالية"), "sanskrit": ("sa", "السنسكريتية"),
    "judeo-arabic": ("ar", "العربية"), "chinese": ("zh", "الصينية"),
    "japanese": ("ja", "اليابانية"), "hindi": ("hi", "الهندية"),
    "swedish": ("sv", "السويدية"), "danish": ("da", "الدنماركية"),
    "polish": ("pl", "البولندية"), "catalan": ("ca", "الكاتالونية"),
    "syriac": ("syr", "السريانية"), "coptic": ("cop", "القبطية"),
    "malay": ("ms", "الملايوية"), "ottoman turkish": ("tr", "التركية"),
    "multiple": ("mul", "لغات متعددة"), "": ("und", "غير محددة"),
    # The source's own codes are ISO 639-2 (three letters). Without them every
    # French/German/Italian/Latin book fell through to "und" and was then
    # guessed to be English from the shape of its title (27 Dec: 30 of 100
    # sampled "en" records were another language).
    "eng": ("en", "الإنجليزية"), "fre": ("fr", "الفرنسية"), "fra": ("fr", "الفرنسية"),
    "ger": ("de", "الألمانية"), "deu": ("de", "الألمانية"),
    "ita": ("it", "الإيطالية"), "lat": ("la", "اللاتينية"), "spa": ("es", "الإسبانية"),
    "dut": ("nl", "الهولندية"), "nld": ("nl", "الهولندية"),
    "rus": ("ru", "الروسية"), "por": ("pt", "البرتغالية"),
    "gre": ("el", "اليونانية"), "ell": ("el", "اليونانية"),
    "ara": ("ar", "العربية"), "per": ("fa", "الفارسية"), "fas": ("fa", "الفارسية"),
    "tur": ("tr", "التركية"), "urd": ("ur", "الأردية"), "heb": ("he", "العبرية"),
    "san": ("sa", "السنسكريتية"), "chi": ("zh", "الصينية"), "zho": ("zh", "الصينية"),
    "jpn": ("ja", "اليابانية"), "hin": ("hi", "الهندية"), "swe": ("sv", "السويدية"),
    "dan": ("da", "الدنماركية"), "pol": ("pl", "البولندية"), "cat": ("ca", "الكاتالونية"),
    "syr": ("syr", "السريانية"), "cop": ("cop", "القبطية"), "may": ("ms", "الملايوية"),
    "msa": ("ms", "الملايوية"), "und": ("und", "غير محددة"), "mul": ("mul", "لغات متعددة"),
}


def lang_of(value):
    if isinstance(value, list):
        value = value[0] if value else ""
    key = str(value or "").strip().lower()
    if key in LANG_MAP:
        return LANG_MAP[key]
    for k, v in LANG_MAP.items():
        if k and k in key:
            return v
    return ("und", clean(value, 30) or "غير محددة")


# ---------------------------------------------------------------- rights

# Institutional collections whose scans the holding library cleared for open
# access. Used together with a pre-1929 imprint year.
INSTITUTIONAL = {
    "americana", "cdl", "toronto", "robarts", "university_of_toronto",
    "mcgilluniversity", "mcgilluniversityislamicstudies",
    "mcgilluniversityislamiclithographs", "library_of_americas",
    "library_of_congress", "getty", "bostonlibrary", "universallibrary",
    "wellcomelibrary", "smithsonian", "metropolitanmuseum", "folkscanomy",
    "allen_county", "cornell", "harvard", "princeton", "yale",
    "universityofcolorado", "emory", "northcarolina", "duke",
}
BLOCKED_COLLECTIONS = {
    "inlibrary", "printdisabled", "lending library", "lendinglibrary",
    "internetarchivelending", "openlibrary",
}

RIGHTS_LABEL = {
    "public_domain": "موثّق ملكية عامة",
    "open_license": "رخصة مفتوحة",
    "open_access": "وصول مفتوح",
    "undocumented": "بلا ترخيص موثّق",
    "unknown": "غير معروف",
}

# Collections whose material has no rights documentation at all. Items from
# these are admitted as links to the source record page only, marked
# "undocumented" — never as public domain.
UNDOCUMENTED_COLLECTIONS = ["booksbylanguage_arabic", "islamic_studies", "aljam3alibrary"]
# aljam3alibrary: 13k items whose titles are file slugs — parked until a
# title can be recovered from the path itself.
SKIP_UNDOCUMENTED = {"aljam3alibrary"}
MAX_UNDOCUMENTED = 3000


def ce_year(value):
    """Best-effort Gregorian year. IA 'year' is sometimes Hijri."""
    if value is None:
        return None
    s = str(value)
    m = re.search(r"(1[0-9]{3}|20[0-2][0-9])", s)
    if not m:
        return None
    y = int(m.group(1))
    if 1200 <= y <= 1500:  # Hijri
        return int(round(y * 0.970224 + 621.5774))
    return y if 1000 <= y <= dt.date.today().year + 1 else None


# ---------------------------------------------------------------- categories

CATEGORIES = [
    ("heritage", "تراث عربي وإسلامي"),
    ("literature", "أدب وشعر"),
    ("history", "تاريخ وجغرافيا"),
    ("religion", "دين ودراسات إسلامية"),
    ("philosophy", "فلسفة وعلم نفس"),
    ("science", "علوم وطب"),
    ("language", "لغة وقواميس"),
    ("children", "أطفال وناشئة"),
    ("reference", "مراجع وموسوعات"),
    ("textbooks", "مناهج وكتب دراسية"),
    ("research", "أبحاث ودراسات"),
    ("forms", "نماذج وعقود"),
]
CAT_LABEL = dict(CATEGORIES)

SUBJECT_RULES = [
    ("children", ["juvenile", "children", "nursery", "fairy tale", "picture book",
                  "أطفال", "الاطفال", "حكايات"]),
    ("language", ["dictionar", "lexic", "vocabular", "grammar", "philolog", "arabic language",
                  "قاموس", "معجم", "نحو", "لغة", "صرف", "بلاغة"]),
    ("religion", ["islam", "quran", "koran", "hadith", "fiqh", "theology", "sufi",
                  "شرعية", "إسلام", "اسلام", "فقه", "حديث", "تفسير", "قرآن", "قران",
                  "عقيدة", "تصوف", "دين"]),
    ("philosophy", ["philosophy", "psychology", "logic", "ethics", "metaphysic",
                    "فلسفة", "فلسفه", "منطق", "نفس", "أخلاق"]),
    ("science", ["science", "medicine", "medical", "physics", "chemistry", "biology",
                 "mathematics", "astronomy", "botany", "zoology", "engineering",
                 "علوم", "طب", "فيزياء", "كيمياء", "رياضيات", "فلك", "نبات", "حيوان"]),
    ("history", ["history", "geograph", "travel", "chronicle", "biograph", "تاريخ",
                 "جغرافيا", "رحلات", "تراجم", "سيرة", "بلدان"]),
    ("literature", ["literature", "poetry", "novel", "fiction", "drama", "essays",
                    "أدب", "شعر", "رواية", "روايات", "نثر", "مسرح", "ديوان", "مقامات"]),
    ("reference", ["encyclopedia", "bibliograph", "catalogue", "catalog", "periodical",
                   "موسوعة", "فهرس", "دورية", "مجلة"]),
    ("forms", ["forms", "contract", "precedent", "legal forms", "notarial",
               "عقود", "نماذج", "صكوك"]),
    ("heritage", ["manuscript", "lithograph", "islamic studies", "arabic literature",
                  "مخطوط", "تراث"]),
]


def pick_category(subjects, collections, lang_code, source, title=""):
    if source == "openstax":
        return "textbooks"
    if source == "arxiv":
        return "research"
    blob = " ".join([clean(subjects).lower(), " ".join(collections).lower(),
                     clean(title).lower()])
    for cat, keys in SUBJECT_RULES:
        for k in keys:
            if k in blob:
                return cat
    if "mcgilluniversityislamic" in " ".join(collections).lower():
        return "heritage"
    return "heritage" if lang_code == "ar" else "literature"


# ---------------------------------------------------------------- archive.org

# A source that spells an identifier differently (upper case, lower case) must
# not create a second record for a book we already publish: the id already in
# the catalogue wins, whatever its spelling. Without this the same book leaves
# the catalogue under one spelling and comes back under another.
_CANON = {}


def canon_id(new_id):
    return _CANON.get((new_id or "").lower(), new_id)


IA_FIELDS = ["identifier", "title", "creator", "year", "date", "downloads",
             "language", "collection", "subject", "publisher", "imagecount"]

# Each entry: (query, rows, sort)
IA_QUERIES = [
    # Arabic heritage — institutional scans
    ('mediatype:texts AND language:(Arabic) AND collection:(mcgilluniversityislamicstudies)',
     800, "downloads desc"),
    ('mediatype:texts AND language:(Arabic) AND collection:(mcgilluniversity)',
     300, "downloads desc"),
    ('mediatype:texts AND language:(Arabic) AND collection:(toronto)',
     300, "downloads desc"),
    ('mediatype:texts AND language:(Arabic) AND collection:(americana)',
     120, "downloads desc"),
    ('mediatype:texts AND language:(Arabic) AND possible-copyright-status:(NOT_IN_COPYRIGHT)',
     150, "downloads desc"),
    # World classics, English
    ('mediatype:texts AND collection:(cdl) AND language:(English) AND format:(Text PDF)',
     300, "downloads desc"),
    ('mediatype:texts AND collection:(americana) AND language:(English) AND format:(Text PDF)',
     300, "downloads desc"),
    ('mediatype:texts AND collection:(toronto) AND language:(English) AND format:(Text PDF)',
     250, "downloads desc"),
    # Other languages
    ('mediatype:texts AND collection:(cdl) AND language:(French) AND format:(Text PDF)',
     120, "downloads desc"),
    ('mediatype:texts AND collection:(cdl) AND language:(German) AND format:(Text PDF)',
     120, "downloads desc"),
    ('mediatype:texts AND collection:(cdl) AND language:(Spanish) AND format:(Text PDF)',
     100, "downloads desc"),
    ('mediatype:texts AND collection:(cdl) AND language:(Latin) AND format:(Text PDF)',
     80, "downloads desc"),
    # Fresh uploads across institutional collections (window filled at runtime)
    # Fresh uploads (catch newly added public-domain scans)
    ('mediatype:texts AND collection:(cdl) AND format:(Text PDF)', 250, "addeddate desc"),
    ('mediatype:texts AND collection:(americana) AND format:(Text PDF)', 200, "addeddate desc"),
    ('mediatype:texts AND language:(Arabic) AND collection:(mcgilluniversityislamicstudies)',
     200, "addeddate desc"),
    ('mediatype:texts AND language:(Arabic) AND possible-copyright-status:(NOT_IN_COPYRIGHT)',
     150, "addeddate desc"),
    # Subject-led pulls for breadth
    ('mediatype:texts AND collection:(cdl) AND subject:(mathematics OR physics OR astronomy) AND format:(Text PDF)',
     120, "downloads desc"),
    ('mediatype:texts AND collection:(cdl) AND subject:(medicine OR anatomy OR surgery) AND format:(Text PDF)',
     120, "downloads desc"),
    ('mediatype:texts AND collection:(cdl) AND subject:(philosophy OR psychology OR ethics) AND format:(Text PDF)',
     100, "downloads desc"),
    ('mediatype:texts AND collection:(cdl) AND subject:(history OR geography OR travel) AND format:(Text PDF)',
     120, "downloads desc"),
    ('mediatype:texts AND collection:(cdl) AND subject:(poetry OR fiction OR drama OR essays) AND format:(Text PDF)',
     120, "downloads desc"),
    ('mediatype:texts AND collection:(cdl) AND subject:(dictionary OR grammar OR language) AND format:(Text PDF)',
     100, "downloads desc"),
    ('mediatype:texts AND collection:(cdl) AND subject:(children OR juvenile OR fairy tales) AND format:(Text PDF)',
     100, "downloads desc"),
    ('mediatype:texts AND collection:(cdl) AND subject:(encyclopedia OR bibliography OR catalogue) AND format:(Text PDF)',
     80, "downloads desc"),
    ('mediatype:texts AND collection:(cdl) AND subject:(law OR contracts OR forms) AND format:(Text PDF)',
     100, "downloads desc"),
]


CURSOR = os.path.join(DATA, "ia_cursor.json")


def load_cursor():
    try:
        d = json.load(open(CURSOR, encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def save_cursor(c):
    try:
        with open(CURSOR, "w", encoding="utf-8") as fh:
            json.dump(c, fh, ensure_ascii=False, indent=1, sort_keys=True)
    except Exception as e:  # noqa: BLE001
        print("  ! cursor save failed:", e, file=sys.stderr)


def ckey(query, sort):
    return hashlib.md5((query + "|" + sort).encode("utf-8")).hexdigest()[:12]


def ia_search(query, rows, sort, page=1):
    """Return (docs, numFound) for one page of an advancedsearch query."""
    params = [("q", query), ("rows", str(rows)), ("page", str(page)),
              ("output", "json"), ("sort[]", sort)]
    for f in IA_FIELDS:
        params.append(("fl[]", f))
    url = "https://archive.org/advancedsearch.php?" + urllib.parse.urlencode(params)
    doc = fetch_json(url)
    resp = doc.get("response", {}) or {}
    return resp.get("docs", []) or [], int(resp.get("numFound") or 0)


KEEP_META = ("title", "creator", "date", "year", "language", "subject",
             "collection", "publisher", "description", "licenseurl",
             "possible-copyright-status", "access-restricted-item", "imagecount",
             "volume", "identifier")


def prune_meta(meta):
    m = meta.get("metadata", {}) or {}
    kept = {k: m[k] for k in KEEP_META if k in m}
    files = [{"name": f.get("name"), "format": f.get("format"), "size": f.get("size")}
             for f in (meta.get("files") or []) if str(f.get("name", "")).lower().endswith(".pdf")]
    return {"metadata": kept, "files": files}


def ia_meta(identifier):
    url = "https://archive.org/metadata/" + urllib.parse.quote(identifier)
    return fetch_json(url)


def rights_for(meta, collections, year_ce):
    m = meta.get("metadata", {}) or {}
    files = meta.get("files", []) or []
    if str(m.get("access-restricted-item", "")).lower() == "true":
        return None
    if any(str(f.get("private", "")).lower() == "true" for f in files):
        return None
    status = str(m.get("possible-copyright-status", "")).strip().upper()
    lic = str(m.get("licenseurl", "")).lower()
    colls = {c.lower() for c in collections}
    if colls & BLOCKED_COLLECTIONS:
        return None
    if status == "IN_COPYRIGHT":
        return None
    if status == "NOT_IN_COPYRIGHT":
        return {"key": "public_domain", "label": RIGHTS_LABEL["public_domain"],
                "evidence": "سجل أرشيف الإنترنت: NOT_IN_COPYRIGHT",
                "url": m.get("licenseurl") or ""}
    if "publicdomain" in lic or "creativecommons.org/publicdomain" in lic:
        return {"key": "public_domain", "label": RIGHTS_LABEL["public_domain"],
                "evidence": "المصدر يضع علامة الملكية العامة (Public Domain Mark)",
                "url": m.get("licenseurl") or ""}
    if "creativecommons.org/licenses" in lic:
        return {"key": "open_license", "label": RIGHTS_LABEL["open_license"],
                "evidence": "رخصة مشاع إبداعي معلنة على السجل",
                "url": m.get("licenseurl") or ""}
    if ((colls & INSTITUTIONAL) and not year_ce
            and any(k in " ".join(colls) for k in ("manuscript", "lithograph", "calligraphy", "codex"))):
        return {"key": "public_domain", "label": RIGHTS_LABEL["public_domain"],
                "evidence": "نسخة مؤسسية لمخطوط أو مطبوع حجري قديم بلا تاريخ نشر حديث",
                "url": m.get("licenseurl") or ""}
    if (colls & INSTITUTIONAL) and year_ce and year_ce <= 1928:
        return {"key": "public_domain", "label": RIGHTS_LABEL["public_domain"],
                "evidence": "نسخة مؤسسية (مكتبة جامعية) لطبعة صدرت عام %d قبل 1929" % year_ce,
                "url": m.get("licenseurl") or ""}
    return None


def ia_pdf(meta):
    files = meta.get("files", []) or []
    best = None
    for f in files:
        name = f.get("name", "")
        if not name.lower().endswith(".pdf"):
            continue
        fmt = (f.get("format") or "").lower()
        size = int(f.get("size") or 0) if str(f.get("size") or "0").isdigit() else 0
        score = 0
        if "text pdf" in fmt:
            score += 3
        if name.lower().endswith("_text.pdf"):
            score -= 2
        if size > 100_000:
            score += 1
        if best is None or score > best[0]:
            best = (score, name, size)
    return best


def build_ia_record(doc, meta):
    ident = doc["identifier"]
    m = meta.get("metadata", {}) or {}
    pdf = ia_pdf(meta)
    if not pdf:
        return None
    title = clean(m.get("title") or doc.get("title"), 220)
    if not title or len(title) < 3:
        return None
    if re.search(r"catalog of copyright|annual report|session laws|telephone directory|"
                 r"list of members|year ?book of|trade directory|city directory|"
                 r"catalogue of the library|index catalogue", title, re.I):
        return None
    creator = clean(m.get("creator") or doc.get("creator"), 120)
    year = ce_year(m.get("date") or m.get("year") or doc.get("year") or doc.get("date"))
    collections = doc.get("collection") or m.get("collection") or []
    if isinstance(collections, str):
        collections = [collections]
    rights = rights_for(meta, collections, year)
    if not rights:
        return None
    code, lang_label = lang_of(m.get("language") or doc.get("language"))
    if code == "und" and re.search(r"[\u0600-\u06FF]", title):
        code, lang_label = "ar", "العربية"
    elif code == "und" and re.search(r"[\u0590-\u05FF]", title):
        code, lang_label = "he", "العبرية"
    subjects = m.get("subject") or doc.get("subject") or []
    if isinstance(subjects, str):
        subjects = re.split(r"[;,]", subjects)
    subjects = [clean(s, 60) for s in subjects if clean(s)][:6]
    cat = pick_category(subjects, collections, code, "archive")
    pages = None
    for f in meta.get("files", []):
        if f.get("name", "").lower().endswith(".pdf") and str(f.get("size", "")).isdigit():
            pages = int(m.get("imagecount") or 0) or None
            break
    downloads = int(doc.get("downloads") or 0)
    desc = clean(m.get("description"), 900)
    publisher = clean(m.get("publisher"), 120)
    url = "https://archive.org/download/%s/%s" % (ident, urllib.parse.quote(pdf[1]))
    return {
        "id": canon_id("ia-" + ident),
        "source": "archive",
        "src_id": ident,
        "title": title,
        "author": creator,
        "year": year,
        "language": code,
        "language_label": lang_label,
        "category": cat,
        "subjects": subjects,
        "pages": pages,
        "downloads": downloads,
        "publisher": publisher,
        "cover": "https://archive.org/services/img/" + urllib.parse.quote(ident),
        "file_url": url,
        "format": "PDF",
        "source_url": "https://archive.org/details/" + urllib.parse.quote(ident),
        "source_label": "أرشيف الإنترنت",
        "rights": rights,
        "desc": desc,
        "added": TODAY,
    }


DOCS = os.path.join(DATA, "ia_docs.json")


FRESH_COLLECTIONS = [
    ("library_of_congress", 400), ("getty", 350), ("wellcomelibrary", 350),
    ("universallibrary", 350), ("cornell", 300), ("newyorkpubliclibrary", 300),
    ("smithsonian", 250), ("emory", 200), ("gutenberg", 250),
    ("americana", 300), ("cdl", 300), ("toronto", 250),
    ("mcgilluniversityislamicstudies", 200), ("mcgilluniversity", 200),
]


# Measured 31 Dec, the rolling 60-day window (2026-11-01 → 2026-12-31), Arabic
# texts per collection: mcgilluniversityislamicstudies 1, mcgilluniversity 1,
# toronto 1, islamic_studies 0, americana 1, library_of_congress 0 — four items
# in two months, which is why the new intake was zero Arabic for five days while
# the catalogue is 64% Arabic. The Arabic uploads are in booksbylanguage_arabic
# (225 in the same window, 328,131 in total; the 200 newest were all new to the
# catalogue) and opensource (46). Added, not swapped: the six above stay.
FRESH_ARABIC = ["mcgilluniversityislamicstudies", "mcgilluniversity", "toronto",
                "islamic_studies", "americana", "library_of_congress",
                "booksbylanguage_arabic", "opensource"]


def fresh_queries(days=60):
    today = dt.date.today()
    start = today - dt.timedelta(days=days)
    out = []
    for coll, rows in FRESH_COLLECTIONS:
        q = ("mediatype:texts AND collection:(%s) AND format:(Text PDF) AND addeddate:[%s TO %s]"
             % (coll, start.isoformat(), today.isoformat()))
        out.append((q, rows, "addeddate desc"))
    # Arabic uploads are not caught by the collection windows above (no language
    # filter there), so Arabic needs its own rolling window.
    for coll in FRESH_ARABIC:
        q = ("mediatype:texts AND language:(Arabic) AND collection:(%s) AND addeddate:[%s TO %s]"
             % (coll, start.isoformat(), today.isoformat()))
        out.append((q, 200, "addeddate desc"))
    return out


def collect_archive(existing):
    fresh = False
    if os.path.exists(DOCS):
        age_h = (time.time() - os.path.getmtime(DOCS)) / 3600.0
        fresh = age_h < 12
    if fresh and os.environ.get("REFRESH") != "1":
        try:
            data = load(DOCS, {})
            if len(data) > 500:
                print("  archive candidates (cached):", len(data))
                return data
        except Exception:
            pass
    seen = {}
    cur = load_cursor()
    for q, rows, sort in list(IA_QUERIES) + fresh_queries():
        rotate = "language:(Arabic)" in q
        k = ckey(q, sort) if rotate else None
        page = int((cur.get(k) or {}).get("page") or 1) if k else 1
        try:
            docs, total = ia_search(q, rows, sort, page)
        except Exception as e:  # noqa: BLE001
            print("  ! search failed:", q[:60], e, file=sys.stderr)
            continue
        if rotate and k:
            pages = max(1, (total + rows - 1) // rows)
            nxt = page + 1 if page < pages else 1
            cur[k] = {"page": nxt, "total": total, "rows": rows, "sort": sort,
                      "query": q[:160], "last_page": page, "last_docs": len(docs),
                      "seen_at": dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")}
            save_cursor(cur)
            print("  cursor %-24s page %d/%d -> next %d (%d docs, %d total)"
                  % (q.split("collection:(")[-1].split(")")[0][:24], page, pages, nxt, len(docs), total))
            if not docs:
                # A cursor past the last page returns nothing, quietly: 31 Dec the
                # undocumented Arabic path sat on page 9 of 1 and admitted 0 every
                # run while the log said nothing. A silent zero is worse than a
                # loud error.
                print("    WARNING: cursor page %d of %d returned 0 documents - the "
                      "cursor is past the end; it resets to 1 next run" % (page, pages))
        for d in docs:
            ident = d.get("identifier")
            if ident and ident not in seen:
                seen[ident] = d
        time.sleep(0.5)
    print("  archive candidates:", len(seen))
    with open(DOCS, "w", encoding="utf-8") as fh:
        json.dump(seen, fh, ensure_ascii=False)
    return seen


# ---------------------------------------------------------------- openstax


OS_CACHE = os.path.join(DATA, "os_cache.json")


def collect_undocumented(existing):
    """Admit undocumented Arabic collections as source-page links only."""
    out = []
    have = {b["id"] for b in existing}
    cur = load_cursor()
    for coll in UNDOCUMENTED_COLLECTIONS:
        if coll in SKIP_UNDOCUMENTED:
            print("  skipping %s (no readable titles in its metadata)" % coll)
            continue
        q = "mediatype:texts AND language:(Arabic) AND collection:(%s)" % coll
        k = ckey(q, "downloads desc")
        page = int((cur.get(k) or {}).get("page") or 1)
        try:
            docs, total = ia_search(q, 1200, "downloads desc", page)
        except Exception as e:  # noqa: BLE001
            print("  ! undocumented query failed:", coll, e, file=sys.stderr)
            continue
        pages = max(1, (total + 1200 - 1) // 1200)
        nxt = page + 1 if page < pages else 1
        cur[k] = {"page": nxt, "total": total, "rows": 1200, "sort": "downloads desc",
                  "query": q[:160], "last_page": page, "last_docs": len(docs),
                  "seen_at": dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")}
        save_cursor(cur)
        print("  undocumented %-20s page %d/%d -> next %d (%d docs, %d total)"
              % (coll, page, pages, nxt, len(docs), total))
        for d in docs:
            ident = d.get("identifier")
            if not ident or ("ia-" + ident) in have:
                continue
            title = clean(d.get("title"), 200)
            if not title or len(title) < 4 or re.fullmatch(r"[\d\s.\-_]+", title):
                continue
            if re.fullmatch(r"(book|pdf|doc|file|img|scan)[\d\s._-]*", title, re.I):
                continue
            if not re.search(r"[\u0600-\u06FF]", title):
                continue  # file-slug titles are not usable as book titles
            year = ce_year(d.get("date") or d.get("year"))
            subj = d.get("subject") or []
            if isinstance(subj, str):
                subj = re.split(r"[;,]", subj)
            subj = [clean(x, 60) for x in subj if clean(x)][:5]
            code, lbl = lang_of(d.get("language"))
            if code != "ar":
                code, lbl = "ar", "العربية"
            rec = {
                "id": canon_id("ia-" + ident), "source": "archive", "src_id": ident,
                "title": title, "author": clean(d.get("creator"), 120),
                "year": year, "language": code, "language_label": lbl,
                "category": pick_category(subj, [coll], code, "archive"),
                "subjects": subj, "pages": int(d.get("imagecount") or 0) or None,
                "downloads": int(d.get("downloads") or 0),
                "publisher": clean(d.get("publisher"), 120),
                "cover": "https://archive.org/services/img/" + ident,
                "file_url": "https://archive.org/details/" + ident,
                "format": "صفحة",
                "source_url": "https://archive.org/details/" + ident,
                "source_label": "أرشيف الإنترنت",
                "rights": {"key": "undocumented", "label": RIGHTS_LABEL["undocumented"],
                           "evidence": "لا يوجد في سجل الأرشيف أي توثيق لحالة الحقوق (لا تاريخ نشر ولا وسم ملكية عامة ولا رخصة)",
                           "url": ""},
                "desc": "", "added": TODAY, "no_detail": True,
            }
            out.append(rec)
            if len(out) >= MAX_UNDOCUMENTED:
                break
        time.sleep(0.5)
    print("  undocumented admitted:", len(out))
    return out


def collect_openstax():
    cached = load(OS_CACHE, {})
    out = []
    url = ("https://openstax.org/apps/cms/api/v2/pages/?type=books.Book"
           "&fields=title&limit=200")
    try:
        listing = fetch_json(url)
    except Exception as e:  # noqa: BLE001
        print("  ! openstax listing failed:", e, file=sys.stderr)
        return out
    for item in listing.get("items", []):
        pid = item.get("id")
        page = cached.get(str(pid))
        if not page:
            try:
                page = fetch_json("https://openstax.org/apps/cms/api/v2/pages/%s/" % pid)
                cached[str(pid)] = page
            except Exception:  # noqa: BLE001
                continue
        pdf = page.get("pdf_url") or ""
        if not pdf:
            continue
        cover = page.get("cover_url") or ""
        subjects = [c.get("subject_name", "") for c in (page.get("book_categories") or [])]
        subjects = [s for s in subjects if s]
        lic_name = clean(page.get("license_name"), 80)
        lic_url = page.get("license_url") or ""
        title = clean(page.get("title"), 200)
        out.append({
            "id": "os-%s" % pid,
            "source": "openstax",
            "src_id": str(pid),
            "title": title,
            "author": "OpenStax",
            "year": ce_year((page.get("meta") or {}).get("first_published_at")),
            "language": "en",
            "language_label": "الإنجليزية",
            "category": "textbooks",
            "subjects": subjects[:5],
            "pages": None,
            "downloads": 0,
            "publisher": "OpenStax (Rice University)",
            "cover": cover,
            "file_url": pdf,
            "format": "PDF",
            "source_url": page.get("meta", {}).get("html_url") or "",
            "source_label": "OpenStax",
            "rights": {"key": "open_license", "label": RIGHTS_LABEL["open_license"],
                       "evidence": ("رخصة %s" % lic_name) if lic_name else "كتاب مفتوح من OpenStax",
                       "url": lic_url},
            "desc": clean(page.get("book_description") or page.get("deck"), 900),
            "added": TODAY,
        })
        time.sleep(0.05)
    with open(OS_CACHE, "w", encoding="utf-8") as fh:
        json.dump(cached, fh, ensure_ascii=False)
    print("  openstax books:", len(out))
    return out


# ---------------------------------------------------------------- arxiv

ARXIV_CATS = ["cs.AI", "cs.LG", "cs.CR", "cs.HC", "econ.GN", "math.OC",
              "stat.ML", "physics.data-an", "q-bio.NC", "eess.SP"]


def collect_arxiv(per_cat=4):
    out = []
    for cat in ARXIV_CATS:
        url = ("http://export.arxiv.org/api/query?search_query=cat:%s"
               "&start=0&max_results=%d&sortBy=submittedDate&sortOrder=descending"
               % (cat, per_cat))
        try:
            xml = fetch(url, timeout=60)
        except Exception as e:  # noqa: BLE001
            print("  ! arxiv failed", cat, e, file=sys.stderr)
            continue
        for entry in re.findall(r"<entry>(.*?)</entry>", xml, re.S):
            def tag(t):
                m = re.search(r"<%s[^>]*>(.*?)</%s>" % (t, t), entry, re.S)
                return clean(m.group(1)) if m else ""
            aid = tag("id").rsplit("/abs/", 1)[-1]
            if not aid:
                continue
            title = tag("title")
            summary = tag("summary")
            published = tag("published")[:10]
            authors = re.findall(r"<name>(.*?)</name>", entry)
            out.append({
                "id": "ax-" + aid.replace("/", "_"),
                "source": "arxiv",
                "src_id": aid,
                "title": title,
                "author": clean(", ".join(authors[:4]), 140),
                "year": ce_year(published),
                "language": "en",
                "language_label": "الإنجليزية",
                "category": "research",
                "subjects": [cat],
                "pages": None,
                "downloads": 0,
                "publisher": "arXiv",
                "cover": "",
                "file_url": "https://arxiv.org/pdf/" + aid,
                "format": "PDF",
                "source_url": "https://arxiv.org/abs/" + aid,
                "source_label": "arXiv",
                "rights": {"key": "open_access", "label": RIGHTS_LABEL["open_access"],
                           "evidence": "نسخة معتمدة من المؤلف منشورة على arXiv بوصول مفتوح",
                           "url": "https://arxiv.org/help/license"},
                "desc": summary,
                "added": TODAY,
            })
        time.sleep(3)  # arXiv asks for >= 3s between API calls
    print("  arxiv papers:", len(out))
    return out



# ---------------------------------------------------------------- library of congress
# Arabic books digitised by the Library of Congress. A record is admitted only
# when the item's own rights statement on loc.gov says "public domain"; the
# statement text is stored as the evidence, with the country of the source.

LOC_CACHE = os.path.join(DATA, "loc_rights.json")
LOC_BATCH = 90          # item-rights lookups per run
LOC_PAGES = 3           # search pages examined per run
LOC_SEARCH = ("https://www.loc.gov/books/?fa=language:arabic&fa=access-condition:online"
              "&fo=json&c=50&sp=%d&at=results,pagination")
LOC_ITEM = "https://www.loc.gov/item/%s/?fo=json&at=item"
PD_RE = re.compile(r"(are|is)\s+in\s+the\s+public\s+domain|public\s+domain\s+mark|no\s+known\s+copyright\s+restrictions", re.I)
# Fair-use wording or "rights assessment is your responsibility" is NOT
# public-domain evidence, even when the boilerplate later says "public domain".
NOT_PD_RE = re.compile(r"fair\s+use|rights\s+assessment\s+is\s+your\s+responsibility", re.I)


LOC_LANG = {"ara": "ar", "arabic": "ar", "per": "fa", "fas": "fa", "persian": "fa",
            "urd": "ur", "urdu": "ur", "ota": "tr", "tur": "tr", "turkish": "tr",
            "eng": "en", "english": "en", "fre": "fr", "fra": "fr", "ger": "de",
            "deu": "de", "lat": "la", "heb": "he", "syr": "syr", "cop": "cop"}
LANG_LABEL_AR = {"ar": "العربية", "fa": "الفارسية", "ur": "الأردية", "tr": "التركية",
                 "en": "الإنجليزية", "fr": "الفرنسية", "de": "الألمانية",
                 "la": "اللاتينية", "he": "العبرية", "syr": "السريانية", "cop": "القبطية"}


def loc_lang(langs):
    """Language comes from the source's own field, never from the title's shape."""
    codes = [LOC_LANG.get(str(l).strip().lower()) for l in (langs or [])]
    codes = [c for c in codes if c]
    if not codes:
        return None
    # The item's language is the one the source lists first; extra languages are
    # kept in source_language and shown, but they do not turn a Persian book Arabic.
    return codes[0]


def loc_id(res):
    raw = str(res.get("id") or res.get("url") or "")
    return raw.rstrip("/").rsplit("/", 1)[-1]


def loc_rights(iid, cache):
    if iid in cache:
        return cache[iid]
    try:
        d = fetch_json(LOC_ITEM % iid)
    except Exception as e:  # noqa: BLE001
        print("    ! loc rights failed:", iid, e, file=sys.stderr)
        return None
    it = d.get("item", {}) or {}
    raw = it.get("rights") or []
    if isinstance(raw, str):
        raw = [raw]
    txt = clean(" ".join(str(x) for x in raw), 700)
    cache[iid] = txt
    return txt


def loc_record(res, rights_text):
    iid = loc_id(res)
    if not iid:
        return None
    pdf = ""
    for rr in (res.get("resources") or []):
        if isinstance(rr, dict) and rr.get("pdf"):
            pdf = rr["pdf"]
            break
    if not pdf:
        return None
    item = res.get("item") or {}
    langs = item.get("language") or res.get("language") or []
    if isinstance(langs, str):
        langs = [langs]
    code = loc_lang(langs)
    if not code:
        return None
    title = clean(res.get("title"), 200)
    if not title:
        return None
    contrib = item.get("contributors") or res.get("contributor") or []
    if isinstance(contrib, str):
        contrib = [contrib]
    subj = res.get("subject") or []
    if isinstance(subj, str):
        subj = [subj]
    subj = [clean(x, 60) for x in subj if clean(x)][:5]
    cover = res.get("image_url") or ""
    if isinstance(cover, list):
        cover = cover[0] if cover else ""
    return {
        "id": "loc-" + iid, "source": "loc", "src_id": iid,
        "title": title,
        "author": clean(", ".join(str(c) for c in contrib[:3]), 140),
        "year": ce_year(res.get("date") or item.get("date")),
        "language": code, "language_label": LANG_LABEL_AR.get(code, code),
        "source_language": ", ".join(str(l) for l in langs),
        "category": pick_category(subj, ["library of congress"], "ar", "loc"),
        "subjects": subj,
        "pages": None,
        "downloads": 0,
        "publisher": clean(item.get("created_published"), 120) or "Library of Congress",
        "cover": cover,
        "file_url": pdf,
        "format": "PDF",
        "source_url": str(res.get("id") or ""),
        "source_label": "مكتبة الكونغرس الأمريكية",
        "rights": {"key": "public_domain", "label": RIGHTS_LABEL["public_domain"],
                   "evidence": rights_text,
                   "url": str(res.get("id") or "")},
        "country": "الولايات المتحدة",
        "license_declaration": rights_text,
        "desc": clean(res.get("description"), 500),
        "added": TODAY,
    }


def collect_loc(existing):
    out = []
    have = {b["id"] for b in existing}
    cache = load(LOC_CACHE, {})
    cur = load_cursor()
    key = "loc:arabic"
    sp = int((cur.get(key) or {}).get("sp") or 1)
    total = None
    cands = []
    for page in range(LOC_PAGES):
        try:
            d = fetch_json(LOC_SEARCH % sp)
        except Exception as e:  # noqa: BLE001
            print("  ! loc search failed:", e, file=sys.stderr)
            break
        results = d.get("results") or []
        total = (d.get("pagination") or {}).get("of")
        print("  loc page sp=%d: %d results (of %s)" % (sp, len(results), total))
        if not results:
            sp = 1
            break
        for res in results:
            iid = loc_id(res)
            if not iid or ("loc-" + iid) in have:
                continue
            if not any(isinstance(r, dict) and r.get("pdf") for r in (res.get("resources") or [])):
                continue
            cands.append(res)
        sp += 1
        time.sleep(0.3)

    todo = [r for r in cands if loc_id(r) not in cache][:LOC_BATCH]
    lookups = 0
    if todo:
        with cf.ThreadPoolExecutor(max_workers=8) as ex:
            for iid, txt in zip([loc_id(r) for r in todo],
                                ex.map(lambda r: loc_rights(loc_id(r), cache), todo)):
                lookups += 1
                print("   rights %d/%d %s -> %s" % (lookups, len(todo), iid,
                      "PD" if txt and PD_RE.search(txt) and not NOT_PD_RE.search(txt) else ("none" if not txt else "other")), flush=True)
    for res in cands:
        iid = loc_id(res)
        txt = cache.get(iid)
        if not txt or not PD_RE.search(txt) or NOT_PD_RE.search(txt):
            continue
        rec = loc_record(res, txt)
        if rec and rec["id"] not in have:
            have.add(rec["id"])
            out.append(rec)

    cur[key] = {"sp": sp if sp else 1, "total": total,
                "seen_at": dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
                "lookups": lookups}
    save_cursor(cur)
    with open(LOC_CACHE, "w", encoding="utf-8") as fh:
        json.dump(cache, fh, ensure_ascii=False)
    print("  loc admitted:", len(out), "| new rights lookups:", lookups, "| candidates:", len(cands))
    return out


def title_key(s):
    """Arabic-safe normaliser for duplicate detection (norm_key strips Arabic)."""
    s = (s or "").lower()
    s = re.sub(r"[\u064B-\u0652\u0640\u0670]", "", s)      # diacritics, tatweel
    s = re.sub(r"[\u0623\u0625\u0622\u0671]", "\u0627", s)  # alef forms
    s = s.replace("\u0649", "\u064A").replace("\u0629", "\u0647")  # alef maqsura, ta marbuta
    s = re.sub(r"[^\w\u0600-\u06FF]+", "", s)
    return s


_MERGED_REDIRECTS = {}
_MERGE_LOG = []
# A merge is a decision, not an event: once a record has been merged into
# another, that is true until someone undoes it. Recording it again on every
# run made merges.json grow with the same pairs (28 Dec: 13 lines for 6
# records, and the same six merged again four hours later), and the count in
# every report described the process instead of the catalogue.
_MERGES_PATH = os.path.join(ROOT, "data", "merges.json")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import merge_rules as _merge_rules  # noqa: E402
try:
    _KNOWN_MERGES = {(m.get("loser_id"), m.get("winner_id"))
                     for m in (load(_MERGES_PATH, []) or []) if isinstance(m, dict)}
except Exception:  # noqa: BLE001
    _KNOWN_MERGES = set()
_KNOWN_LOSERS = {l for l, w in _KNOWN_MERGES if l}

# Titles this project generates when a record carries no title of its own
# (written by arabize.py, which also sets `generated_title` on the record).
# Such a title is not an identity: unrelated records can share one word for
# word, and merging on it swallowed 32 different books into one in December
# 2026. A record with a generated title is identified by its own id, full stop.
_GENERATED_MARK = "— بلا بيانات عنوان في السجل"


def is_generated_title(r):
    if r.get("generated_title"):
        return True
    t = (r.get("title") or "")
    return (not t.strip()) or _GENERATED_MARK in t


def _author_key(r):
    return title_key(r.get("author"))


def _slug(s):
    s = re.sub(r"[^a-z0-9\-]+", "-", (s or "").lower())
    return re.sub(r"-{2,}", "-", s).strip("-")[:90] or "book"


def _volume_key(r):
    """The volume/part a record is, as a string, or '' when it says nothing.

    Volume markers live in the identifier («..._v3-4-15549», «...-v10-43391»)
    and in the title («الجزء الثاني»). Two records that name different volumes
    are different books.
    """
    for src in (r.get("id") or "", r.get("title") or "", r.get("volume") or ""):
        m = re.search(r"[_\-]v(\d+)(?:[_\-]|$)", src)
        if m:
            return m.group(1)
        m = re.search(r"(?:الجزء|جزء|المجلد|مجلد)\s*([0-9٠-٩]+)", src)
        if m:
            return m.group(1).translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    return ""


def dedupe(records, known=None):
    """Collapse one book that arrived from two collections.

    Keeps the better copy: documented rights first, then the one with a cover,
    then the more downloaded. Distinct volumes differ by title, author or year,
    and those stay separate.
    """
    rank = {"public_domain": 0, "open_license": 1, "open_access": 2, "undocumented": 3}
    known = known or set()

    def score(r):
        # A record already in the catalogue keeps its id: merging two copies must
        # not move a live URL to a new one and leave a 404 behind.
        return (0 if r.get("id") in known else 1,
                rank.get(r["rights"]["key"], 9), 0 if r.get("cover") else 1,
                -int(r.get("downloads") or 0))
    import difflib
    best, order, merged = {}, [], 0
    by_title = {}
    for r in records:
        # The volume is part of the identity: «المنار» part 3 and part 10 are
        # different books by the same author in the same year. Without this the
        # key matched them and 49 volumes of one periodical collapsed into one
        # page, taking their URLs out of the catalogue.
        k = (title_key(r.get("title")), title_key(r.get("author")),
             str(r.get("year") or ""), _volume_key(r))
        # The same scan uploaded twice with a slightly different title
        # ("...pdf----mushaf" vs "...pdf---mushaf") is one book, not two.
        tk = k[0]
        # A title alone is not an identity: volumes, parts and editions share one.
        # Merge only when the author and the year agree too, and then only on a
        # near-identical title.
        # A title alone is not an identity: two manuscripts called «رسالة» are
        # two books. Keying the map on the title merged them and dropped a live
        # id, so the author and the year are part of the key.
        if tk and (tk, k[1], k[2], k[3]) in by_title:
            k = by_title[(tk, k[1], k[2], k[3])]
        elif tk:
            for (kt, ka, ky, kv), key in by_title.items():
                if ka != k[1] or ky != k[2] or kv != k[3]:
                    continue
                if abs(len(kt) - len(tk)) <= 3 and difflib.SequenceMatcher(None, kt, tk).ratio() >= 0.97:
                    k = key
                    break
            by_title[(tk, k[1], k[2], k[3])] = k
        # A generated title is not a key. Never merge on one, and never merge a
        # record that has none at all: an empty key pools every thin record.
        if is_generated_title(r) or not k[0] or len(k[0]) < 4:
            order.append(("solo", id(r)))
            best[order[-1]] = r
            continue
        if k not in best:
            best[k] = r
            order.append(k)
        else:
            # Two different authors are two different books, whatever the title
            # says. Only an empty author on one side leaves the question open.
            ka, kb = _author_key(r), _author_key(best[k])
            if ka and kb and ka != kb:
                order.append(("solo", id(r)))
                best[order[-1]] = r
                continue
            merged += 1
            winner = r if score(r) < score(best[k]) else best[k]
            loser = best[k] if winner is r else r
            # A merge that swallows an already-published book would move a live
            # URL. Keep the winner and leave a redirect behind from the loser.
            _pair = (loser.get("id"), winner.get("id"))
            if (loser.get("id") in known and loser.get("id") != winner.get("id")
                    and _pair not in _KNOWN_MERGES):
                _MERGED_REDIRECTS[_slug(loser["id"])] = _slug(winner["id"])
                # Every merge is written down with both sides and the reason.
                # A count alone hides a wrong merge; a line with the two titles
                # and the author and year shows it.
                _MERGE_LOG.append({
                    "loser_id": loser.get("id"), "loser_title": loser.get("title"),
                    "loser_author": loser.get("author"), "loser_year": loser.get("year"),
                    "winner_id": winner.get("id"), "winner_title": winner.get("title"),
                    "winner_author": winner.get("author"), "winner_year": winner.get("year"),
                    "same": {"title": title_key(loser.get("title")) == title_key(winner.get("title")),
                             "author": title_key(loser.get("author")) == title_key(winner.get("author")),
                             "year": str(loser.get("year")) == str(winner.get("year"))},
                    "at": TODAY})
            if winner is r:
                best[k] = r
    out = [best[k] for k in order]
    print("  duplicates merged:", merged, "| records:", len(records), "->", len(out))
    return out


# ---------------------------------------------------------------- merge


def load(path, default):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:  # noqa: BLE001
        return default


def quota_trim(records, quotas):
    """Keep the strongest items per category, by downloads then completeness."""
    by_cat = {}
    for r in records:
        by_cat.setdefault(r["category"], []).append(r)
    kept = []
    for cat, items in by_cat.items():
        items.sort(key=lambda r: (-int(r.get("downloads") or 0),
                                  -int(r.get("pages") or 0),
                                  r["title"]))
        kept.extend(items[: quotas.get(cat, 60)])
    return kept


def main():
    os.makedirs(DATA, exist_ok=True)
    books = load(BOOKS, [])
    # Records the build held back for a missing Arabic title are not published,
    # so they are not in books.json. They are still ours: carry them in, or the
    # source has to return them again before anyone can write their title.
    for _h in load(os.path.join(DATA, "held_records.json"), []) or []:
        if _h.get("id") and _h["id"] not in {b["id"] for b in books}:
            books.append(_h)
    # A record the halal filter has removed is never collected again (27 Dec,
    # the owner's decision): the removal is a decision, not a text match, and a
    # crawl must not be able to reverse it. Dropped here, before any fetch, so
    # it does not even return as metadata.
    _gone = set()
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import halal_filter as _hf
        _gone = _hf.removed_ids()
        if _gone:
            _n0 = len(books)
            books = [b for b in books if b.get("id") not in _gone]
            if _n0 != len(books):
                print("halal removals dropped before collection: %d" % (_n0 - len(books)))
    except Exception as _e:
        print("halal_removed.json not read: %s" % _e)
    by_id = {b["id"]: b for b in books}
    # The ids that were already published BEFORE this run adds anything. Passing
    # set(by_id) instead made every record "known", so a live book could lose a
    # merge to a fresher copy and its page would disappear.
    _published_ids = set(by_id)
    _CANON.clear()
    _CANON.update({b["id"].lower(): b["id"] for b in books})
    cache = {k: prune_meta(v) for k, v in load(CACHE, {}).items()}
    first_run = not books

    print("• archive.org")
    docs = collect_archive(by_id)
    # fetch metadata only for identifiers we do not have yet
    todo = [d for d in docs.values() if canon_id("ia-" + d["identifier"]) not in by_id]
    todo.sort(key=lambda d: (0 if "arabic" in str(d.get("language", "")).lower() else 1,
                             -int(d.get("downloads") or 0)))
    todo = todo[:1600]
    print("  metadata fetches:", len(todo))

    def work(d):
        ident = d["identifier"]
        if ident in cache:
            return ident, cache[ident]
        try:
            meta = ia_meta(ident)
            return ident, prune_meta(meta)
        except Exception:  # noqa: BLE001
            return ident, None

    results = []
    with cf.ThreadPoolExecutor(max_workers=10) as ex:
        for i, (ident, meta) in enumerate(ex.map(work, todo), 1):
            if meta:
                cache[ident] = meta
                results.append((ident, meta))
            if i % 30 == 0:
                print("   …", i, "/", len(todo), flush=True)
                with open(CACHE, "w", encoding="utf-8") as fh:
                    json.dump(cache, fh, ensure_ascii=False)
    print("  metadata ok:", len(results))

    added = 0
    rejected = 0
    for ident, meta in results:
        doc = docs.get(ident)
        if not doc:
            continue
        try:
            rec = build_ia_record(doc, meta)
        except Exception:  # noqa: BLE001
            rec = None
        if rec and rec["id"] not in by_id:
            by_id[rec["id"]] = rec
            added += 1
        elif not rec:
            rejected += 1
        elif rec and rec["id"] in by_id:
            old = by_id[rec["id"]]
            for k in ("downloads", "pages", "cover", "file_url", "rights", "desc"):
                if rec.get(k):
                    old[k] = rec[k]
            old["checked"] = TODAY

    print("  rights gate rejected:", rejected, "of", len(results))
    print("• undocumented Arabic collections")
    undoc = 0
    for rec in collect_undocumented(list(by_id.values())):
        if rec["id"] not in by_id:
            by_id[rec["id"]] = rec
            undoc += 1
    print("  undocumented added:", undoc)

    print("• library of congress (Arabic, public domain)")
    for rec in collect_loc(list(by_id.values())):
        if rec["id"] not in by_id:
            by_id[rec["id"]] = rec
            added += 1

    print("• openstax")
    for rec in collect_openstax():
        if rec["id"] not in by_id:
            by_id[rec["id"]] = rec
            added += 1

    print("• arxiv")
    have_research = sum(1 for r in by_id.values() if r["source"] == "arxiv")
    for rec in (collect_arxiv() if have_research < 30 else []):
        if rec["id"] not in by_id:
            by_id[rec["id"]] = rec
            added += 1

    allrecs = list(by_id.values())
    if _gone:
        # Defence in depth: a source may return a removed id under a variant of
        # its own, and the build drops it too, but the store must not carry it.
        _before_gone = len(allrecs)
        allrecs = [r for r in allrecs if r.get("id") not in _gone]
        if _before_gone != len(allrecs):
            print("halal removals dropped from the store: %d" % (_before_gone - len(allrecs)))
    # drop records whose rights check is missing (defensive)
    allrecs = [r for r in allrecs if r.get("rights") and r.get("file_url")]
    # merges.json is a source, not a log: a record already merged away does not
    # come back on the next collect and get merged a second time. It is only
    # dropped when its winner is still in this run, so a merge whose winner
    # disappeared does not silently lose the book.
    _before = len(allrecs)
    _merges_now = load(_MERGES_PATH, [])
    allrecs = _merge_rules.drop_known_losers(allrecs, _merges_now)
    if _before != len(allrecs):
        print("  already merged into another record, not collected again:", _before - len(allrecs))
        # A record dropped here never reaches dedupe, so dedupe never writes its
        # redirect - and the page would leave the catalogue with a 404. Run 87
        # failed on exactly that: 30 records dropped, no redirects written.
        _wmap = _merge_rules.winners_of(_merges_now)
        _left = {r.get("id") for r in allrecs}
        for _l, _wins in _wmap.items():
            for _w in _wins:
                if _w in _left and _l not in _left:
                    _MERGED_REDIRECTS[_slug(_l)] = _slug(_w)
                    break
    allrecs = dedupe(allrecs, known=_published_ids)
    if _MERGED_REDIRECTS:
        REDIR = os.path.join(ROOT, "data", "url_redirects.json")
        red = load(REDIR, {})
        added_red = 0
        for old, new in _MERGED_REDIRECTS.items():
            if old and new and old != new and old not in red:
                red[old] = new
                added_red += 1
        if added_red:
            json.dump(red, open(REDIR, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
            print("  redirects written for merged pages:", added_red)
        if _MERGE_LOG:
            print("  merges this run: %d" % len(_MERGE_LOG))
            for _m in _MERGE_LOG:
                print("    %s | %s (%s, %s)  <=  %s (%s, %s)"
                      % ("same title+author+year" if all(_m["same"].values()) else "CHECK",
                         (_m["winner_title"] or "")[:40], (_m["winner_author"] or "")[:18],
                         _m["winner_year"], (_m["loser_title"] or "")[:40],
                         (_m["loser_author"] or "")[:18], _m["loser_year"]))
            _mp = os.path.join(ROOT, "data", "merges.json")
            _old = load(_mp, [])
            if isinstance(_old, dict):
                _old = []
            _old.extend(_MERGE_LOG)
            json.dump(_old[-500:], open(_mp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    quotas = {"heritage": 300, "literature": 90, "history": 70, "religion": 110,
              "philosophy": 50, "science": 70, "language": 45, "children": 45,
              "reference": 40, "textbooks": 140, "research": 60, "forms": 30}
    allrecs = quota_trim(allrecs, quotas) if first_run else allrecs
    allrecs.sort(key=lambda r: (-int(r.get("downloads") or 0), r["title"]))
    with open(BOOKS, "w", encoding="utf-8") as fh:
        json.dump(allrecs, fh, ensure_ascii=False, indent=1)
    with open(CACHE, "w", encoding="utf-8") as fh:
        json.dump(cache, fh, ensure_ascii=False)

    # The day's three numbers are written by build.py, not here: only build knows
    # which records survived the hold, and a number that counts records the site
    # never published is an inflated number (26 Dec: 283 collected, 65 published,
    # 218 held). See the day-numbers block in scripts/build.py.
    print("new today (collected): %d" % sum(1 for r in allrecs if r.get("added") == TODAY))

    if first_run:
        added = len(allrecs)
    print("total books:", len(allrecs), "| created this run (before dedupe):", added,
          "| new in the catalogue today:", sum(1 for r in allrecs if r.get("added") == TODAY))


if __name__ == "__main__":
    main()

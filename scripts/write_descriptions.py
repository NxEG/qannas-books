#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Turn text signals into a paragraph per book — original prose, never copied.

Rules this file follows:
  * Nothing is copied from another site. The sentences are built here from what
    the book's own scanned text contains (opening lines, headings, repeated
    words) or from the source record when the text is unreadable.
  * No claim that the book was read, reviewed or rated. The text describes what
    the signals show, nothing more.
  * When the signals are missing or the OCR is unusable, the description says so
    in plain words: «وصف من بيانات المصدر».
  * Each paragraph is assembled from that book's own headings and terms, and the
    similarity gate (scripts/similarity_check.py) rejects anything too close to
    another page.

Usage:
  python3 scripts/write_descriptions.py            # fill every missing description
  python3 scripts/write_descriptions.py --limit 50 # only the next 50
"""
import argparse
import hashlib
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
BOOKS = os.path.join(DATA, "books.json")
SIGNALS = os.path.join(DATA, "desc_signals.json")
OUT = os.path.join(DATA, "descriptions.json")

# -*- coding: utf-8 -*-
import re

LANGS = {"english":"الإنجليزية","arabic":"العربية","urdu":"الأردية","bengali":"البنغالية",
 "hindustani":"الهندستانية","hindi":"الهندية","persian":"الفارسية","turkish":"التركية",
 "french":"الفرنسية","german":"الألمانية","latin":"اللاتينية","spanish":"الإسبانية",
 "italian":"الإيطالية","hebrew":"العبرية","syriac":"السريانية","ottoman":"التركية العثمانية",
 "malay":"الملايوية","dutch":"الهولندية","greek":"اليونانية","russian":"الروسية"}

KINDS = [
 ("dictionar", "قاموس"), ("lexic", "معجم"), ("glossar", "معجم مصطلحات"),
 ("encycloped", "موسوعة"), ("موسوعة", "موسوعة"), ("قاموس", "قاموس"), ("معجم", "معجم"),
 ("ديوان", "ديوان شعر"), ("divan", "ديوان شعر"),
 ("novel", "رواية"), ("رواية", "رواية"), ("قصص", "مجموعة قصص"),
 ("تفسير", "تفسير"), ("tafsir", "تفسير"), ("صحيح", "كتاب حديث"), ("سنن", "كتاب حديث"),
 ("مسند", "مسند حديثي"), ("موطأ", "كتاب حديث"), ("سيرة", "كتاب سيرة"),
 ("تاريخ", "كتاب تاريخ"), ("atlas", "أطلس"), ("أطلس", "أطلس"),
 ("مجلة", "دورية"), ("periodical", "دورية"), ("magazine", "دورية"),
 ("امتحانات", "نماذج امتحانات"), ("مذكرة", "مذكرة دراسية"),
 ("رسالة", "رسالة"), ("متن", "متن"), ("شرح", "شرح"),
 ("مجموع", "مجموع"), ("مكتبة", "مجموعة كتب"), ("سلسلة", "سلسلة"),
]

def kind_of(title, subjects):
    """Kind comes from the title. Subjects are only trusted for dictionaries,
    because a subject list mentioning «تاريخ» does not make a book a history."""
    t = (title or "").lower()
    for key, label in KINDS:
        if key in t:
            return label
    subj = " ".join(subjects or []).lower()
    if re.search(r"dictionar|lexic|glossar|قاموس|معجم", subj):
        return "قاموس"
    return ""

def langs_of(subjects, title):
    blob = " ".join(subjects or []).lower() + " " + (title or "").lower()
    found = []
    for en, ar in LANGS.items():
        if en in blob and ar not in found:
            found.append(ar)
    return found

def era_of(year):
    if not year:
        return ""
    try:
        y = int(year)
    except Exception:
        return ""
    if y < 1800: return "من مطبوعات ما قبل القرن التاسع عشر"
    if y < 1900: return "من مطبوعات القرن التاسع عشر"
    if y < 1950: return "من مطبوعات النصف الأول من القرن العشرين"
    if y < 2000: return "من مطبوعات القرن العشرين"
    return "من إصدارات ما بعد سنة ٢٠٠٠"

def ar_topics(subjects, limit=4, title=""):
    """Only Arabic subject terms: an English subject inside an Arabic sentence reads broken."""
    out = []
    for s in subjects or []:
        s = (s or "").strip()
        if not s or not re.search(r"[\u0600-\u06FF]", s):
            continue
        s = re.sub(r"[*|]+", " ", s)
        if re.search(r"\.(com|net|org|info)\b|www\.|https?://", s, re.I):
            continue
        s = re.split(r"[;,/]", s)[0].strip()
        tt = re.sub(r"[^\u0600-\u06FF ]", "", (title or "")).strip()
        if len(s) > 3 and s not in out and s not in tt and tt not in s:
            out.append(s)
    return out[:limit]

CAT_NOUN = {
    "heritage": "في التراث العربي", "literature": "في الأدب", "history": "في التاريخ والجغرافيا",
    "religion": "في الدراسات الإسلامية", "philosophy": "في الفلسفة", "science": "في العلوم والطب",
    "language": "في اللغة والنحو", "children": "للناشئة", "reference": "من المراجع",
    "textbooks": "من الكتب الدراسية", "research": "من الأبحاث", "forms": "من النماذج والعقود",
}
OPENERS = ["يبدأ الكتاب بـ", "يفتتح المؤلف كتابه بـ", "أول ما يواجه القارئ في الكتاب:",
           "يستهل الكتاب بالحديث عن", "تقع في صدر الكتاب عبارة:"]
MIDDLES = ["ثم ينتقل إلى", "ويعرض بعد ذلك", "ويخصّص فصولًا لـ", "ويتناول في أقسامه",
           "ثم يتناول بالتفصيل", "ويمضي في معالجة"]
CLOSERS = ["والكتاب مرتب في {n} أبواب ظاهرة في نصه.", "ويظهر في نصه {n} عنوانًا داخليًا.",
           "وجاءت مادته موزعة على {n} عنوانًا.", "وتتوزع مادته على {n} بابًا وفصلًا."]


def pick(options, seed):
    return options[seed % len(options)]


def ar_list(items, max_n=4):
    items = [i for i in items if i][:max_n]
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return "، ".join(items[:-1]) + " و" + items[-1]


def _clauses(book, sig):
    """Everything a description may say, each item a fact from the record or the book's text."""
    title = (book.get("title") or "").strip()
    subjects = book.get("subjects") or []
    kind = kind_of(title, subjects)
    langs = langs_of(subjects, title)
    era = era_of(book.get("year"))
    topics = ar_topics(subjects, 4, title)
    pages = book.get("pages")
    author = (book.get("author") or "").strip()
    year = book.get("year")
    publisher = (book.get("publisher") or "").strip()
    if re.search(r"\.(com|net|org|info)\b|www\.|https?://", publisher, re.I):
        publisher = ""
    latin_title = bool(re.match(r"^[A-Za-z]", title))
    return dict(title=title, kind=kind, langs=langs, era=era, topics=topics, pages=pages,
                cat=(book.get("cat_label") or ""),
                author=author, year=year, publisher=publisher, latin=latin_title,
                heads=[h for h in (sig or {}).get("headings") or [] if h],
                open=(sig or {}).get("open") or "",
                book_topics=[t for t in (sig or {}).get("topics") or [] if t][:6])


def _profile(book, c):
    """What kind of record is this? The profile picks the opening sentence."""
    t = (c["title"] or "")
    tl = t.lower()
    if c["kind"] in ("قاموس", "معجم", "معجم مصطلحات") or re.search(r"dictionar|lexic|glossar", " ".join(book.get("subjects") or []).lower()):
        return "dictionary"
    if re.search(r"مجلة|دورية|عدد|issue|vol\.|volume|journal", tl):
        return "periodical"
    if re.search(r"أجزاء|جزء|volumes|complete set|مجلدات", tl) or (book.get("volume") or ""):
        return "multivolume"
    if re.search(r"امتحانات|الصف|المرحلة|وزاري|منهج|ملخص|مذكرة", tl):
        return "school"
    if re.search(r"مجموع|مكتبة|سلسلة|مجموعة|collection|library", tl):
        return "compilation"
    if re.search(r"تفسير|tafsir", tl):
        return "tafsir"
    if re.search(r"ديوان|شعر|poetry|divan", tl):
        return "poetry"
    if re.search(r"رواية|novel|روايات", tl):
        return "fiction"
    if c["kind"]:
        return "typed"
    return "plain"


def describe(book, sig):
    """One paragraph, built only from facts the record or the book's text gives."""
    seed = int(hashlib.md5(book["id"].encode()).hexdigest()[:6], 16)
    c = _clauses(book, sig)
    t, kind, langs, era = c["title"], c["kind"], c["langs"], c["era"]
    topics, pages, author, year, pub = c["topics"], c["pages"], c["author"], c["year"], c["publisher"]
    if author and (re.search(r"\bPDF\b", author, re.I)
                   or author.strip() == t.strip()
                   or (t and author.strip()[:18] == t.strip()[:18])):
        author = ""
    arabic_author = bool(author and re.search(r"[\u0600-\u06FF]", author))
    prof = _profile(book, c)

    def named():
        return ("«%s»" % t) if c["latin"] else t

    title_is_junk = bool(t) and len(re.findall(r"[\u0600-\u06FF]", t)) < 0.4 * len(t)

    def who():
        return ("لـ%s" % author) if arabic_author else ""

    def when():
        return ("سنة %s" % year) if year else (era or "")

    def size():
        return ("في %s صفحة" % pages) if pages else ""

    def about():
        return ("في %s" % "، ".join(topics[:3])) if topics else ""

    # 1) dictionaries: lead with the languages
    if prof == "dictionary":
        head = "قاموس" if len(langs) <= 1 else "قاموس متعدد اللغات"
        if langs:
            head += " (%s)" % " و".join(langs[:4])
        elif topics:
            head += " %s" % about()
        bits = [head + ((": " + named()) if named() else "")]
        tail = [x for x in (who(), when(), size()) if x]
        if tail:
            bits[0] += "، " + "، ".join(tail)
        if topics and langs:
            bits.append("مادته %s." % about().replace("في ", "", 1))
        return ". ".join(bits).strip() + "."

    # 2) periodicals: lead with the serial nature
    if prof == "periodical":
        bits = ["عدد من %s" % named()]
        tail = [x for x in (when(), size(), ("عن %s" % pub) if pub else "") if x]
        if tail:
            bits[0] += "، " + "، ".join(tail)
        if topics:
            bits.append("موضوع العدد في السجل: %s." % "، ".join(topics[:3]))
        return ". ".join(bits) + "."

    # 3) multi-volume sets: lead with the volumes
    if prof == "multivolume":
        bits = ["%s في عدة مجلدات" % named()]
        tail = [x for x in (who(), when()) if x]
        if tail:
            bits[0] += "، " + "، ".join(tail)
        if topics:
            bits.append("يتناول %s." % "، ".join(topics[:3]))
        return ". ".join(bits) + "."

    # 4) school material: lead with the stage/subject
    if prof == "school":
        bits = ["مادة دراسية: %s" % named()]
        tail = [x for x in (about(), when(), size()) if x]
        if tail:
            bits[0] += "، " + "، ".join(tail)
        return bits[0] + "."

    # 5) compilations: say what is gathered
    if prof == "compilation":
        bits = ["ملف يجمع عددًا من الكتب والرسائل تحت عنوان %s" % named()]
        tail = [x for x in (about(), who(), when()) if x]
        if tail:
            bits[0] += "، " + "، ".join(tail)
        return bits[0] + "."

    # 6) books whose own text we could read
    if c["heads"] or c["book_topics"]:
        bits = []
        lead = named() + ((" — %s" % kind) if kind else "")
        if arabic_author:
            lead += "، لـ%s" % author
        if era:
            lead += "، %s" % era
        bits.append(lead)

        good_topics = [t for t in c["book_topics"]
                       if not _rubble(t) and t not in TOPIC_STOP][:5]
        if good_topics:
            bits.append("ومن موضوعاته %s" % "، ".join(good_topics))
        good_heads = [h for h in c["heads"] if not _rubble(h)][:3]
        if good_heads:
            bits.append("ومن عناوينه %s" % "، ".join(good_heads))
        return ". ".join(bits) + "."

    # 7) typed works (tafsir, poetry, fiction, history...) — vary by seed
    if prof in ("tafsir", "poetry", "fiction", "typed"):
        variants = []
        if kind:
            variants.append("%s: %s%s%s" % (kind, named(),
                            ("، " + who()) if who() else "", ("، " + when()) if when() else ""))
            variants.append("%s%s%s" % (named(), ("، " + who()) if who() else "",
                            ((" — %s" % kind) if True else "")))
        if topics:
            variants.append("%s %s" % (named(), about()))
        if variants:
            return variants[seed % len(variants)].strip() + "."

    # 8) last resort: the source record's own description, if it has one
    src_desc = (book.get("desc") or "").strip()
    if len(src_desc) > 60 and not src_desc.startswith("وصف من بيانات المصدر"):
        first = re.split(r"(?<=[.؟!])\s", src_desc)[0][:180]
        tail = [x for x in (size(), when()) if x and x not in first]
        return first + ((" — " + "، ".join(tail)) if tail else "")

    facts = [x for x in (about(), size(), when(), ("عن %s" % pub) if pub else "") if x]
    uniq = []
    for f in facts:
        if f not in uniq:
            uniq.append(f)
    facts = uniq
    if facts:
        facts = facts[seed % len(facts):] + facts[:seed % len(facts)]
        return "%s — %s." % (named(), "، ".join(facts))
    # Nothing beyond the title? Say where the book sits, in one short line.
    cat = c.get("cat") or ""
    if cat:
        lines = [
            "%s — من كتب %s." % (named(), cat),
            "كتاب في %s: %s." % (cat, named()),
            "%s، ويأتي في قسم %s." % (named(), cat),
            "من قسم %s: %s." % (cat, named()),
            "%s ضمن كتب %s." % (named(), cat),
        ]
        return lines[seed % len(lines)]
    return "%s." % named()


OCR_BAD = 0.30
TOPIC_STOP = {"الله", "ومن", "من", "عن", "عنهم", "الى", "إلى", "ولا", "ايه", "أنا",
              "هو", "هي", "ما", "لا", "في", "على", "قد", "كل", "قال", "تعالى",
              "رضي", "عليه", "وسلم", "الذي", "التي", "هذا", "هذه", "بين", "بعد"}


def _rubble(s):
    """A word the rest of the library never uses means the scan failed there."""
    try:
        import ocr_quality
        return ocr_quality.bad_ratio(s) > 0.34
    except Exception:
        return False


def _load_ocr():
    try:
        return json.load(open(os.path.join(DATA, "ocr_quality.json"), encoding="utf-8"))
    except Exception:
        return {}


OCR = _load_ocr()


def _ocr_dead(bid, sig=None):
    """True when the stored verdict says this book's scan is too broken to quote.

    The stored verdict is the share of ARABIC tokens the Arabic lexicon does not
    know (ocr_quality.bad_ratio). For a book that is not in Arabic that share is
    1.0 by construction - every English word is unknown to an Arabic lexicon -
    so the measure said "OCR dead" about 1,508 perfectly readable English,
    German, Italian, Latin and Dutch books. It is only allowed to speak about
    Arabic text (27 Dec).
    """
    if sig is not None and (sig.get("arabic_ratio") or 0) < 0.5:
        return False
    r = OCR.get(bid)
    return r is not None and r >= OCR_BAD


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--include-foreign", action="store_true",
                    help="also describe non-Arabic books (their descriptions repeat the title today)")
    ap.add_argument("--text-only", action="store_true",
                    help="only describe a book from its own readable text; a book without readable "
                         "text gets no description at all rather than prose built from its record fields")
    ap.add_argument("--curated-only", action="store_true",
                    help="publish only the hand-written descriptions; the generated ones stay off the site")
    args = ap.parse_args()

    books = json.load(open(BOOKS, encoding="utf-8"))
    CUR = os.path.join(DATA, "curated_descriptions.json")
    curated = json.load(open(CUR, encoding="utf-8")) if os.path.exists(CUR) else {}
    sigs = json.load(open(SIGNALS, encoding="utf-8")) if os.path.exists(SIGNALS) else {}
    out = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {}
    if args.curated_only:
        # A curated entry may be a plain string (hand-written) or an object that
        # says where it came from: {"text": ..., "source": "book text"} is a
        # description written from the book's own text, and the page labels it
        # "وصف من نص الكتاب" so the reader knows what they are reading.
        out = {k: ({"text": v, "grounded": True, "source": "curated"} if isinstance(v, str)
                   else {"text": (v or {}).get("text") or "",
                         "grounded": True,
                         "source": (v or {}).get("source") or "curated"})
               for k, v in curated.items()}
        json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
        print("descriptions published (curated only): %d" % len(out))
        return
    todo = [b for b in books if b["id"] not in out]
    # Arabic only, for now, and not because of the language: the generator reads
    # topics and headings out of the book's own text, and for a non-Arabic book
    # all it can produce is the title again plus "from the nineteenth century".
    # 30 sampled descriptions of that kind described nothing (27 Dec), so those
    # pages say "no description" instead of filling the space with the title.
    if not args.include_foreign:
        todo = [b for b in todo if b.get("language") == "ar"]
    todo.sort(key=lambda b: -int(b.get("downloads") or 0))
    if args.limit:
        todo = todo[: args.limit]
    made = grounded = 0
    for b in todo:
        if b["id"] in curated:
            out[b["id"]] = {"text": curated[b["id"]], "grounded": True, "source": "curated"}
            made += 1
            grounded += 1
            continue
        sig = sigs.get(b["id"])
        if sig and _ocr_dead(b["id"], sig):
            sig = None          # the scan is rubble: say only what the record says
        if sig and sig.get("ok"):
            sig = dict(sig)
            sig["open"] = (sig.get("head") or "")[:120]
        if args.text_only and not (sig and sig.get("ok")):
            continue
        text = describe(b, sig)
        # A description built from a French or German book is written in Arabic
        # for an Arabic site, but the reader is told where it came from: a
        # description that hides its own source is a quiet guess.
        _lang = (b.get("language") or "")
        if _lang and _lang != "ar":
            # A description for a non-Arabic book that only repeats its title and
            # adds "from the nineteenth century" describes nothing: 20 of 30
            # sampled said exactly that (27 Dec). It may stay only if it carries
            # something the book's own text produced - one of its topics.
            # Topics that are already in the title prove nothing: a book called
            # "A treatise on the law of evidence" repeats its own title. What
            # counts is a term the TEXT produced and the title did not.
            _ttl = (b.get("title") or "").lower()
            _topics = [t for t in ((sig or {}).get("topics") or [])
                       if t and len(t) > 3 and t.lower() not in _ttl][:8]
            if not any(t.lower() in text.lower() for t in _topics):
                continue
        if _lang and _lang != "ar" and (sig and sig.get("ok")):
            text = "%s الكتاب بـ%s، والوصف ملخّص من نصه." % (text, b.get("language_label") or _lang)
        out[b["id"]] = {"text": text, "grounded": bool(sig and sig.get("ok")),
                        "source": "book text" if (sig and sig.get("ok")) else "source record"}
        made += 1
        if sig and sig.get("ok"):
            grounded += 1
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
    print("descriptions written: %d (from the book's own text: %d, from the source record: %d)"
          % (made, grounded, made - grounded))
    print("total descriptions: %d of %d books" % (len(out), len(books)))


if __name__ == "__main__":
    main()

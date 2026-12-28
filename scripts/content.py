#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build a real page of content for every book from facts we actually hold.

Nothing here is invented. Every sentence is built from one of:
  * the record itself  (title, author, year, publisher, pages, subjects, language)
  * the book's own scanned text (headings, repeated terms, opening lines)
  * the category the book was classified into

When a fact is missing the sentence is not written at all — no placeholder, no
"no description available". Sections are ordered and worded differently per book
so that thousands of pages do not read as one template.
"""
import hashlib
import json
import os
import re
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from values import clean_val, split_authors, ar_num  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

CAT_AREA = {
    "heritage": "التراث العربي والإسلامي", "literature": "الأدب والشعر",
    "history": "التاريخ والجغرافيا", "religion": "الدراسات الإسلامية",
    "philosophy": "الفلسفة وعلم النفس", "science": "العلوم والطب",
    "language": "اللغة العربية والنحو", "children": "كتب الأطفال والناشئة",
    "reference": "المراجع والموسوعات", "textbooks": "الكتب الدراسية",
    "research": "الأبحاث والدراسات", "forms": "النماذج والعقود",
}
CAT_READER = {
    "heritage": "لمن يقرأ في التراث: الباحث، وطالب العلم، والقارئ المهتم بأصول الفكر العربي",
    "literature": "لمن يقرأ الأدب للاستمتاع والدراسة: القارئ العادي، وطالب الأدب، والباحث في النصوص",
    "history": "لمن يقرأ التاريخ: الطالب، والباحث، ومن يريد فهم سياق حدث أو فترة",
    "religion": "لمن يقرأ في الدراسات الإسلامية: طالب العلم، والإمام والخطيب، والقارئ المستزيد",
    "philosophy": "لمن يقرأ في الفلسفة وعلم النفس: الطالب، والباحث، والقارئ المهتم بالأسئلة النظرية",
    "science": "لمن يقرأ في العلوم والطب: الطالب، والممارس، والقارئ الذي يريد مرجعًا مبسّطًا",
    "language": "لمن يقرأ في اللغة: طالب النحو، ومعلّم العربية، والباحث في المعاجم",
    "children": "لمن يقرأ مع الأطفال: الوالد، والمعلّم، والمكتبة المدرسية",
    "reference": "لمن يحتاج مرجعًا سريعًا: الباحث، والصحفي، والطالب",
    "textbooks": "لمن يدرس المادة أو يدرّسها: الطالب والمعلّم",
    "research": "لمن يقرأ الأبحاث: الباحث وطالب الدراسات العليا",
    "forms": "لمن يحتاج نماذج عملية في عمله: الموظف، والمحامي، وصاحب العمل",
}
KIND_RULES = [
    (r"dictionar|lexic|glossar|قاموس|معجم", "معجم"),
    (r"encycloped|موسوعة", "موسوعة"),
    (r"ديوان|divan", "ديوان شعر"),
    (r"رواية|novel", "رواية"),
    (r"قصص|حكايات", "مجموعة قصص"),
    (r"تفسير|tafsir", "تفسير"),
    (r"صحيح|سنن|مسند|موطأ|حديث", "كتاب حديث"),
    (r"سيرة|siyar|سير أعلام", "كتاب تراجم"),
    (r"تاريخ|chronicle", "كتاب تاريخ"),
    (r"أطلس|atlas", "أطلس"),
    (r"مجلة|دورية|periodical|journal", "دورية"),
    (r"امتحانات|الصف|المنهج|مذكرة|ملخص", "مادة دراسية"),
    (r"رسائل ماجستير|أطروحة|thesis", "رسائل علمية"),
    (r"مجموع|مكتبة|سلسلة|مجموعة", "مجموعة كتب"),
    (r"شرح|حاشية", "شرح"),
    (r"متن", "متن"),
]
AR_MONTH = None
CENTURY = [(1800, "ما قبل القرن التاسع عشر"), (1900, "القرن التاسع عشر"),
           (1950, "النصف الأول من القرن العشرين"), (2000, "القرن العشرين"),
           (2100, "القرن الحادي والعشرين")]



EN_AR = {
 "a":"", "an":"", "the":"", "of":"", "modern physics":"الفيزياء الحديثة", "quantum":"الكم", "and":"و", "or":"أو", "in":"في", "on":"عن", "to":"إلى",
 "for":"لـ", "with":"مع", "from":"من", "by":"بقلم", "at":"في", "as":"كـ", "its":"",
 "history":"تاريخ", "historical":"تاريخي", "dictionary":"قاموس", "dictionaries":"قواميس",
 "grammar":"نحو", "lexicon":"معجم", "vocabulary":"مفردات", "language":"لغة", "languages":"لغات",
 "war":"حرب", "wars":"حروب", "peace":"سلام", "life":"حياة", "letters":"رسائل", "letter":"رسالة",
 "poems":"قصائد", "poetry":"شعر", "poet":"شاعر", "novel":"رواية", "stories":"قصص", "story":"قصة",
 "tales":"حكايات", "church":"كنيسة", "christian":"مسيحي", "religion":"دين", "religious":"ديني",
 "islam":"الإسلام", "islamic":"إسلامي", "arabic":"عربي", "arab":"عربي", "egypt":"مصر",
 "egyptian":"مصري", "syria":"سوريا", "india":"الهند", "africa":"أفريقيا", "europe":"أوروبا",
 "england":"إنجلترا", "english":"إنجليزي", "french":"فرنسي", "german":"ألماني", "latin":"لاتيني",
 "persian":"فارسي", "turkish":"تركي", "urdu":"أردي", "bengali":"بنغالي", "hindustani":"هندستاني",
 "law":"قانون", "laws":"قوانين", "legal":"قانوني", "medicine":"طب", "medical":"طبي",
 "science":"علم", "sciences":"علوم", "scientific":"علمي", "philosophy":"فلسفة", "philosophical":"فلسفي",
 "travels":"رحلات", "travel":"رحلة", "voyage":"رحلة", "geography":"جغرافيا", "atlas":"أطلس",
 "memoir":"مذكرات", "memoirs":"مذكرات", "biography":"سيرة", "biographical":"ترجموي",
 "essays":"مقالات", "essay":"مقال", "lectures":"محاضرات", "lecture":"محاضرة",
 "report":"تقرير", "reports":"تقارير", "annual":"سنوي", "yearbook":"حولية", "almanac":"تقويم",
 "directory":"دليل", "guide":"دليل", "handbook":"كتيب", "manual":"دليل عملي",
 "study":"دراسة", "studies":"دراسات", "research":"بحث", "notes":"ملاحظات", "note":"ملاحظة",
 "introduction":"مقدمة", "sketch":"لمحة", "sketches":"لمحات", "account":"سرد", "view":"نظرة",
 "ancient":"قديم", "modern":"حديث", "new":"جديد", "complete":"كامل", "collected":"مجموع",
 "works":"أعمال", "selected":"مختارة", "miscellaneous":"منوعة", "miscellany":"منوعات",
 "volume":"مجلد", "vol":"مجلد", "part":"جزء", "series":"سلسلة", "edition":"طبعة",
 "first":"الأول", "second":"الثاني", "third":"الثالث", "fourth":"الرابع", "fifth":"الخامس",
 "great":"الكبير", "little":"الصغير", "short":"قصير", "brief":"موجز", "general":"عام",
 "principles":"مبادئ", "elements":"عناصر", "outlines":"خطوط", "rudiments":"أساسيات",
 "questions":"مسائل", "answer":"جواب", "answers":"أجوبة", "key":"مفتاح", "text":"نص",
 "book":"كتاب", "books":"كتب", "treatise":"رسالة", "commentary":"شرح", "translation":"ترجمة",
 "translated":"مترجم", "selections":"مختارات", "anthology":"مختارات", "reader":"قارئ",
 "school":"مدرسة", "schools":"مدارس", "children":"أطفال", "juvenile":"للناشئة",
 "women":"نساء", "woman":"امرأة", "man":"رجل", "men":"رجال", "people":"شعوب", "nation":"أمة",
 "king":"ملك", "kings":"ملوك", "queen":"ملكة", "emperor":"إمبراطور", "sultan":"سلطان",
 "caliph":"خليفة", "prophet":"نبي", "saint":"ولي", "saints":"أولياء",
 "city":"مدينة", "cities":"مدن", "country":"بلد", "countries":"بلدان", "island":"جزيرة",
 "mountain":"جبل", "river":"نهر", "sea":"بحر", "desert":"صحراء", "map":"خريطة", "maps":"خرائط",
 "year":"سنة", "years":"سنوات", "century":"قرن", "centuries":"قرون", "period":"فترة",
 "history of":"تاريخ", "origin":"أصل", "origins":"أصول", "development":"تطور", "progress":"تقدم",
 "state":"دولة", "empire":"إمبراطورية", "government":"حكومة", "politics":"سياسة", "political":"سياسي",
 "economy":"اقتصاد", "trade":"تجارة", "commerce":"تجارة", "industry":"صناعة", "agriculture":"زراعة",
 "education":"تعليم", "schoolbook":"كتاب مدرسي", "primer":"مبادئ", "reading":"قراءة",
 "sermons":"خطب", "sermon":"خطبة", "prayer":"صلاة", "prayers":"صلوات", "hymns":"تراتيل",
 "quran":"القرآن", "koran":"القرآن", "hadith":"حديث", "fiqh":"فقه", "sufi":"صوفي", "sufism":"تصوف",
 "mysticism":"تصوف", "theology":"عقيدة", "ethics":"أخلاق", "logic":"منطق", "rhetoric":"بلاغة",
 "mathematics":"رياضيات", "astronomy":"فلك", "physics":"فيزياء", "chemistry":"كيمياء",
 "biology":"أحياء", "botany":"نبات", "zoology":"حيوان", "geology":"جيولوجيا", "anatomy":"تشريح",
 "surgery":"جراحة", "diseases":"أمراض", "disease":"مرض", "health":"صحة", "hygiene":"صحة",
 "catalogue":"فهرس", "catalog":"فهرس", "index":"كشاف", "bibliography":"ببليوغرافيا",
 "encyclopedia":"موسوعة", "cyclopaedia":"موسوعة", "journal":"دورية", "magazine":"مجلة",
 "review":"مراجعة", "proceedings":"وقائع", "transactions":"وقائع", "bulletin":"نشرة",
 "society":"جمعية", "institute":"معهد", "museum":"متحف", "library":"مكتبة", "archive":"أرشيف",
 "catalogue of":"فهرس", "list":"قائمة", "collection":"مجموعة", "miscellanea":"منوعات",
 "arabian":"عربي", "nights":"ليال", "fables":"خرافات", "fairy":"خرافية",
 "grammar of":"نحو", "elements of":"عناصر", "principles of":"مبادئ", "history":"تاريخ",
}
STOP = set("a an the of and or in on to for with from by at as its".split())


def translate_title(title):
    """A literal Arabic rendering of an English title, only when every content word is known."""
    words = re.findall(r"[A-Za-z']+", title or "")
    if not words:
        return ""
    out, unknown = [], 0
    for w in words:
        lw = w.lower()
        if lw in STOP:
            continue
        ar = EN_AR.get(lw)
        if ar is None:
            unknown += 1
            out.append(w)
        elif ar:
            out.append(ar)
    if unknown:
        return ""
    ADJ = {"فلسفي","تاريخي","إسلامي","مصري","عربي","علمي","ديني","سياسي","قانوني","طبي",
           "إنجليزي","هندستاني","فارسي","تركي","أردي","بنغالي","لاتيني","فرنسي","ألماني",
           "قديم","حديث","جديد","عام","كامل","كبير","صغير","قصير","سنوي","مختارة","مترجم",
           "مسيحي","صوفي","ديني","جغرافي","رياضي"}
    if len(out) == 2 and out[0] in ADJ and out[1] not in ADJ:
        out = [out[1], out[0] + "ة"]
    phrase = " ".join(out).strip()
    if not phrase or len(phrase.split()) > 6:
        return ""
    return ("ترجمة العنوان: " + phrase) if phrase else ""



PHYS = {"mechanics":"الميكانيكا","sound":"الصوت","oscillations":"الاهتزازات","waves":"الأمواج",
 "thermodynamics":"الديناميكا الحرارية","electricity":"الكهرباء","magnetism":"المغناطيسية",
 "optics":"البصريات","quantum mechanics":"ميكانيكا الكم","relativity":"النسبية",
 "modern physics":"الفيزياء الحديثة", "quantum":"الكم", "and":"و","electricity and magnetism":"الكهرباء والمغناطيسية"}

def _volume_marker(rec):
    """Which volume and issue is this? Read from the title or the source id.

    Two issues of one periodical share every other fact, so the page has to say
    which issue it is or the two pages read as one.
    """
    t = (rec.get("title") or "") + " " + (rec.get("src_id") or "")
    parts = []
    m = re.search(r"(?:المجلد|الجزء)\s*(الأول|الثاني|الثالث|الرابع|الخامس|السادس|"
                  r"السابع|الثامن|التاسع|العاشر|١|٢|٣|٤|٥|٦|٧|٨|٩|\d{1,2})", t)
    if m:
        parts.append("المجلد %s" % m.group(1))
    else:
        m = re.search(r"(?:^|[^A-Za-z])(?:vol\.?|volume|v)\s*[_ ]?(\d{1,3})(?![0-9])", t, re.I)
        if m:
            parts.append("المجلد %s" % m.group(1))
    m = re.search(r"(?:^|[^A-Za-z])(?:issue|no\.?|number)\s*[_ ]?(\d{1,3})(?![0-9])", t, re.I)
    if m:
        parts.append("العدد %s" % m.group(1))
    return "، ".join(parts)


def volume_line(rec):
    """The record's own source text names what this volume covers; quote that, translated."""
    d = rec.get("desc") or ""
    t = rec.get("title") or ""
    tv = re.search(r"Volume\s+(\d)", t)
    if not tv:
        return ""
    vol = tv.group(1)
    m = re.search(r"Volume\s+" + vol + r"\s+covers\s+([^.]{3,160})", d)
    if not m:
        return ""
    topics = []
    for part in re.split(r",\s*and\s+|,\s*|\s+and\s+", m.group(1)):
        part = part.strip().strip(".")
        if not part:
            continue
        ar = PHYS.get(part.lower())
        topics.append(ar if ar else "")
    topics = [x for x in topics if x]
    if len(topics) < 2:
        return ""
    return "والمجلد %s من هذه السلسلة يغطي %s، بحسب وصف الناشر نفسه." % (vol, "، ".join(topics))

def kind_of(title, subjects):
    blob = (title or "").lower()
    for pat, label in KIND_RULES:
        if re.search(pat, blob, re.I):
            return label
    subj = " ".join(subjects or []).lower()
    if re.search(r"dictionar|lexic|قاموس|معجم", subj):
        return "معجم"
    return ""


def year_phrase(year):
    """A year from the record, labelled honestly: early years are Hijri."""
    try:
        y = int(year)
    except Exception:
        return ""
    if y < 1500:
        ce = int(round(y * 0.970224 + 621.5774))
        return "سنة %s هجرية (نحو %s ميلادية)" % (ar_num(y), ar_num(ce))
    return "سنة %s" % ar_num(y)


def century_of(year):
    try:
        y = int(year)
    except Exception:
        return ""
    for edge, label in CENTURY:
        if y < edge:
            return label
    return ""


def ar_topics(subjects, title="", limit=5):
    out = []
    title_clean = re.sub(r"[^\u0600-\u06FF ]", "", title or "").strip()
    for s in subjects or []:
        s = re.sub(r"[*|]+", " ", str(s or "")).strip()
        s = re.split(r"[;,/]", s)[0].strip()
        if re.search(r"\.(com|net|org)\b|www\.", s, re.I):
            continue
        if len(s) < 4 or s in out:
            continue
        if title_clean and (s in title_clean or title_clean in s):
            continue
        if not re.search(r"[\u0600-\u06FF]", s):
            continue
        out.append(s)
    return out[:limit]


def arabic_name(author):
    a = (author or "").strip()
    if not a or not re.search(r"[\u0600-\u06FF]", a):
        return ""
    a = re.sub(r"\s+", " ", a)
    return a[:70]


SIGS = {}
try:
    SIGS = json.load(open(os.path.join(DATA, "desc_signals.json"), encoding="utf-8"))
except Exception:
    SIGS = {}

TEXT_FLOOR = 2000      # characters of real book text needed to describe the book itself
DISCLOSURE = ("نصّ الكتاب مش متاح للقراءة الآلية — البيانات هنا من سجل المصدر، "
              "والتحميل من صفحته.")


def text_class(book):
    """What the page can honestly say: real text, thin text, a broken scan, or none."""
    sig = SIGS.get(book.get("id"))
    if not sig:
        return "none"
    if not sig.get("ok"):
        return "bad"
    return "text" if (sig.get("chars") or 0) >= TEXT_FLOOR else "thin"


_TITLES = None


def _hand_titles():
    """The hand-written Arabic titles, loaded once."""
    global _TITLES
    if _TITLES is None:
        try:
            _TITLES = json.load(open(os.path.join(DATA, "title_ar.json"), encoding="utf-8"))
        except Exception:
            _TITLES = {}
    return _TITLES


def sentences(book, sig, seed):
    """Return the page sections for one book."""
    t = (book.get("title") or "").strip()
    # A corrected title (data/title_fix.json) is the book's name everywhere it is
    # spoken, including the FAQ question. The record's own title stays visible on
    # the page as a note, so the correction is never silent.
    try:
        _fx = (json.load(open(os.path.join(ROOT, "data", "title_fix.json"),
                              encoding="utf-8")).get(book.get("id")) or {})
        if (_fx.get("title") or "").strip():
            t = _fx["title"].strip()
    except Exception:
        pass
    subjects = book.get("subjects") or []
    kind = kind_of(t, subjects)
    topics = ar_topics(subjects, t)
    author = arabic_name(book.get("author"))
    year = book.get("year")
    cent = century_of(year)
    pages = book.get("pages")
    pub = (book.get("publisher") or "").strip()
    if re.search(r"\.(com|net|org)\b|www\.", pub, re.I):
        pub = ""
    area = CAT_AREA.get(book.get("category"), "المعرفة")
    src = book.get("source_label") or "المصدر"
    sec = {}

    # ---- عن الكتاب -------------------------------------------------------
    # A Latin record is named by its Arabic title when we have a real translation;
    # otherwise the source title stays as it is (never a made-up Arabic line).
    ttl = "«%s»" % t
    if re.search(r"[A-Za-z]", t):
        # Hand-written titles only. A machine transliteration is Arabic letters
        # with no meaning behind them, and a reader takes it for the book's name.
        _ar = _hand_titles().get(book.get("id"))
        if _ar:
            ttl = "«%s»" % _ar
    subj_phrase = (" في %s" % "، ".join(topics[:3])) if topics else ""
    kind_phrase = (" — %s" % kind) if kind else ""
    when = year_phrase(year) if year else ""
    auth = author
    variants = []
    if auth and topics:
        variants.append("كتاب %s%s%s للمؤلف %s.%s" % (ttl, kind_phrase, subj_phrase, auth,
                        (" " + when + ".") if when else ""))
    if topics:
        variants.append("%s%s: هذا ما يدور عليه كتاب %s%s.%s"
                        % ("، ".join(topics[:2]).capitalize(), "", ttl, kind_phrase,
                           (" " + when + ".") if when else ""))
    if auth:
        variants.append("من مؤلفات %s يأتي كتاب %s%s%s.%s"
                        % (auth, ttl, kind_phrase, subj_phrase, (" " + when + ".") if when else ""))
    if when:
        variants.append("%s، صدر كتاب %s%s%s.%s"
                        % (when.capitalize(), ttl, kind_phrase, subj_phrase,
                           (" للمؤلف " + auth + ".") if auth else ""))
        variants.append("يعود كتاب %s%s%s إلى %s.%s"
                        % (ttl, kind_phrase, subj_phrase, when,
                           (" المؤلف: %s." % auth) if auth else ""))
        variants.append("من إصدارات %s: كتاب %s%s%s.%s"
                        % (when, ttl, kind_phrase, subj_phrase,
                           (" المؤلف: %s." % auth) if auth else ""))
    if topics:
        variants.append("يقع كتاب %s%s في %s.%s%s"
                        % (ttl, kind_phrase, "، ".join(topics[:3]),
                           (" المؤلف: %s." % auth) if auth else "",
                           (" " + when + ".") if when else ""))
    variants.append("كتاب %s%s%s.%s%s" % (ttl, kind_phrase, subj_phrase,
                    (" المؤلف: %s." % auth) if auth else "",
                    (" " + when + ".") if when else ""))
    pick = (seed + int(hashlib.md5((t or "").encode()).hexdigest()[:4], 16)) % len(variants)
    lead = variants[pick]
    if not (topics or auth or year or pages):
        bare = [
            "«%s»: كتاب من قسم %s، ونسخته منشورة على %s." % (t, area, src),
            "تحت عنوان «%s» يقع هذا الكتاب في قسم %s، والمتاح منه نسخة على %s." % (t, area, src),
            "هذا الكتاب معروف في الفهرس بعنوان «%s»، ومصنّف في %s، والنسخة منه على %s." % (t, area, src),
            "من قسم %s: «%s»، والنسخة المتاحة منشورة على %s." % (area, t, src),
            "«%s» كتاب مصنّف في %s، تجده كاملًا على %s." % (t, area, src),
            "يُعرف هذا الكتاب بعنوان «%s»، ويأتي في قسم %s، ونسخته على %s." % (t, area, src),
        ]
        lead = bare[seed % len(bare)]
    bits = [lead]
    vetted = [h for h in (TOC_ALL.get(book["id"]) or []) if h][:3]
    if len(vetted) >= 3:
        bits.append("ومن أبوابه: %s." % "، ".join(vetted))
    # 27 Dec: the two clauses that used to sit here were the whole defect. The
    # frequency list is the four commonest words in the scan - "الا، وان، عله"
    # on a lithographed book, "وكان، فيها، تلك" on a novel - which are
    # stopwords, and the publisher is a record field. A lead built from the
    # title, the year and the author is not a description either: the page then
    # shows the record's own fields, which say more and claim less.
    sec["about"] = " ".join(bits) if len(bits) > 1 else ""

    # ---- محتوى الكتاب ----------------------------------------------------
    toc_heads = TOC_ALL.get(book["id"]) or []
    if len(toc_heads) >= 5:
        kinds = {}
        for h in toc_heads:
            for k, lab in (("الباب", "بابًا"), ("المبحث", "مبحثًا"), ("الفصل", "فصلًا"),
                           ("القسم", "قسمًا"), ("الدرس", "درسًا")):
                if h.startswith(k):
                    kinds[lab] = kinds.get(lab, 0) + 1
                    break
        PL = {"بابًا": "أبواب", "مبحثًا": "مباحث", "فصلًا": "فصول",
              "قسمًا": "أقسام", "درسًا": "دروس"}
        def _lab(n, lab):
            if 3 <= n <= 10:
                return "%d %s" % (n, PL.get(lab, lab))
            return "%d %s" % (n, lab)
        shape = "، و".join(_lab(n, lab) for lab, n in kinds.items())
        first = toc_heads[0][:60].strip(" :،.-")
        last = toc_heads[-1][:60].strip(" :،.-")
        # Do not quote the first and last headings: for a scanned book they are
        # where the OCR rubble shows up, and it lands in front of the reader.
        if shape:
            sec["contents"] = "الكتاب مقسّم إلى %s." % shape
        else:
            _nh = len(toc_heads)
            sec["contents"] = ("الكتاب مرتّب على عنوان واحد." if _nh == 1
                               else "الكتاب مرتّب على %s عنوانًا." % ar_num(_nh))
    elif sig and sig.get("ok") and (sig.get("headings") or sig.get("topics")):
        parts = []
        if sig.get("headings"):
            hs = []
            for h in sig["headings"]:
                h = re.sub(r"\s*[0-9]+\s*$", "", h).strip(" .،-")
                if not h or re.search(r"[A-Za-z]{2,}", h) or len(h) < 3:
                    continue
                hs.append(h)
            if hs:
                parts.append(("يظهر في نصّ الكتاب عنوان داخلي واحد، هو %s." if len(hs) == 1
                              else "يظهر في نصّ الكتاب %s عنوانًا داخليًا، منها %s.")
                             % ((clean_val(hs[0]),) if len(hs) == 1
                                else (ar_num(len(hs)), "، ".join(clean_val(x) for x in hs[:4]))))
        # (28 Dec) the "most repeated in its material" line is gone: it was a word
        # count over the scan, so a site watermark ("جاهزة، للطباعة") read as a
        # subject. The same generated field removed three books from the
        # catalogue by mistake on 27 Dec. A description built from the book's own
        # text replaces it.
        sec["contents"] = " ".join(parts)
    elif topics:
        sec["contents"] = ("مادة الكتاب تدور — بحسب موضوعاته في سجل المصدر — حول %s%s."
                           % ("، ".join(topics), ("، ويقع في %s صفحة" % ar_num(pages)) if pages else ""))
    elif pages:
        sec["contents"] = ""

    # ---- تاريخ الكتاب ----------------------------------------------------
    hist = []
    if year:
        # (28 Dec, the owner's rule) the publisher is a catalogue value and lives
        # in the table: inside the sentence it produced "صدرت هذه النسخة سنة 1882
        # عن .London ; Belfast ; New York : Marcus Ward & Co" - a MARC line with a
        # leading dot, in Arabic prose.
        hist.append("صدرت هذه النسخة %s." % year_phrase(year))
    elif cent:
        hist.append("الكتاب من %s، ولا يذكر السجل سنة صدور محددة." % cent)
    if author:
        _au = split_authors(author)
        if len(_au) > 1:
            hist.append("المؤلفون كما يردون في السجل: %s." % " · ".join(clean_val(x) for x in _au))
        else:
            hist.append("المؤلف كما يرد في السجل: %s." % clean_val(author))
    if hist:
        sec["history"] = " ".join(hist)

    # ---- لمن هذا الكتاب --------------------------------------------------
    who = CAT_READER.get(book.get("category"), "القارئ المهتم بهذا الباب")
    who = who.replace("لمن يقرأ في ", "من يقرأ في ").replace("لمن يقرأ ", "من يقرأ ")
    who = who.replace("لمن يقرأ", "من يقرأ").replace("لمن يحتاج", "من يحتاج").replace("لمن يدرس", "من يدرس")
    extra = ""
    if kind == "معجم":
        extra = " وهو معجم يرجع إليه في الألفاظ والمعاني أكثر من قراءته من أوله."
    elif kind == "موسوعة":
        extra = " ويُقرأ بحسب الموضوع لا بالتتابع."
    elif kind == "مادة دراسية":
        extra = " ويصلح للمراجعة قبل الامتحان وللتدريس في الفصل."
    # (28 Dec, the owner's decision) no template sentence about who the book is
    # for: a category-level guess said a prep-school art note "suits readers of
    # the heritage". A section that states something untrue about the book is
    # worse than a section that is absent, so it is absent until it can be built
    # from the record itself.
    sec["audience"] = ""

    # ---- قراءة وتحميل ----------------------------------------------------
    rights = (book.get("rights") or {})
    rl = rights.get("label") or ""
    dl = []
    if rl:
        dl.append("حالة الحقوق: %s." % rl)
    fmt = book.get("format") or ""
    if fmt in ("PDF", "pdf"):
        dl.append("الملف بصيغة PDF.")
    elif fmt:
        dl.append("النسخة معروضة على صفحة المصدر، وليست ملفًا للتحميل المباشر.")
    if pages:
        dl.append("عدد الصفحات: %s." % pages)
    dl.append("القراءة والتحميل متاحان من %s، والموقع لا يستضيف الملف." % src)
    sec["read"] = " ".join(dl)

    # ---- أسئلة شائعة ------------------------------------------------------
    faq = []
    # (28 Dec, the owner's decision) the answer comes from the description, never
    # from the category: a prep-school art note was answered "its subject is the
    # Arab and Islamic heritage", which describes the shelf, not the book. With no
    # description there is no answer, and a question with no answer is not asked.
    _desc_for_faq = (sec.get("about") or book.get("desc") or "").strip()
    if _desc_for_faq:
        faq.append(("ما موضوع كتاب %s؟" % t[:40], _desc_for_faq[:300]))
    if author:
        faq.append(("من مؤلف الكتاب؟", "المؤلف كما في سجل المصدر: %s." % author))
    if year:
        faq.append(("في أي سنة صدرت هذه النسخة؟", "صدرت %s." % year_phrase(year)))
    if rl:
        if fmt in ("PDF", "pdf"):
            faq.append(("هل يمكن تحميل الكتاب بصيغة PDF؟",
                        "النسخة ملف PDF، وحالة الحقوق: %s، والتحميل من صفحة المصدر." % rl))
        else:
            faq.append(("هل يمكن تحميل الكتاب بصيغة PDF؟",
                        "النسخة معروضة للقراءة على صفحة المصدر وليست ملف PDF، "
                        "وحالة الحقوق: %s." % rl))
    if pages:
        faq.append(("كم عدد صفحات الكتاب؟", "%s صفحة." % ar_num(pages)))
    if not faq:
        faq.append(("كيف أقرأ هذا الكتاب؟",
                    "النسخة متاحة على %s، والقراءة من صفحة المصدر مباشرة." % src))
    sec["faq"] = faq[:4]
    vl = volume_line(book)
    if vl and sec.get("about"):
        sec["about"] = (sec.get("about") or "").rstrip() + " " + vl
    sec["kind"] = kind
    sec["is_latin"] = bool(re.search(r"[A-Za-z]", t)) and not re.search(r"[\u0600-\u06FF]", t)
    if sec["is_latin"]:
        _h = _hand_titles().get(book.get("id"))
        if _h:
            sec["title_ar"] = _h
    _vol = _volume_marker(book)
    if _vol and sec.get("about") and not sec["about"].startswith(_vol):
        sec["about"] = _vol + " — " + sec["about"]
    sec["keywords"] = topics[:4]
    _cls = text_class(book)
    if _cls != "text":
        # No readable text. A paragraph assembled from the record would read the
        # same on every page that shares those fields — 5,377 pages did, and the
        # similarity gate rightly called them duplicates. So this page carries no
        # prose about the book at all: it shows the record's own fields, and an
        # empty field simply does not appear.
        _hand_ar = (_hand_titles().get(book.get("id")) or "").strip()
        specs = []
        # Two volumes of one work carry the same title, author and publisher, so
        # a fields-only page for each read as the same page: on 27 Dec the
        # duplicate gate found "مجمع الفائدة" volume 1 and volume 2 identical and
        # would have noindexed a real volume. The volume belongs in the fields.
        _vm = _volume_marker(book)
        if _vm:
            specs.append(["المجلد", _vm])
        if _hand_ar:
            specs.append(["العنوان العربي", _hand_ar])
        # The record title is only worth a row when the page shows a different
        # one above it; repeating the heading in the list is noise.
        if _hand_ar and ttl and ttl.strip("«»") and ttl.strip("«»") != _hand_ar:
            specs.append(["العنوان في السجل", ttl.strip("«»")])
        if auth:
            specs.append(["المؤلف", auth])
        if when:
            specs.append(["سنة النشر", re.sub(r"^سنة\s*", "", str(when))])
        if pub and re.search(r"[^\W\d_]{3,}", pub):
            specs.append(["الناشر", pub])
        if pages:
            specs.append(["عدد الصفحات", pages])
        if book.get("language_label"):
            specs.append(["اللغة", book["language_label"]])
        if topics:
            specs.append(["الموضوعات", "، ".join(topics[:4])])
        if rl:
            specs.append(["حالة الحقوق", rl])
        specs.append(["المصدر", src])
        sec["specs"] = specs
        sec["about"] = ""
        sec["history"] = ""
        sec["audience"] = ""
        if not (len(TOC_ALL.get(book["id"]) or []) >= 5):
            sec["contents"] = ""
        sec["text_class"] = _cls
    return sec


def _load_ocr():
    try:
        return json.load(open(os.path.join(DATA, "ocr_quality.json"), encoding="utf-8"))
    except Exception:
        return {}


OCR_BAD = 0.30
OCR = _load_ocr()


def _ocr_bad(bid):
    """True when this book's scan is too broken to quote words from."""
    r = OCR.get(bid)
    return r is not None and r >= OCR_BAD


def _load_toc():
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "toc.json")
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return {}


TOC_ALL = _load_toc()


def main():
    books = json.load(open(os.path.join(DATA, "books.json"), encoding="utf-8"))
    curated = {}
    cp = os.path.join(DATA, "curated_descriptions.json")
    if os.path.exists(cp):
        curated = json.load(open(cp, encoding="utf-8"))
    sigs = {}
    p = os.path.join(DATA, "desc_signals.json")
    if os.path.exists(p):
        sigs = json.load(open(p, encoding="utf-8"))
    out = {}
    for b in books:
        seed = int(hashlib.md5(b["id"].encode()).hexdigest()[:6], 16)
        sec = sentences(b, sigs.get(b["id"]), seed)
        if curated.get(b["id"]):
            # A curated entry is either the text itself or an object that also
            # says where it came from ({"text":…, "source":"book text"}). Both
            # are read here; writing the object straight into `about` put a dict
            # where every reader expects a string (28 Dec, and the run stopped).
            _cv = curated[b["id"]]
            sec["about"] = ((_cv.get("text") if isinstance(_cv, dict) else _cv) or "").strip()
            # The page labels a description by where it came from, and that fact
            # travels with the text: "book text" means it was written from the
            # book itself, and the reader is told so.
            sec["about_source"] = ((_cv.get("source") if isinstance(_cv, dict) else "") or "curated")
            sec["curated"] = True
        out[b["id"]] = sec
    json.dump(out, open(os.path.join(DATA, "content.json"), "w", encoding="utf-8"),
              ensure_ascii=False)
    print("content written for %d books" % len(out))


if __name__ == "__main__":
    main()

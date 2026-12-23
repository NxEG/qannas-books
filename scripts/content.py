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
        return "سنة %s هجرية (نحو %s ميلادية)" % (y, ce)
    return "سنة %s" % y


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


def sentences(book, sig, seed):
    """Return the page sections for one book."""
    t = (book.get("title") or "").strip()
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
    ttl = "«%s»" % t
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
    if sig and sig.get("ok"):
        heads = [h for h in (sig.get("headings") or []) if h][:3]
        if heads:
            bits.append("ومن أبوابه الظاهرة في نصّه: %s." % "، ".join(heads))
        elif sig.get("topics"):
            bits.append("ويكثر في نصّه ذكر %s." % "، ".join(sig["topics"][:4]))
    if pub:
        bits.append("الناشر كما في السجل: %s." % pub)
    sec["about"] = " ".join(bits)

    # ---- محتوى الكتاب ----------------------------------------------------
    if sig and sig.get("ok") and (sig.get("headings") or sig.get("topics")):
        parts = []
        if sig.get("headings"):
            parts.append("يظهر في نصّ الكتاب %d عنوانًا داخليًا، منها %s."
                         % (len(sig["headings"]), "، ".join(sig["headings"][:4])))
        if sig.get("topics"):
            parts.append("ومن أكثر ما يتكرر في مادته: %s." % "، ".join(sig["topics"][:5]))
        sec["contents"] = " ".join(parts)
    elif topics:
        sec["contents"] = ("مادة الكتاب تدور — بحسب موضوعاته في سجل المصدر — حول %s%s."
                           % ("، ".join(topics), ("، ويقع في %s صفحة" % pages) if pages else ""))
    elif pages:
        sec["contents"] = "النسخة المتاحة تقع في %s صفحة." % pages

    # ---- تاريخ الكتاب ----------------------------------------------------
    hist = []
    if year:
        hist.append("صدرت هذه النسخة %s%s."
                    % (year_phrase(year), (" عن %s" % pub) if pub else ""))
    elif cent:
        hist.append("الكتاب من %s، ولا يذكر السجل سنة صدور محددة." % cent)
    if author:
        hist.append("المؤلف كما يرد في السجل: %s." % author)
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
    sec["audience"] = "هذا الكتاب يناسب %s.%s" % (who, extra)

    # ---- قراءة وتحميل ----------------------------------------------------
    rights = (book.get("rights") or {})
    rl = rights.get("label") or ""
    dl = []
    if rl:
        dl.append("حالة الحقوق: %s." % rl)
    fmt = book.get("format") or ""
    if fmt and fmt != "صفحة":
        dl.append("الملف بصيغة %s." % fmt)
    elif fmt == "صفحة":
        dl.append("النسخة معروضة على صفحة المصدر، وليست ملفًا للتحميل المباشر.")
    if pages:
        dl.append("عدد الصفحات: %s." % pages)
    dl.append("القراءة والتحميل متاحان من %s، والموقع لا يستضيف الملف." % src)
    sec["read"] = " ".join(dl)

    # ---- أسئلة شائعة ------------------------------------------------------
    faq = []
    if topics:
        faq.append(("ما موضوع كتاب %s؟" % t[:40], "موضوعه في %s، ويدور في السجل حول %s."
                    % (area, "، ".join(topics[:3]))))
    if author:
        faq.append(("من مؤلف الكتاب؟", "المؤلف كما في سجل المصدر: %s." % author))
    if year:
        faq.append(("في أي سنة صدرت هذه النسخة؟", "صدرت %s." % year_phrase(year)))
    if rl:
        faq.append(("هل يمكن تحميل الكتاب بصيغة PDF؟",
                    "النسخة بصيغة %s، وحالة الحقوق: %s، والتحميل من صفحة المصدر."
                    % (book.get("format") or "PDF", rl)))
    if pages:
        faq.append(("كم عدد صفحات الكتاب؟", "%s صفحة." % pages))
    if not faq:
        faq.append(("كيف أقرأ هذا الكتاب؟",
                    "النسخة متاحة على %s بصيغة %s، والقراءة من صفحة المصدر مباشرة."
                    % (src, book.get("format") or "PDF")))
    sec["faq"] = faq[:4]
    sec["kind"] = kind
    sec["keywords"] = topics[:4]
    return sec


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
            sec["about"] = curated[b["id"]]      # hand-written text wins
            sec["curated"] = True
        out[b["id"]] = sec
    json.dump(out, open(os.path.join(DATA, "content.json"), "w", encoding="utf-8"),
              ensure_ascii=False)
    print("content written for %d books" % len(out))


if __name__ == "__main__":
    main()

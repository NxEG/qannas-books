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


def describe(book, sig):
    """Build one paragraph. Every sentence is grounded in `sig` or the source record."""
    seed = int(hashlib.md5(book["id"].encode()).hexdigest()[:6], 16)
    cat = CAT_NOUN.get(book["category"], "كتاب")
    author = (book.get("author") or "").strip()
    year = book.get("year")
    src = book.get("source_label") or "المصدر"

    NOTES = [
        "البيانات مأخوذة من سجل %s، ولم يُقرأ نصّ الكتاب لبناء هذا الوصف%s.",
        "هذا الوصف مبني على بطاقة الكتاب عند %s فقط؛ النصّ الممسوح لم يكن صالحًا للقراءة%s.",
        "لم يتيسّر قراءة نصّ الكتاب، فالوصف هنا من بيانات %s وحدها%s.",
        "المعلومات أعلاه من سجل %s؛ لا يضيف هذا الوصف شيئًا عن المحتوى لأنه لم يُقرأ%s.",
        "اعتمد الوصف على بيانات %s، لا على قراءة الكتاب%s.",
        "بطاقة %s هي مصدر هذا الوصف؛ النصّ لم يُقرأ%s.",
    ]
    weak = bool(sig and sig.get("ok")
                and not (sig.get("headings") or sig.get("topics")))
    if weak:
        sig = {"ok": False, "why": "OCR too weak for a description"}
    if not sig or not sig.get("ok"):
        # Honest fallback: everything below comes from the source record, and the
        # text says so. Nothing here claims the book was read or judged.
        bits = []
        title = book.get("title") or ""
        vol = str(book.get("volume") or "").strip()
        pages = book.get("pages")
        bits.append("%s %s" % (title, cat))
        if vol:
            bits.append("المجلد %s" % vol)
        if author:
            bits.append("للمؤلف %s" % author)
        if year:
            bits.append("طبع سنة %s" % year)
        if pages:
            bits.append("%s صفحة" % pages)
        if book.get("subjects"):
            bits.append("موضوعاته في السجل: %s" % ar_list(book["subjects"], 3))
        if book.get("publisher"):
            bits.append("الناشر: %s" % book["publisher"])
        why = ""
        if sig and sig.get("why"):
            why = sig["why"]
        head = "وصف من بيانات المصدر: " if seed % 3 else ""
        body = "، ".join(bits)
        notes = [
            "الوصف مبني على بطاقة الكتاب عند %s فقط؛ النصّ الممسوح لم يُقرأ (%s).",
            "كل ما سبق من سجل %s، ولم يتيسّر قراءة نصّ الكتاب (%s).",
            "لم يُقرأ نصّ الكتاب لبناء هذا الوصف؛ البيانات من %s (%s).",
            "المصدر %s هو أساس هذه البيانات، والنصّ الممسوح غير صالح للقراءة (%s).",
            "هذه بطاقة الكتاب عند %s كما هي، دون قراءة النصّ (%s).",
        ]
        tail = pick(notes, seed // 11) % (src, why or "لا نصّ متاح")
        return head + body + ". " + tail

    heads = [h for h in (sig.get("headings") or []) if h]
    JUNK = {"الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد", "الاثنين",
            "يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس",
            "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر", "صفحة", "الطبعة", "المطبعة"}
    topics = [t for t in (sig.get("topics") or [])
              if t and t not in JUNK and len(t) > 3 and not re.search(r"\d", t)][:6]
    head_txt = (sig.get("head") or "").strip()
    opening = ""
    if head_txt:
        clean_bits = []
        for tok in head_txt.split():
            ar = len(re.findall(r"[\u0600-\u06FF]", tok))
            other = len(re.findall(r"[A-Za-z0-9\u0660-\u0669]", tok))
            if ar >= max(2, other) and "٭" not in tok and "\u202f" not in tok:
                clean_bits.append(tok)
        frag = " ".join(clean_bits)[:110].strip()
        words = frag.split()
        ar_ratio = len(re.findall(r"[\u0600-\u06FF]", frag)) / max(1, len(frag))
        odd = re.search(r"[\u0691\u06ad\u06ba\u06d2\u06d0\u06be]", frag)   # OCR noise letters
        repeat = max([frag.count(w) for w in set(words)] or [0])
        opening = frag if (len(words) >= 6 and ar_ratio >= 0.8 and not odd and repeat <= 2) else ""

    if not opening and not topics and not heads:
        # The OCR gave nothing usable: say it is from the source record instead.
        return describe(book, None)

    parts = []
    parts.append("%s %s" % (book.get("title") or "", cat) +
                 ((" للمؤلف %s" % author) if author else "") + ".")
    if opening:
        parts.append("%s «%s»." % (pick(OPENERS, seed), opening))
    if topics:
        if opening:
            parts.append("%s %s." % (pick(MIDDLES, seed // 3), ar_list(topics)))
        else:
            parts.append("ويعرض الكتاب موضوعات منها %s." % ar_list(topics))
    if heads:
        parts.append("ومن عناوينه: %s." % ar_list(heads, 3))
    if heads:
        parts.append(pick(CLOSERS, seed // 7).format(n=len(heads)))
    parts.append("النصّ الممسوح متاح عند %s%s." % (src, (" (طبع %s)" % year) if year else ""))
    return " ".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    books = json.load(open(BOOKS, encoding="utf-8"))
    sigs = json.load(open(SIGNALS, encoding="utf-8")) if os.path.exists(SIGNALS) else {}
    out = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {}
    todo = [b for b in books if b["id"] not in out]
    todo.sort(key=lambda b: (0 if b["language"] == "ar" else 1, -int(b.get("downloads") or 0)))
    if args.limit:
        todo = todo[: args.limit]
    made = grounded = 0
    for b in todo:
        sig = sigs.get(b["id"])
        text = describe(b, sig)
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

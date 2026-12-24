#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Catch a bad Arabic title before a person has to read it.

Three failures matter:
  * a Latin word left inside an Arabic title — the line is not Arabic;
  * an Arabic adjective sitting before its noun («تأثيلي قاموس») — English word
    order carried into Arabic;
  * a title with no Arabic letter at all.

The check prints the offending titles and exits non-zero, so a batch that
contains them is not published until they are fixed.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
BOOKS = os.path.join(DATA, "books.json")
TITLES = os.path.join(DATA, "title_ar.json")
AR = re.compile(r"[\u0600-\u06FF]")
LATIN = re.compile(r"[A-Za-z]{2,}")
# adjectives that must follow their noun in Arabic
# Only nisba adjectives (ending in ي) are unambiguous: «موجز» and «كامل» are
# also nouns, and «موجز التاريخ» is correct Arabic.
ADJ = ("تاريخي", "جغرافي", "قانوني", "طبي", "علمي", "فلسفي", "ديني", "إسلامي",
       "عربي", "مصري", "سوري", "أفريقي", "أوروبي", "آسيوي", "إنجليزي", "فرنسي",
       "ألماني", "إسباني", "إيطالي", "يوناني", "لاتيني", "هندي", "صيني",
       "ياباني", "فارسي", "تركي", "أردي", "بنغالي", "هندستاني", "أمريكي",
       "بريطاني", "وطني", "محلي", "شعبي", "نظري", "عملي", "ابتدائي", "أخلاقي",
       "اجتماعي", "إنساني", "ملكي", "إمبراطوري", "رسمي", "أصلي", "حقيقي",
       "تأثيلي", "دولي", "عسكري", "بحري", "مدني", "تجاري", "صناعي", "زراعي",
       "سياسي", "اقتصادي", "تربوي", "إحصائي", "تجريبي", "تطبيقي", "وصفي",
       "مقارن", "أدبي", "بولندي", "سويدي", "هاوائي", "ملايوي", "سنسكريتي",
       "بورمي", "صيني", "يوناني", "لاتيني", "عبري", "سرياني", "كردي", "أرمني")
NOUN_HINT = re.compile(r"^(ال)?(قاموس|معجم|كتاب|تاريخ|نحو|دليل|مجموعة|رسالة|"
                       r"مقدمة|فهرس|كشاف|قائمة|مفردات|جداول|أطلس|موسوعة|"
                       r"سلسلة|دورية|مجلة|صحيفة|سجل|كشوف|قانون|شرح|حكايات|"
                       r"أغنية|رحلات|نظرية|مقالات|محاضرات|دراسات|أعمال)")


def main():
    books = {b["id"]: b for b in json.load(open(BOOKS, encoding="utf-8"))}
    titles = json.load(open(TITLES, encoding="utf-8"))
    bad = []
    for bid, ar in titles.items():
        b = books.get(bid)
        if not b:
            continue
        if not AR.search(ar or ""):
            bad.append((bid, ar, "no Arabic letter"))
            continue
        if LATIN.search(ar or ""):
            bad.append((bid, ar, "a Latin word is still inside"))
            continue
        # A line that repeats the source title, or that is mostly not Arabic, is
        # not a translation: it looks like one, which is worse than none.
        src_title = (b.get("title") or "").strip()
        if src_title and ar.strip() == src_title:
            bad.append((bid, ar, "the Arabic line is the source title"))
            continue
        letters = len(AR.findall(ar or ""))
        all_letters = letters + len(re.findall(r"[A-Za-z]", ar or ""))
        if all_letters and letters / all_letters < 0.70:
            bad.append((bid, ar, "under 70% Arabic letters"))
            continue
        toks = ar.split()
        for i in range(len(toks) - 1):
            head = toks[i][2:] if toks[i].startswith("ال") else toks[i]
            if head in ADJ and NOUN_HINT.match(toks[i + 1]):
                bad.append((bid, ar, "adjective before its noun"))
                break
    for bid, ar, why in bad[:20]:
        print("  %-12s %s -> %s" % (why, bid, (ar or "")[:60]))
    print("titles checked: %d | rejected: %d -> %s"
          % (len(titles), len(bad), "FAIL" if bad else "PASS"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

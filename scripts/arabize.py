# -*- coding: utf-8 -*-
"""Rewrite Arabic-shelf titles/descriptions in Arabic.

Sources catalogue Arabic works in ALA-LC romanisation ("al-Shāfiyah fī ʻilm
al-taṣrīf"). This module transliterates that romanisation back to Arabic
letters — it recovers the original wording instead of translating — and writes
a short Arabic description from the record's own facts (category, author,
year, pages, holding library). The Latin original is kept in
original_title / original_description for display as a secondary line.

Anything whose record is too thin to identify gets an explicit descriptive
title that says so; nothing is invented.
"""
import json, os, re, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "data", "books.json")

SEQ = [
    ("khw", "خو"), ("kh", "خ"), ("sh", "ش"), ("th", "ث"), ("dh", "ذ"), ("gh", "غ"),
    ("ch", "تش"), ("ph", "ف"), ("ck", "ك"), ("aa", "ا"), ("ee", "ي"), ("oo", "و"),
    ("āʼi", "ائ"), ("aʼi", "ائ"), ("āʼ", "اء"), ("aʼ", "اء"), ("ai", "ي"), ("ay", "ي"), ("aw", "و"), ("au", "و"), ("iyy", "ي"), ("iy", "ي"),
    ("ī", "ي"), ("ū", "و"), ("ā", "ا"), ("á", "ى"), ("à", "ا"), ("é", "ي"),
    ("ḥ", "ح"), ("ṣ", "ص"), ("ṭ", "ط"), ("ẓ", "ظ"), ("ḍ", "ض"), ("ḫ", "خ"),
    ("ḏ", "ذ"), ("ṯ", "ث"), ("š", "ش"), ("ġ", "غ"), ("č", "تش"), ("ǧ", "ج"),
    ("ʻ", "ع"), ("ʽ", "ع"), ("ʿ", "ع"), ("ʾ", "ء"), ("ʼ", "ء"), ("’", "ء"),
    ("'", "ع"), ("`", "ع"),
]
ONE = {
    "b": "ب", "t": "ت", "j": "ج", "d": "د", "r": "ر", "z": "ز",
    "s": "س", "f": "ف", "q": "ق", "k": "ك", "l": "ل", "m": "م", "n": "ن",
    "h": "ه", "w": "و", "y": "ي", "v": "ف", "p": "ب", "g": "غ", "c": "ك",
}
DROP = set("aiueo-’")

WORDS = {
    "allah": "الله", "allāh": "الله", "muhammad": "محمد", "muḥammad": "محمد",
    "ahmad": "أحمد", "aḥmad": "أحمد", "ali": "علي", "ʻalī": "علي", "abd": "عبد",
    "ibn": "بن", "bint": "بنت", "abu": "أبو", "abū": "أبو", "umm": "أم",
    "al": "ال", "el": "ال", "hadha": "هذا", "hādhā": "هذا", "hadhā": "هذا",
    "hādhihi": "هذه", "hadhihi": "هذه", "allamah": "علامة", "ʻallāmah": "علامة",
    "mujarrabat": "مجربات", "mujarrabāt": "مجربات", "durrar": "درر", "quran": "القرآن", "qurʼān": "القرآن",
    "qur'ān": "القرآن", "hadith": "الحديث", "ḥadīth": "الحديث", "fiqh": "الفقه",
    "tafsir": "التفسير", "tafsīr": "التفسير", "sharh": "شرح", "sharḥ": "شرح",
    "kitab": "كتاب", "kitāb": "كتاب", "risala": "رسالة", "risāla": "رسالة",
    "diwan": "ديوان", "dīwān": "ديوان", "muqaddima": "مقدمة",
    "hidaya": "الهداية", "hidāya": "الهداية", "tarikh": "تاريخ",
    "tārīkh": "تاريخ", "shams": "شمس", "maʻarif": "المعارف",
    "maʻārif": "المعارف", "kubra": "الكبرى", "kubrá": "الكبرى",
}

CAT_PHRASE = {
    "religion": "كتاب في الدراسات الإسلامية",
    "heritage": "مخطوط أو مطبوع عربي قديم",
    "literature": "عمل أدبي",
    "history": "كتاب في التاريخ والجغرافيا",
    "science": "كتاب علمي",
    "language": "كتاب في اللغة والنحو",
    "philosophy": "كتاب في الفلسفة والمنطق",
    "reference": "مرجع",
    "children": "كتاب أطفال",
    "textbooks": "كتاب دراسي",
    "research": "بحث علمي",
    "forms": "نموذج أو عقد",
}

ROMAN_MARK = re.compile(r"[āīūḥṣṭẓḍḫḏṯšġʿʾʻʼ]")
ROMAN_WORD = re.compile(r"\b(al|kit[aā]b|shar[ḥh]|ris[aā]la|d[iī]w[aā]n|muqaddim)", re.I)


def is_romanised(t):
    return bool(ROMAN_MARK.search(t)) or bool(ROMAN_WORD.search(t))


KNOWN = {
    "shams al-maarif al-kubra": "شمس المعارف الكبرى",
    "shams al-maʻārif al-kubrá": "شمس المعارف الكبرى",
    "al-kamil fi al-tarikh": "الكامل في التاريخ",
    "al-kāmil fī al-tārīkh": "الكامل في التاريخ",
    "minhaj al-sunnah al-nabawiyah": "منهاج السنة النبوية",
    "tahdhib al-ahkam": "تهذيب الأحكام",
    "majma al-anhur fi sharh multaqa al-abhur": "مجمع الأنهر في شرح ملتقى الأبحر",
    "al-shafiyah fi ilm al-tasrif": "الشافية في علم التصريف",
    "al-hidayah": "الهداية",
    "muqaddimat ibn khaldun": "مقدمة ابن خلدون",
    "al-milal wa-al-nihal": "الملل والنحل",
    "kashshaf": "الكشاف",
    "al-muqaddimah": "المقدمة",
}


def norm(s):
    return unicodedata.normalize("NFC", s)


def translit(text):
    text = norm(text)
    out = []
    for raw in re.split(r"[\s\-–—]+", text.replace("[", " ").replace("]", " ")):
        w = raw.strip(",.;:()")
        if not w:
            continue
        low = w.lower()
        if low in WORDS:
            out.append(WORDS[low].lstrip("ال") if WORDS[low].startswith("ال") and len(WORDS[low]) > 4 else WORDS[low])
            continue
        if low in ("wa", "و"):
            out.append("و")
            continue
        first_v = w[0].lower() if w[0].lower() in "aiu" else ""
        buf, i = "", 0
        while i < len(w):
            hit = False
            for k, v in SEQ:
                if w[i:i + len(k)].lower() == k.lower():
                    buf += v
                    i += len(k)
                    hit = True
                    break
            if hit:
                continue
            ch = w[i].lower()
            if ch in ONE:
                buf += ONE[ch]
            i += 1
        if low.endswith("ah") and buf.endswith("ه"):
            buf = buf[:-1] + "ة"
        if low.endswith("at") and buf.endswith("ت"):
            buf = buf[:-1] + "ة"
        if not buf.startswith("ل"):
            if first_v == "i":
                buf = "إ" + buf
            elif first_v in ("a", "u"):
                buf = "أ" + buf
        out.append(buf)
    # join the article and the conjunction to the following word
    merged = []
    for tok in out:
        if tok in ("ال", "و"):
            merged.append(tok)
        elif merged and merged[-1] in ("ال", "و"):
            if merged[-1] == "ال":
                if tok.startswith("ا"):
                    tok = tok[1:]
                elif tok.startswith("ل"):
                    tok = tok[1:]
            merged[-1] = merged[-1] + tok
        else:
            merged.append(tok)
    res = re.sub(r"\s+", " ", " ".join(merged)).strip()
    res = re.sub(r"الل", "ال", res)
    res = re.sub(r"(?<![\u0631\u0644])([\u0621-\u064A])\1+", r"\1", res)  # shadda is not written
    res = re.sub(r"(?<![\u0621-\u064A])(ب|ل|ك)\s+(?=ال)", "", res)
    return res


def title_ar(rec):
    t = rec["title"]
    if re.search(r"[\u0600-\u06FF]", t):
        return t, "kept"
    if not is_romanised(t):
        return None, "not-romanised"
    core = t.split(":")[0]
    key = re.sub(r"[^a-zʻāīūḥṣṭẓḍḫḏṯšġ\s-]", "", norm(core).lower()).strip()
    if key in KNOWN:
        return KNOWN[key], "known"
    low = norm(core).lower()
    structural = re.search(r"(^|\s)(al|fi|min|sharh|kitab|risala|diwan|tarikh|fiqh|hadith|tafsir|ilm|masail|hashiya|rasail|majmu)(\s|$)", low)
    ar = translit(core)
    if len(ar.replace(" ", "")) < 3:
        return None, "too-short"
    if not structural and len(core.split()) < 2:
        return None, "low-confidence"
    return ar, "transliterated"


def kind_of(rec):
    d = (rec.get("original_description") or "").lower()
    if "manuscript" in d or "mss" in d:
        return "مخطوط"
    if "lithograph" in d:
        return "مطبوع حجري"
    return "كتاب"


def desc_ar(rec):
    cat = CAT_PHRASE.get(rec["category"], "كتاب")
    kind = kind_of(rec)
    parts = []
    author = (rec.get("author") or "").split(",")[0].strip()
    a = ""
    if author and re.search(r"[A-Za-z]", author):
        a = translit(author)
    elif author:
        a = author
    if a and len(a) > 2:
        parts.append("%s للمؤلف %s" % (kind, a))
    else:
        parts.append(kind)
    if rec.get("year"):
        parts.append("نسخة تعود إلى سنة %s" % rec["year"])
    if rec.get("pages"):
        parts.append("%s صفحة" % rec["pages"])
    parts.append("محفوظة رقمياً في أرشيف الإنترنت")
    return "%s؛ %s. الملف كامل ومتاح للتحميل بصيغة PDF." % (cat, "، ".join(parts))


def main():
    books = json.load(open(P, encoding="utf-8"))
    stats = {"kept": 0, "transliterated": 0, "fallback": 0, "reclassified": 0}
    samples = []
    for b in books:
        if b["language"] != "ar":
            continue
        if b.get("original_title"):
            continue  # already arabised; never overwrite the stored Latin original
        orig_t, orig_d = b["title"], b.get("desc") or ""
        new_t, how = title_ar(b)
        if how == "not-romanised":
            t = orig_t.lower()
            if re.search(r"[äöüß]|\b(der|die|das|und|über|von|zur)\b", t):
                b["language"], b["language_label"] = "de", "الألمانية"
            elif re.search(r"\b(la|le|les|des|du|et|ou|sur)\b", t):
                b["language"], b["language_label"] = "fr", "الفرنسية"
            else:
                b["language"], b["language_label"] = "en", "الإنجليزية"
            stats["reclassified"] += 1
            continue
        if new_t is None:
            new_t = "%s — بدون بيانات عنوان واضحة" % CAT_PHRASE.get(b["category"], "كتاب عربي")
            stats["fallback"] += 1
        elif how == "known":
            stats.setdefault("known", 0)
            stats["known"] += 1
        elif how == "kept":
            stats["kept"] += 1
        else:
            stats["transliterated"] += 1
        b["original_title"] = orig_t
        if orig_d:
            b["original_description"] = orig_d[:400]
        b["title"] = new_t
        b["desc"] = desc_ar(b)
        if len(samples) < 14:
            samples.append((orig_t[:58], new_t[:58], b["desc"][:105]))
    json.dump(books, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(stats)
    for s in samples:
        print("-", s[0], "\n  ->", s[1], "\n     ", s[2])


if __name__ == "__main__":
    main()

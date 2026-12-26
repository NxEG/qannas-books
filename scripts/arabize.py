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
import json, os, re, sys, unicodedata

REDO = "--redo" in sys.argv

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
    "mujarrabat": "مجربات", "mujarrabāt": "مجربات", "durrar": "درر",
    "ala": "على", "ʻalá": "على", "alá": "على", "ila": "إلى", "ilá": "إلى",
    "fi": "في", "fī": "في", "min": "من", "an": "عن", "ʻan": "عن",
    "alaʹ": "على", "alaʼ": "على", "ilá": "إلى", "hatta": "حتى", "ḥattá": "حتى",
    "maʻa": "مع", "bayna": "بين", "baʻda": "بعد", "qabla": "قبل",
    "lughah": "لغة", "al-lughah": "اللغة", "lubab": "لباب", "lubāb": "لباب",
    "istiqsa": "استقصى", "istiqṣá": "استقصى", "akhbar": "أخبار", "akhbār": "أخبار",
    "duwal": "دول", "aqsa": "الأقصى", "aqṣá": "الأقصى", "quran": "القرآن", "qurʼān": "القرآن",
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
        w = unicodedata.normalize("NFC", raw.strip(",.;:()"))
        if not w:
            continue
        low = w.lower()
        if low in WORDS:
            out.append(WORDS[low].lstrip("ال") if WORDS[low].startswith("ال") and len(WORDS[low]) > 4 else WORDS[low])
            continue
        if low in ("wa", "و"):
            out.append("و")
            continue
        _fv = w[0].lower()
        first_v = {"a": "a", "i": "i", "u": "u", "ā": "a", "ī": "i", "ū": "u",
                   "á": "a", "à": "a", "إ": "i", "أ": "a"}.get(_fv, "")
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
        if not low.startswith("al") and not buf.startswith("ال"):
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
            if merged[-1] == "ال" and tok.startswith("ا") and not tok.startswith("ال"):
                tok = tok[1:]
            merged[-1] = merged[-1] + tok
        else:
            merged.append(tok)
    res = re.sub(r"\s+", " ", " ".join(merged)).strip()
    res = re.sub(r"الل", "ال", res)
    res = re.sub(r"(?<![\u0631\u0644])([\u0621-\u064A])\1+", r"\1", res)  # shadda is not written
    res = re.sub(r"(?<![\u0621-\u064A])(ب|ل|ك)\s+(?=ال)", "", res)
    res = re.sub(r"(?<=\s)عل(?=\s|$)", "على", res)
    res = re.sub(r"(?<=\s)و\s+", "و", res)
    res = re.sub(r"^و\s+", "و", res)
    res = re.sub(r"\s+(ل|ب|ك)(?=\s|$)", " ", res)
    res = re.sub(r"^Ibn\b", "ابن", res)
    res = re.sub(r"\bIbn\b", "ابن", res)
    res = re.sub(r"\s+(ف|و|ب|ل|ك)$", "", res)
    res = re.sub(r"\s{2,}", " ", res).strip()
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
    toks = ar.split()
    ok_particles = {"في", "من", "عن", "بن", "و", "ال", "لا", "ما", "على", "إلى", "مع", "هذا", "هذه"}
    short = [t for t in toks if len(t) <= 2 and t not in ok_particles]
    if short or re.search(r"(^|\s)ء(\s|$)", ar) or re.search(r"(^|\s)[إأا](\s|$)", ar):
        return None, "unreliable"
    if sum(1 for t in toks if len(t) >= 3) < max(1, len(toks) // 3):
        return None, "unreliable"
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
    SRC_AR = {"archive": "أرشيف الإنترنت", "loc": "مكتبة الكونغرس الأمريكية",
              "openstax": "OpenStax", "arxiv": "arXiv"}
    parts.append("محفوظة رقمياً في %s" % SRC_AR.get(rec.get("source"), "مصدرها الأصلي"))
    return "%s؛ %s. الملف كامل ومتاح للتحميل بصيغة PDF." % (cat, "، ".join(parts))


def main():
    books = json.load(open(P, encoding="utf-8"))
    stats = {"kept": 0, "transliterated": 0, "fallback": 0, "reclassified": 0}
    samples = []
    for b in books:
        if b["language"] != "ar":
            continue
        if b.get("original_title") and not REDO:
            continue  # already arabised; never overwrite the stored Latin original
        if REDO and b.get("original_title"):
            orig_t = b["original_title"]
            orig_d = b.get("original_description") or ""
            b["title"] = orig_t
        else:
            orig_t, orig_d = b["title"], b.get("desc") or ""
        new_t, how = title_ar(b)
        if b.get("rights", {}).get("key") == "undocumented":
            continue  # these come from Arabic collections; never re-language them
        if re.search(r"[êûığşçÊÛİĞŞÇ]", orig_t) and not re.search(r"[\u0600-\u06FF]", orig_t):
            b["language"], b["language_label"] = "tr", "التركية"
            b["original_title"] = orig_t
            b["title"] = "%s — عنوانه الأصلي بالتركية العثمانية" % CAT_PHRASE.get(b["category"], "كتاب")
            b["desc"] = "عنوان السجل مكتوب بالتركية العثمانية بحروف لاتينية، ونصّه داخل الملف لم يُعرّف بعد. النسخة رقمية ومحفوظة في أرشيف الإنترنت."
            stats["reclassified"] += 1
            continue
        if how == "not-romanised":
            if b.get("source") == "loc":
                # The source's own language field is authoritative; never infer
                # a language from the shape of a romanised title.
                continue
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
            # An English catalogue description ("Commentary on ... Volume 2") is not a
            # transliteration; keeping it says more than a placeholder would.
            if b.get("source") == "loc" or re.search(r"\b(the|of|and|on|in|volume|part|commentary|history|book|letters)\b", orig_t.lower()):
                new_t = orig_t
                stats["kept_english"] = stats.get("kept_english", 0) + 1
            else:
                new_t = "%s — بلا بيانات عنوان في السجل" % CAT_PHRASE.get(b["category"], "كتاب عربي")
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
        # Say on the record itself that this title is ours, not the source's.
        # collect.dedupe must never merge on it: unrelated books share it word
        # for word, and merging on it pooled 32 different books into one.
        if "— بلا بيانات عنوان في السجل" in (new_t or ""):
            b["generated_title"] = True
        else:
            b.pop("generated_title", None)
        b["desc"] = desc_ar(b)
        if len(samples) < 14:
            samples.append((orig_t[:58], new_t[:58], b["desc"][:105]))
    json.dump(books, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(stats)
    for s in samples:
        print("-", s[0], "\n  ->", s[1], "\n     ", s[2])


if __name__ == "__main__":
    main()

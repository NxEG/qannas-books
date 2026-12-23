# -*- coding: utf-8 -*-
"""Arabic rendering of English book titles.

The owner's rule (23 December): an English title made of ordinary words always
gets a real Arabic translation; a title that is a proper name or a code keeps
its English form and gets no Arabic line at all — a descriptive sentence in its
place would pass for a translation and is not allowed.

translate() returns "" whenever any content word is unknown or the title does
not look English, so nothing is ever invented.
"""
import re

STOP = {"a", "an", "the", "of", "and", "or", "in", "on", "to", "for", "with",
        "from", "by", "at", "as", "its", "into", "being", "their", "his", "her",
        "which", "how", "no", "some", "all", "our", "other", "containing",
        "including", "together", "present", "use", "used", "various",
        "de", "la", "le", "les", "des", "du", "et", "und", "der", "die", "das",
        "el", "en", "di", "von", "al", "ul", "sur"}

ORD = {1: "الأول", 2: "الثاني", 3: "الثالث", 4: "الرابع", 5: "الخامس",
       6: "السادس", 7: "السابع", 8: "الثامن", 9: "التاسع", 10: "العاشر",
       11: "الحادي عشر", 12: "الثاني عشر", 13: "الثالث عشر", 14: "الرابع عشر",
       15: "الخامس عشر", 16: "السادس عشر", 17: "السابع عشر", 18: "الثامن عشر",
       19: "التاسع عشر", 20: "العشرون"}

EN_AR = {
 "volume": "المجلد", "vol": "المجلد", "part": "الجزء", "book": "كتاب",
 "books": "كتب", "series": "سلسلة", "edition": "طبعة", "supplement": "ملحق",
 "appendix": "ملحق", "atlas": "أطلس", "index": "كشاف", "catalogue": "فهرس",
 "catalog": "فهرس", "list": "قائمة", "collection": "مجموعة", "selections": "مختارات",
 "anthology": "مختارات", "reader": "قارئ", "primer": "مبادئ", "textbook": "كتاب مقرر",
 "manual": "دليل عملي", "handbook": "كتيب", "guide": "دليل", "introduction": "مقدمة",
 "outline": "موجز", "outlines": "موجز", "elements": "عناصر", "principles": "مبادئ",
 "rudiments": "أساسيات", "fundamentals": "أساسيات", "basis": "أساس",
 "treatise": "رسالة", "essay": "مقال", "essays": "مقالات", "lecture": "محاضرة",
 "lectures": "محاضرات", "notes": "ملاحظات", "note": "ملاحظة", "sketch": "لمحة",
 "sketches": "لمحات", "studies": "دراسات", "study": "دراسة", "research": "بحث",
 "survey": "مسح", "report": "تقرير", "reports": "تقارير", "annual": "سنوي",
 "yearbook": "حولية", "almanac": "تقويم", "directory": "دليل", "journal": "دورية",
 "magazine": "مجلة", "review": "مراجعة", "proceedings": "وقائع", "bulletin": "نشرة",
 "transactions": "وقائع", "memoir": "مذكرات", "memoirs": "مذكرات", "biography": "سيرة",
 "biographical": "ترجموي", "autobiography": "سيرة ذاتية", "letters": "رسائل",
 "letter": "رسالة", "correspondence": "مراسلات", "diary": "يوميات",
 "commentary": "شرح", "translation": "ترجمة", "translated": "مترجم",
 "questions": "مسائل", "answers": "أجوبة", "answer": "جواب", "key": "مفتاح",
 "exercises": "تمارين", "problems": "مسائل", "solutions": "حلول", "examples": "أمثلة",
 "tables": "جداول", "charts": "رسوم بيانية", "maps": "خرائط", "map": "خريطة",
 "illustrations": "رسوم", "illustrated": "مصور", "plates": "لوحات", "figures": "أشكال",
 "photographs": "صور", "portraits": "صور شخصية", "plans": "مخططات", "drawings": "رسوم",
 "history": "تاريخ", "historical": "تاريخي", "histories": "تواريخ",
 "geography": "جغرافيا", "geographical": "جغرافي", "travels": "رحلات",
 "travel": "رحلة", "voyage": "رحلة", "voyages": "رحلات", "description": "وصف",
 "account": "سرد", "narrative": "سرد", "chronicle": "وقائع", "annals": "حوادث",
 "law": "قانون", "laws": "قوانين", "legal": "قانوني", "legislation": "تشريع",
 "statutes": "قوانين", "cases": "قضايا", "case": "قضية", "trial": "محاكمة",
 "medicine": "طب", "medical": "طبي", "surgery": "جراحة", "anatomy": "تشريح",
 "physiology": "فسيولوجيا", "diseases": "أمراض", "disease": "مرض", "health": "صحة",
 "hygiene": "صحة", "pharmacy": "صيدلة", "materia": "مواد", "medica": "طبية",
 "science": "علم", "sciences": "علوم", "scientific": "علمي", "physics": "فيزياء",
 "chemistry": "كيمياء", "mathematics": "رياضيات", "arithmetic": "حساب",
 "geometry": "هندسة", "algebra": "جبر", "astronomy": "فلك", "geology": "جيولوجيا",
 "biology": "أحياء", "botany": "نبات", "zoology": "حيوان", "natural": "طبيعي",
 "philosophy": "فلسفة", "philosophical": "فلسفي", "logic": "منطق", "ethics": "أخلاق",
 "psychology": "علم نفس", "education": "تعليم", "educational": "تعليمي",
 "religion": "دين", "religious": "ديني", "theology": "عقيدة", "christian": "مسيحي",
 "christianity": "المسيحية", "church": "كنيسة", "bible": "الكتاب المقدس",
 "islam": "الإسلام", "islamic": "إسلامي", "quran": "القرآن", "koran": "القرآن",
 "hadith": "حديث", "fiqh": "فقه", "sufism": "تصوف", "sufi": "صوفي",
 "mysticism": "تصوف", "prayer": "صلاة", "prayers": "صلوات", "sermons": "خطب",
 "sermon": "خطبة", "hymns": "تراتيل", "liturgy": "طقس",
 "language": "لغة", "languages": "لغات", "grammar": "نحو", "dictionary": "قاموس",
 "dictionaries": "قواميس", "lexicon": "معجم", "vocabulary": "مفردات",
 "philology": "فقه اللغة", "literature": "أدب", "literary": "أدبي",
 "poetry": "شعر", "poems": "قصائد", "poem": "قصيدة", "poet": "شاعر",
 "novel": "رواية", "stories": "قصص", "story": "قصة", "tales": "حكايات",
 "fables": "خرافات", "drama": "مسرح", "plays": "مسرحيات", "theatre": "مسرح",
 "art": "فن", "arts": "فنون", "music": "موسيقى", "painting": "تصوير",
 "architecture": "عمارة", "sculpture": "نحت",
 "war": "حرب", "wars": "حروب", "peace": "سلام", "army": "جيش", "navy": "بحرية",
 "military": "عسكري", "battle": "معركة", "battles": "معارك", "campaign": "حملة",
 "politics": "سياسة", "political": "سياسي", "government": "حكومة", "state": "دولة",
 "states": "ولايات", "empire": "إمبراطورية", "kingdom": "مملكة", "nation": "أمة",
 "nations": "أمم", "people": "شعوب", "peoples": "شعوب", "society": "مجتمع",
 "economy": "اقتصاد", "economic": "اقتصادي", "trade": "تجارة", "commerce": "تجارة",
 "industry": "صناعة", "agriculture": "زراعة", "agricultural": "زراعي",
 "finance": "مالية", "banking": "مصارف", "labour": "عمل", "labor": "عمل",
 "statistics": "إحصاء", "census": "تعداد", "population": "سكان",
 "great": "الكبير", "greater": "الأكبر", "little": "الصغير", "small": "الصغير",
 "short": "قصير", "brief": "موجز", "general": "عام", "complete": "كامل",
 "collected": "مجموع", "selected": "مختارة", "miscellaneous": "منوعة",
 "miscellany": "منوعات", "ancient": "قديم", "modern": "حديث", "new": "جديد",
 "old": "قديم", "early": "مبكر", "late": "متأخر", "medieval": "وسيط",
 "primitive": "بدائي", "elementary": "ابتدائي", "practical": "عملي",
 "theoretical": "نظري", "popular": "شعبي", "national": "وطني", "local": "محلي",
 "american": "أمريكي", "british": "بريطاني", "english": "إنجليزي", "french": "فرنسي",
 "german": "ألماني", "spanish": "إسباني", "italian": "إيطالي", "greek": "يوناني",
 "latin": "لاتيني", "arabic": "عربي", "arab": "عربي", "arabian": "عربي",
 "indian": "هندي", "chinese": "صيني", "japanese": "ياباني", "persian": "فارسي",
 "turkish": "تركي", "urdu": "أردي", "bengali": "بنغالي", "hindustani": "هندستاني",
 "egypt": "مصر", "egyptian": "مصري", "syria": "سوريا", "syrian": "سوري",
 "india": "الهند", "africa": "أفريقيا", "african": "أفريقي", "europe": "أوروبا",
 "european": "أوروبي", "asia": "آسيا", "asian": "آسيوي", "england": "إنجلترا",
 "britain": "بريطانيا", "america": "أمريكا", "france": "فرنسا", "germany": "ألمانيا",
 "spain": "إسبانيا", "italy": "إيطاليا", "greece": "اليونان", "china": "الصين",
 "japan": "اليابان", "persia": "بلاد فارس", "turkey": "تركيا", "united": "المتحدة",
 "world": "العالم", "earth": "الأرض", "sea": "البحر", "ocean": "المحيط",
 "river": "النهر", "mountain": "الجبل", "mountains": "الجبال", "desert": "الصحراء",
 "island": "الجزيرة", "islands": "الجزر", "city": "المدينة", "cities": "مدن",
 "town": "بلدة", "village": "قرية", "country": "بلد", "countries": "بلدان",
 "region": "إقليم", "province": "ولاية", "district": "مقاطعة", "frontier": "حدود",
 "year": "سنة", "years": "سنوات", "century": "قرن", "centuries": "قرون",
 "period": "فترة", "age": "عصر", "times": "أزمنة", "day": "يوم", "days": "أيام",
 "night": "ليل", "nights": "ليال", "month": "شهر", "months": "أشهر",
 "life": "حياة", "lives": "حياة", "death": "موت", "birth": "ميلاد",
 "family": "أسرة", "families": "أسر", "children": "أطفال", "child": "طفل",
 "women": "نساء", "woman": "امرأة", "men": "رجال", "man": "رجل",
 "king": "ملك", "kings": "ملوك", "queen": "ملكة", "emperor": "إمبراطور",
 "sultan": "سلطان", "caliph": "خليفة", "prophet": "نبي", "saint": "ولي",
 "saints": "أولياء", "scholar": "عالم", "scholars": "علماء", "students": "طلاب",
 "student": "طالب", "teacher": "معلم", "teachers": "معلمون", "school": "مدرسة",
 "schools": "مدارس", "college": "كلية", "university": "جامعة", "institute": "معهد",
 "association": "رابطة", "committee": "لجنة", "museum": "متحف",
 "library": "مكتبة", "libraries": "مكتبات", "archive": "أرشيف", "archives": "أرشيف",
 "origin": "أصل", "origins": "أصول", "development": "تطور", "progress": "تقدم",
 "growth": "نمو", "decline": "انحطاط", "rise": "صعود", "fall": "سقوط",
 "conquest": "فتح", "conquests": "فتوح", "revolution": "ثورة", "reform": "إصلاح",
 "movement": "حركة", "system": "نظام", "systems": "أنظمة", "method": "منهج",
 "methods": "مناهج", "theory": "نظرية", "practice": "تطبيق", "treatment": "معالجة",
 "view": "نظرة", "analysis": "تحليل", "rules": "قواعد", "regulations": "لوائح",
 "code": "قانون", "acts": "قوانين", "record": "سجل", "records": "سجلات",
 "register": "سجل", "bibliography": "ببليوغرافيا", "encyclopedia": "موسوعة",
 "cyclopaedia": "موسوعة", "words": "كلمات", "word": "كلمة", "phrases": "عبارات",
 "conversation": "محادثة", "dialogues": "حوارات", "dialog": "حوار",
 "geometrical": "هندسي", "physical": "بدني", "moral": "أخلاقي", "social": "اجتماعي",
 "human": "إنساني", "divine": "إلهي", "holy": "مقدس", "sacred": "مقدس",
 "royal": "ملكي", "imperial": "إمبراطوري", "public": "عام", "private": "خاص",
 "official": "رسمي", "original": "أصلي", "genuine": "أصلي", "true": "حقيقي",
 "full": "كامل", "entire": "كامل", "abridged": "مختصر", "revised": "منقح",
 "enlarged": "مزاد", "corrected": "مصحح",
 "second": "الثاني", "third": "الثالث", "fourth": "الرابع", "fifth": "الخامس",
 "sixth": "السادس", "seventh": "السابع", "eighth": "الثامن", "ninth": "التاسع",
 "tenth": "العاشر", "first": "الأول", "twelfth": "الثاني عشر",
 "four": "أربعة", "two": "اثنان", "three": "ثلاثة", "five": "خمسة",
 "six": "ستة", "seven": "سبعة", "eight": "ثمانية", "nine": "تسعة", "ten": "عشرة",
 "hundred": "مئة", "thousand": "ألف",
 "made": "مصنوع", "written": "مكتوب", "printed": "مطبوع",
 "published": "منشور", "compiled": "مجموع", "edited": "محقق", "arranged": "مرتب",
 "addressed": "موجه", "delivered": "ملقى", "read": "مقروء", "spoken": "منطوق",
 "shewing": "بيان", "showing": "بيان", "described": "موصوف", "observed": "مرصود",
}

ENGLISH_HINT = set(EN_AR) | set(STOP)


def _content_words(title):
    return [w for w in re.findall(r"[A-Za-z']+", title or "") if w.lower() not in STOP]


def is_english(title):
    ws = _content_words(title)
    if not ws:
        return False
    known = sum(1 for w in ws if w.lower() in ENGLISH_HINT)
    return known / len(ws) >= 0.6


def _num(word):
    try:
        return int(word)
    except ValueError:
        return None


HEAD = {"volume": "المجلد", "vol": "المجلد", "part": "الجزء",
        "book": "الكتاب", "chapter": "الفصل", "section": "القسم"}

ADJ = {"تاريخي", "جغرافي", "قانوني", "طبي", "علمي", "فلسفي", "ديني", "مسيحي",
       "إسلامي", "عربي", "مصري", "سوري", "أفريقي", "أوروبي", "آسيوي",
       "إنجليزي", "فرنسي", "ألماني", "إسباني", "إيطالي", "يوناني", "لاتيني",
       "هندي", "صيني", "ياباني", "فارسي", "تركي", "أردي", "بنغالي", "هندستاني",
       "أمريكي", "بريطاني", "وطني", "محلي", "شعبي", "نظري", "عملي", "ابتدائي",
       "بدائي", "وسيط", "قديم", "حديث", "جديد", "عام", "كامل", "موجز", "قصير",
       "الكبير", "الصغير", "أخلاقي", "اجتماعي", "إنساني", "إلهي", "مقدس",
       "ملكي", "إمبراطوري", "رسمي", "أصلي", "حقيقي", "مصور", "مترجم", "مختصر"}


# ---------------------------------------------------------------- phrases
HEADS = [
    ("history of", "تاريخ"), ("histories of", "تواريخ"),
    ("dictionary of", "قاموس"), ("dictionary", "قاموس"),
    ("grammar of", "نحو"), ("grammar", "نحو"),
    ("introduction to", "مقدمة في"), ("introduction", "مقدمة"),
    ("elements of", "عناصر"), ("principles of", "مبادئ"),
    ("manual of", "دليل"), ("handbook of", "دليل"), ("guide to", "دليل"),
    ("outline of", "موجز"), ("outlines of", "موجز"),
    ("catalogue of", "فهرس"), ("catalog of", "فهرس"),
    ("index to", "كشاف"), ("index of", "كشاف"),
    ("list of", "قائمة"), ("bibliography of", "ببليوغرافيا"),
    ("life of", "حياة"), ("letters of", "رسائل"),
    ("poems of", "قصائد"), ("poetry of", "شعر"),
    ("tales of", "حكايات"), ("stories of", "قصص"),
    ("study of", "دراسة"), ("studies of", "دراسات"),
    ("account of", "سرد"), ("description of", "وصف"),
    ("story of", "قصة"), ("theory of", "نظرية"),
    ("art of", "فن"), ("science of", "علم"),
    ("laws of", "قوانين"), ("law of", "قانون"),
    ("encyclopedia of", "موسوعة"), ("cyclopaedia of", "موسوعة"),
    ("atlas of", "أطلس"), ("yearbook of", "حولية"),
    ("survey of", "مسح"), ("report of", "تقرير"), ("reports of", "تقارير"),
    ("origin of", "أصل"), ("origins of", "أصول"),
    ("development of", "تطور"), ("decline of", "انحطاط"),
    ("conquest of", "فتح"), ("wars of", "حروب"), ("war of", "حرب"),
    ("schools of", "مدارس"), ("school of", "مدرسة"),
    ("university of", "جامعة"), ("library of", "مكتبة"),
]

FEM = {"فلسفة", "لغة", "مكتبة", "جامعة", "مدرسة", "مدينة", "حياة", "أسرة",
       "قصة", "رواية", "رسالة", "دولة", "أمة", "صناعة", "تجارة", "زراعة",
       "نظرية", "دراسة", "مقدمة", "موسوعة", "سلسلة", "طبعة", "حركة", "ثورة",
       "معركة", "حرب", "صحراء", "جزيرة", "قرية", "بلدة", "ولاية", "منطقة",
       "قضية", "محاكمة", "صلاة", "خطبة", "ترجمة", "مراجعة", "نشرة", "دورية",
       "مجلة", "سيرة", "مذكرات", "رسوم", "لوحة", "خريطة", "كلمة", "عبارة"}


def _adj_agree(adj, noun):
    if noun in FEM or noun.endswith("ة"):
        if adj.endswith("ي"):
            return adj + "ة"
        if not adj.endswith("ة"):
            return adj + "ة"
    return adj


def _np(words):
    """English noun phrase -> Arabic, adjectives after their noun."""
    ars = []
    for w in words:
        lw = w.lower()
        if lw in STOP:
            continue
        ar = EN_AR.get(lw)
        if ar is None:
            return None
        if ar:
            ars.append(ar)
    if not ars:
        return None
    if len(ars) == 1:
        return ars[0]
    nouns, adjs = [], []
    for a in ars:
        (adjs if a in ADJ else nouns).append(a)
    if not nouns:
        return " ".join(ars)
    head = nouns[0]
    out = [head] + [_adj_agree(a, head) for a in adjs] + nouns[1:]
    return " ".join(out)


def translate_phrase(title):
    t = re.sub(r"\s+", " ", (title or "").strip().strip(".;:,"))
    low = t.lower()
    for head, ar_head in HEADS:
        if low.startswith(head + " "):
            rest = t[len(head):].strip()
            np_ = _np(re.findall(r"[A-Za-z']+", rest))
            return (ar_head + " " + np_).strip() if np_ else ""
        if low.startswith("the " + head + " "):
            rest = t[4 + len(head):].strip()
            np_ = _np(re.findall(r"[A-Za-z']+", rest))
            return (ar_head + " " + np_).strip() if np_ else ""
    words = re.findall(r"[A-Za-z']+", t)
    np_ = _np(words)
    if np_ and len(words) <= 5:
        return np_
    return ""


def translate(title):
    """Arabic title, or "" when the title is not English or has an unknown word."""
    t = (title or "").strip()
    if not t or not is_english(t):
        return ""
    out = []
    tokens = re.findall(r"[A-Za-z']+|\d+", t)
    i = 0
    while i < len(tokens):
        w = tokens[i]
        lw = w.lower()
        n = _num(w)
        if lw in HEAD and i + 1 < len(tokens) and _num(tokens[i + 1]):
            nxt = _num(tokens[i + 1])
            out.append(HEAD[lw] + " " + ORD.get(nxt, str(nxt)))
            i += 2
            continue
        if n is not None:
            out.append(str(n))
            i += 1
            continue
        if lw in STOP:
            i += 1
            continue
        ar = EN_AR.get(lw)
        if ar is None:
            return ""
        if ar:
            out.append(ar)
        i += 1
    if not out:
        return ""
    if len(out) == 2 and out[0] in ADJ and out[1] not in ADJ:
        out = [out[1], out[0] + ("" if out[0].endswith("ة") else "ة")]
    phrase = re.sub(r"\s+", " ", " ".join(out)).strip()
    if not phrase or len(phrase.split()) > 8:
        return ""
    return phrase


def best(title):
    """Phrase translation first (reads as Arabic), word-by-word as a fallback."""
    return translate_phrase(title) or translate(title)

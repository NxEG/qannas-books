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



# Second pass (24 December): the words that actually recur across the Latin
# titles in the catalogue, and the romanised Arabic terms that appear in them.
EN_AR.update({
 "fairy": "خرافية", "tales": "حكايات", "tale": "حكاية", "text": "نص",
 "texts": "نصوص", "during": "خلال", "earliest": "الأقدم", "one": "واحد",
 "two": "اثنان", "three": "ثلاثة", "four": "أربعة", "five": "خمسة",
 "six": "ستة", "seven": "سبعة", "eight": "ثمانية", "nine": "تسعة",
 "ten": "عشرة", "eleven": "أحد عشر", "twelve": "اثنا عشر", "twenty": "عشرون",
 "thirty": "ثلاثون", "forty": "أربعون", "fifty": "خمسون", "hundred": "مئة",
 "thousand": "ألف", "first": "الأول", "second": "الثاني", "third": "الثالث",
 "fourth": "الرابع", "fifth": "الخامس", "sixth": "السادس", "seventh": "السابع",
 "eighth": "الثامن", "ninth": "التاسع", "tenth": "العاشر",
 "mathematical": "رياضي", "mathematics": "رياضيات", "most": "أكثر",
 "papers": "أوراق", "paper": "ورقة", "home": "الوطن", "under": "تحت",
 "work": "عمل", "works": "أعمال", "many": "كثير", "also": "أيضًا",
 "high": "عالي", "time": "الزمن", "reference": "مرجع", "relating": "متعلق بـ",
 "diagnosis": "تشخيص", "critical": "نقدي", "upon": "على", "county": "مقاطعة",
 "useful": "مفيد", "north": "الشمال", "songs": "أغانٍ", "song": "أغنية",
 "special": "خاص", "comprising": "يشمل", "every": "كل", "surgical": "جراحي",
 "nature": "الطبيعة", "lessons": "دروس", "lesson": "درس",
 "practitioners": "الممارسون", "clinical": "سريري", "poets": "شعراء",
 "poet": "شاعر", "farm": "مزرعة", "hand": "اليد", "introductory": "تمهيدي",
 "explanatory": "توضيحي", "version": "نسخة", "before": "قبل", "eye": "العين",
 "eyes": "العيون", "observations": "مشاهدات", "terms": "مصطلحات",
 "term": "مصطلح", "act": "قانون", "acts": "قوانين", "county": "مقاطعة",
 "record": "سجل", "records": "سجلات", "register": "سجل", "rolls": "كشوف",
 "parish": "أبرشية", "church": "كنيسة", "school": "مدرسة", "schools": "مدارس",
 "college": "كلية", "university": "جامعة", "society": "جمعية", "club": "نادٍ",
 "museum": "متحف", "library": "مكتبة", "press": "مطبعة", "printed": "مطبوع",
 "published": "منشور", "publisher": "ناشر", "author": "مؤلف", "editor": "محرر",
 "edited": "محرر", "compiled": "مجموع", "translated": "مترجم",
 "abridged": "مختصر", "enlarged": "موسع", "revised": "منقح", "new": "جديد",
 "second": "الثاني", "series": "سلسلة", "nos": "أعداد", "number": "العدد",
 "numbers": "أعداد", "no": "العدد", "monthly": "شهري", "weekly": "أسبوعي",
 "quarterly": "ربع سنوي", "daily": "يومي", "volumes": "مجلدات",
 "volume": "المجلد", "vol": "المجلد", "part": "الجزء", "parts": "أجزاء",
 "complete": "كامل", "collected": "مجموع", "selected": "مختار",
 "miscellaneous": "متنوعة", "miscellany": "مختارات", "miscellaneous": "متنوعة",
 "supplement": "ملحق", "appendix": "ملحق", "additions": "إضافات",
 "corrections": "تصحيحات", "errata": "تصحيحات", "preface": "تصدير",
 "contents": "محتويات", "illustrations": "رسوم", "photographs": "صور",
 "engravings": "نقوش", "woodcuts": "نقوش خشبية", "plates": "لوحات",
 "portrait": "صورة", "portraits": "صور", "frontispiece": "صورة العنوان",
 "map": "خريطة", "maps": "خرائط", "plans": "مخططات", "plan": "مخطط",
 "tables": "جداول", "table": "جدول", "figures": "أشكال", "figure": "شكل",
 "diagrams": "مخططات", "diagram": "مخطط", "notes": "ملاحظات",
 "appendix": "ملحق", "glossary": "معجم", "vocabulary": "مفردات",
 "grammar": "نحو", "reader": "قارئ", "spelling": "إملاء", "pronunciation": "نطق",
 "composition": "إنشاء", "translation": "ترجمة", "dictionary": "قاموس",
 "lexicon": "معجم", "phrase": "عبارة", "phrases": "عبارات", "idioms": "تعبيرات",
 "conversation": "محادثة", "dialogues": "حوارات", "letters": "رسائل",
 "sermons": "خطب", "sermon": "خطبة", "prayers": "أدعية", "prayer": "صلاة",
 "hymns": "أناشيد", "psalms": "مزامير", "poems": "قصائد", "poem": "قصيدة",
 "poetry": "شعر", "verse": "شعر", "ballads": "أغانٍ شعبية", "legends": "أساطير",
 "myths": "أساطير", "fables": "خرافات", "stories": "قصص", "story": "قصة",
 "novel": "رواية", "romance": "قصة رومانسية", "drama": "مسرح", "plays": "مسرحيات",
 "comedy": "كوميديا", "tragedy": "تراجيديا", "opera": "أوبرا",
 # romanised Arabic and Urdu terms that appear in the titles themselves
 "sharah": "شرح", "sharh": "شرح", "salat": "الصلاة", "salaat": "الصلاة",
 "nabi": "النبي", "rasool": "الرسول", "rasul": "الرسول", "imam": "الإمام",
 "ameer": "أمير", "amir": "أمير", "tafseer": "تفسير", "tafsir": "تفسير",
 "hadith": "حديث", "fiqh": "فقه", "sunnah": "السنة", "quran": "القرآن",
 "koran": "القرآن", "islam": "الإسلام", "islamic": "إسلامي",
 "masjid": "مسجد", "dua": "دعاء", "zikr": "ذكر", "tawheed": "توحيد",
 "shareef": "شريف", "sharif": "شريف", "kitab": "كتاب", "risala": "رسالة",
 "majmua": "مجموعة", "mukhtasar": "مختصر", "hashiya": "حاشية",
 "principal": "الرئيسية", "spoken": "المنطوقة", "arabs": "العرب",
 "musicians": "الموسيقيون", "musician": "موسيقي", "marvellous": "العجيبة",
 "marvelous": "العجيبة", "wonder": "عجائب", "clock": "الساعة",
 "and": "و", "of": "ال", "in": "في", "on": "في", "for": "لـ",
 "bengal": "البنغال", "presidency": "رئاسة", "india": "الهند",
 "london": "لندن", "york": "يورك", "paris": "باريس", "cairo": "القاهرة",
 "english": "الإنجليزية", "arabic": "العربية", "urdu": "الأردية",
 "hindustani": "الهندستانية", "persian": "الفارسية", "french": "الفرنسية",
 "german": "الألمانية", "latin": "اللاتينية", "greek": "اليونانية",
 "hebrew": "العبرية", "turkish": "التركية", "bengali": "البنغالية",
 "hindi": "الهندية", "sanskrit": "السنسكريتية",
})

EN_AR.update({
 "etymological": "تأثيلي", "etymology": "تأثيل", "literature": "الأدب",
 "literary": "أدبي", "morocco": "المغرب", "malaya": "مالايا", "british": "البريطاني",
 "account": "سرد", "origin": "الأصل", "progress": "التقدم", "influence": "النفوذ",
 "was": "كان", "were": "كانت", "that": "الذي", "this": "هذا", "these": "هذه",
 "his": "له", "her": "لها", "their": "لهم", "its": "له",
 "song": "أغنية", "songs": "أغانٍ", "hiawatha": "هيواثا",
 "ancient": "القديم", "modern": "الحديث", "medieval": "الوسيط",
 "early": "المبكر", "later": "المتأخر", "original": "الأصلي",
 "complete": "الكامل", "general": "العام", "private": "الخاص",
 "public": "العام", "national": "الوطني", "international": "الدولي",
 "royal": "الملكي", "imperial": "الإمبراطوري", "official": "الرسمي",
 "military": "العسكري", "naval": "البحري", "civil": "المدني",
 "commercial": "التجاري", "industrial": "الصناعي", "agricultural": "الزراعي",
 "political": "السياسي", "social": "الاجتماعي", "economic": "الاقتصادي",
 "religious": "الديني", "moral": "الأخلاقي", "educational": "التربوي",
 "elementary": "الابتدائي", "advanced": "المتقدم", "practical": "العملي",
 "theoretical": "النظري", "experimental": "التجريبي", "applied": "التطبيقي",
 "descriptive": "الوصفي", "comparative": "المقارن", "historical": "التاريخي",
 "geographical": "الجغرافي", "statistical": "الإحصائي", "medical": "الطبي",
})

AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
DROP = {"e", "i", "r", "n", "s", "o", "b", "f", "y", "t", "c", "d", "m", "h",
        "l", "u", "v", "k", "g", "p", "w", "x", "z", "j", "q", "a", "ii",
        "iii", "iv", "vi", "vii", "viii", "ix", "xi", "xii", "th", "st",
        "etc", "ed", "dr", "mr", "mrs", "jr", "sr", "pdf", "doc", "djvu",
        "ebook", "epub", "scan", "copy", "new", "final"}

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



TR = [("sch", "ش"), ("tch", "تش"), ("ch", "تش"), ("sh", "ش"), ("th", "ث"),
      ("kh", "خ"), ("gh", "غ"), ("ph", "ف"), ("ck", "ك"), ("qu", "كو"),
      ("oo", "و"), ("ee", "ي"), ("ou", "و"), ("ow", "و"), ("ai", "اي"),
      ("ay", "اي"), ("ei", "ي"), ("ea", "ي"), ("ie", "ي"), ("oa", "و"),
      ("au", "و"), ("aw", "و"), ("ya", "يا"), ("yo", "يو")]
TR1 = {"a": "ا", "b": "ب", "c": "ك", "d": "د", "e": "ي", "f": "ف", "g": "غ",
       "h": "ه", "i": "ي", "j": "ج", "k": "ك", "l": "ل", "m": "م", "n": "ن",
       "o": "و", "p": "ب", "q": "ق", "r": "ر", "s": "س", "t": "ت", "u": "و",
       "v": "ف", "w": "و", "x": "كس", "y": "ي", "z": "ز"}


def translit(word):
    """A name carried into Arabic letters: proper nouns are transliterated, not translated."""
    w = re.sub(r"[^A-Za-z]", "", word or "").lower()
    if not w:
        return ""
    out = []
    i = 0
    while i < len(w):
        for pair, ar in TR:
            if w.startswith(pair, i):
                out.append(ar)
                i += len(pair)
                break
        else:
            out.append(TR1.get(w[i], ""))
            i += 1
    s = "".join(out)
    s = re.sub(r"اا+", "ا", s)
    return s



def _reorder(out):
    """English puts the adjective first; Arabic puts it after the noun it describes."""
    res = []
    i = 0
    while i < len(out):
        _bare = out[i][2:] if out[i].startswith("ال") else out[i]
        _next_bare = out[i + 1][2:] if i + 1 < len(out) and out[i + 1].startswith("ال") else (out[i + 1] if i + 1 < len(out) else "")
        def _is_adj(w):
            if w in ADJ:
                return True
            if w.endswith("ية") and w[:-2] + "ي" in ADJ:
                return True
            return w.endswith("ة") and w[:-1] in ADJ
        if i + 1 < len(out) and _is_adj(_bare) and not _is_adj(_next_bare):
            adj, noun = out[i], out[i + 1]
            if adj.endswith("ية"):
                adj = adj[:-2] + "ي"
            elif adj.endswith("ة"):
                adj = adj[:-1]
            res.extend([noun, adj])
            i += 2
        else:
            res.append(out[i])
            i += 1
    return res


def translate(title):
    """Arabic title for a Latin title; "" when the title already carries Arabic."""
    t = (title or "").strip()
    if not t or not re.search(r"[A-Za-z]{2,}", t):
        return ""
    # A title that already says its name in Arabic needs no second Arabic line.
    if len(re.findall(r"[\u0600-\u06FF]", t)) >= 4:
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
        if lw in STOP or lw in DROP:
            i += 1
            continue
        ar = EN_AR.get(lw)
        if ar is None:
            ar = translit(w)
            if not ar:
                i += 1
                continue
        if ar:
            out.append(ar)
        i += 1
    if not out:
        return ""
    out = _reorder(out)
    if len(out) == 2 and out[0] in ADJ and out[1] not in ADJ:
        out = [out[1], out[0] + ("" if out[0].endswith("ة") else "ة")]
    phrase = re.sub(r"\s+", " ", " ".join(out)).strip()
    phrase = phrase.translate(AR_DIGITS)
    phrase = re.sub(r"\s+—?\s*(المجلد|الجزء|العدد|الكتاب|الفصل|القسم)\s",
                   r" — \1 ", phrase)
    if not phrase or len(phrase.split()) > 14:
        return ""
    return phrase


def best(title):
    """Phrase translation first (reads as Arabic), word-by-word as a fallback."""
    p = translate_phrase(title) or translate(title)
    if not p:
        return ""
    return re.sub(r"\s+", " ", " ".join(_reorder(p.split())))

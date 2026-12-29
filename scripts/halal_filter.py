# -*- coding: utf-8 -*-
"""Descriptions that may not be published.

The owner's standing rule: descriptions, the front page and the related shelves
carry no sexual material, no sorcery or talismans, no astrology, and no
material of another faith. The rule is about what we SAY about a book, so the
check runs on the description text, whatever produced it (the source record or
the book's own text).

Word boundaries matter in Arabic too: "عاري" is inside "الأعاريب" (a book title
about Arabic grammar) and "الجنس" is inside "الجنسين" (both sexes, i.e. gender).
A filter that cannot tell those apart would delete honest descriptions.
"""
import os
import re

SEXUAL = [
    re.compile(r"\bsex\b", re.I),
    re.compile(r"\bsexual(ity|ly)?\b", re.I),
    re.compile(r"\berotic(a|s)?\b", re.I),
    re.compile(r"\bporn(ography|ographic)?\b", re.I),
    re.compile(r"\bnud(e|ity|es)\b", re.I),
    # Arabic: a letter may not follow, so "الجنسين" (gender) stays clean.
    re.compile(r"الجنس(?![\u0621-\u064A])"),
    re.compile(r"جنسيّ|جنسي(?![\u0621-\u064A])|جنسية"),
    re.compile(r"إباحي|اباحي|إباحية|اباحية"),
    re.compile(r"شهواني|شهوة"),
    re.compile(r"عاري(?![\u0621-\u064A])|عارية"),
    re.compile(r"غرائز"),
]
SORCERY = [
    re.compile(r"\bwitchcraft\b|\bsorcery\b|\boccult\b|\btalisman", re.I),
    re.compile(r"السحر|سحر(?![\u0621-\u064A])|طلاسم|الطلاسم|شعوذة|تعويذة|تعاويذ"),
]
# Astrology sits on the same shelf as sorcery: «برجك وحظك» is sold beside the
# talismans, and main asked for it on 29 Dec. But two of its words are ordinary
# Arabic - «برج» is a tower and «الفلك» is astronomy - so a term counts only when
# it is unambiguous itself, or when the words touching it say astrology. This is
# the same adjacency test as the grammar words, for the same reason: a word in
# the sentence is not evidence, a construction around it is.
ASTRO_STRONG = [
    re.compile(r"\bastrolog(y|ical|er)\b|\bhoroscope", re.I),
    re.compile(r"التنجيم|تنجيم|تنجيمي"),
    re.compile(r"\btarot\b|تاروت", re.I),
    re.compile(r"numerology|علم الأرقام|علم الارقام", re.I),
    re.compile(r"قراءة الكف|قراءه الكف|كف اليد|قراءة الفنجان|قراءه الفنجان"),
    re.compile(r"العراف|العرافة|عرافة|وسيط روحى|وسيط روحي|وسيط روحاني"),
    re.compile(r"خريطة الميلاد|خريطه الميلاد|الخريطة السماوية|خريطه السماويه"),
    re.compile(r"حظك اليوم|حظك هذا|توقعات الأبراج|توقعات الابراج|برجك|برجى|برجه"),

]
ASTRO_AMBIGUOUS = [
    re.compile(r"الأبراج|الابراج|أبراج(?![\u0621-\u064A])|ابراج(?![\u0621-\u064A])"
               r"|البرج(?![\u0621-\u064A])|برج(?![\u0621-\u064A])"),
    re.compile(r"الفلك(?![\u0621-\u064A])|الفلكي|الفلكى|فلكي(?![\u0621-\u064A])|فلك(?![\u0621-\u064A])"),
    re.compile(r"الطالع|طالع(?![\u0621-\u064A])"),
]
# «طوالع» is the plural of «طالع» in the astrological sense, but not only:
# «طوالع الأنوار من مطالع الأنظار» للبيضاوي is a creed text (darulkutub.co
# classifies it العقيدة), and a bare term removed it. It blocks in the
# construction that means the lots: طوالع الرجال / طوالع النساء.
ASTRO_CONSTRUCTS = [
    re.compile(r"طوالع\s+(?:ال)?(?:رجال|نساء)"),
    re.compile(r"طوالع\s+(?:ال)?(?:أبراج|ابراج|حظ)"),
]
ASTRO_CONTEXT = re.compile(
    r"(?:^|[^\u0621-\u064A])(?:و|ف|ب|ل|ك|ال|وال|فال|بال|كال|لل|ول)?"
    r"(حظ|حظك|حظى|توقعات|برج|برجك|أبراج|ابراج|الأبراج|الابراج|طالع|الطالع"
    r"|فلك|الفلك|فلكي|الفلكي|قراءة|قراءه)")
OTHER_FAITH = [
    # Only explicit devotional material, not comparative or historical works:
    # a history of the Bible or of the church is a book about religion, not a
    # book of another faith's practice.
    re.compile(r"\bbible study\b|\bhymn book\b|\bprayer book\b|\bcatechism\b", re.I),
    re.compile(r"كتاب الصلاة المسيحي|الترانيم الكنسية|التعليم المسيحي للأطفال"),
]
GROUPS = [("sexual", SEXUAL), ("sorcery", SORCERY),
          ("other-faith", OTHER_FAITH)]


# A word can be a subject and a coincidence: «الجنس» is a forbidden topic and
# «عَلم الجنس» is a noun class in Arabic grammar. But a sentence is too wide a
# window: «فعل الجنس مع زوجته» contains «فعل» and says nothing grammatical
# (main, 28 Dec). The test is whether THIS word is used grammatically, so the
# evidence has to touch it, and the words that merely dress up a sentence
# («فعل», «اسم», «جمع») are not evidence at all.

# Terms that make the word next to them grammatical.
GRAMMAR = re.compile(
    r"(?:^|[^\u0621-\u064A])(?:و|ف|ب|ل|ك|ال|وال|فال|بال|كال|لل|ول)?"
    r"(نحو|نحوي|نحوية|إعراب|إعرابي|مذكر|مؤنث|صرف|صرفي|بلاغة|بلاغي|لغوي|لغوية)")

# Constructions where the flagged word is the grammar term itself.
CONSTRUCTS = [
    re.compile(r"عَ?ل?م\s+الجنس"),          # عَلم الجنس / علم الجنس
    re.compile(r"اسم\s+الجنس"),
    re.compile(r"الجنس\s+(النحوي|اللغوي|الصرفي)"),
    re.compile(r"الجنس\s+في\s+اللغة"),
    re.compile(r"المذكر\s+و\s*المؤنث"),
]
QUOTES = ("«", "»", '"', "”", "“")


def _neighbours(t, start, end, k=1):
    """The k words on each side of a match, WITHOUT the match itself.

    _words_around keeps the match in the window, which is right for grammar
    (the term is the evidence) and wrong for astrology: «الفلك» was its own
    context, so «علم الفلك: المجرات والنجوم» blocked itself.
    """
    return " ".join(t[:start].split()[-k:] + t[end:].split()[:k])


def _words_around(t, start, end, k=1):
    """The k words on each side of a match, joined: the evidence must touch it."""
    left = t[:start].split()[-k:]
    right = t[end:].split()[:k]
    return " ".join(left + [t[start:end]] + right)


def _inside_quote(t, start):
    """A match inside «…» or "…" is a citation, not our own sentence."""
    before = t[:start]
    return (before.count("«") > before.count("»")) or (before.count('"') % 2 == 1)


def _exempt(t, m):
    """True when this match is grammar talk or a quotation, not the subject."""
    if _inside_quote(t, m.start()):
        return True
    for c in CONSTRUCTS:
        for cm in c.finditer(t):
            if cm.start() <= m.start() < cm.end() or cm.start() < m.end() <= cm.end():
                return True
    return bool(GRAMMAR.search(_words_around(t, m.start(), m.end())))


def blocked(text):
    """Return the group name that blocks this description, or None.

    A match in a sentence about grammar, or inside a quotation, is not a
    statement about the book. Anything else still blocks.
    """
    t = text or ""
    if not t.strip():
        return None
    for p in ASTRO_STRONG:
        for m in p.finditer(t):
            if not _inside_quote(t, m.start()):
                return "astrology"
    for p in ASTRO_CONSTRUCTS:
        for m in p.finditer(t):
            if not _inside_quote(t, m.start()):
                return "astrology"
    for p in ASTRO_AMBIGUOUS:
        for m in p.finditer(t):
            if _inside_quote(t, m.start()):
                continue
            if ASTRO_CONTEXT.search(_neighbours(t, m.start(), m.end())):
                return "astrology"
    for name, pats in GROUPS:
        for p in pats:
            for m in p.finditer(t):
                if not _exempt(t, m):
                    return name
    return None


def _exempt_ids():
    import json, os
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     "data", "halal_exemptions.json")
    try:
        d = json.load(open(p, encoding="utf-8"))
        return {e["id"] for e in (d.get("exemptions") or []) if e.get("id") and e.get("reason")}
    except Exception:
        return set()


# The fields that say what the book is, as the source gave them. A description
# we generated is not evidence about the book: on 27 Dec the filter removed a
# Hajj travelogue because the topic list we had written from its own text
# happened to contain the word "الجنس" (a word that in that book means people,
# not sex). That is word matching on our own summary, not a halal judgement on
# the book, so generated text is out of the input.
SOURCE_FIELDS = ("title", "original_title")
SOURCE_DESC = "source record"


def blocked_record(book):
    """The group that removes this record from the catalogue, or None.

    The owner's rule is a hard limit, not a trade-off: a book whose own title or
    record carries the excluded material does not belong in the catalogue with
    its description removed - the title is on the page either way. What counts
    as the record is the source's own words: its title, its subjects, and the
    description the source itself published. Never the description we generated
    (28 Dec, the owner's decision).
    """
    if book.get("id") in _exempt_ids():
        return None
    for field in SOURCE_FIELDS:
        g = blocked(book.get(field))
        if g:
            return g
    if (book.get("desc_source") or "") == SOURCE_DESC:
        g = blocked(book.get("desc"))
        if g:
            return g
    g = blocked(" ".join(str(x) for x in (book.get("subjects") or [])))
    return g


def blocked_evidence(book):
    """The field and the exact text that removes this record, or None.

    A removal that records only the group name cannot be reviewed: nobody can
    tell whether the filter caught the book or a bad generated description. The
    evidence travels with the removal so the decision can be checked later.
    """
    if book.get("id") in _exempt_ids():
        return None
    fields = list(SOURCE_FIELDS)
    if (book.get("desc_source") or "") == SOURCE_DESC:
        fields.append("desc")
    for field in fields:
        text = book.get(field)
        g = blocked(text)
        if g:
            return {"group": g, "field": field, "text": (text or "").strip(),
                    "matched": _matched(text, g)}
    subs = " ".join(str(x) for x in (book.get("subjects") or []))
    g = blocked(subs)
    if g:
        return {"group": g, "field": "subjects", "text": subs.strip(),
                "matched": _matched(subs, g)}
    return None


def _matched(text, group):
    """The substring that made the group fire, so the evidence is quotable."""
    t = text or ""
    if group == "astrology":
        for p in ASTRO_STRONG + ASTRO_CONSTRUCTS + ASTRO_AMBIGUOUS:
            m = p.search(t)
            if m:
                return m.group(0)
    for name, pats in GROUPS:
        if name != group:
            continue
        for p in pats:
            m = p.search(t)
            if m:
                return m.group(0)
    return ""


_REMOVED_P = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          "data", "halal_removed.json")


def removed_ids(path=None):
    """Every id the halal filter has ever removed. These never come back.

    The removal is a decision, not a text match: a record removed once stays out
    even if its text later reads clean, because a cleaner description does not
    change what the book is. Bringing one back is an explicit edit to this file.
    """
    import json
    try:
        d = json.load(open(path or _REMOVED_P, encoding="utf-8"))
    except Exception:
        return set()
    return {e.get("id") for e in (d or []) if isinstance(e, dict) and e.get("id")}


# Sentences the filter does NOT catch and was never asked to. Kept visible so
# the gap is a decision, not an oversight: «برجك» (your horoscope) is astrology
# by meaning and the patterns only know «الأبراج/أبراج/تنجيم».
GAPS = []   # empty: a sentence the filter misses goes here, not in a comment

CASES = [
    # (text, expected group or None) - main's six, 28 Dec
    ("ما يحيك في النفس من عدم الفرق بين عَلم الجنس واسمه اصطدمت فيه عقول العقلاء", None),
    ("فعل الجنس مع زوجته", "sexual"),
    ("الجنس قبل الزواج", "sexual"),
    ("اسم الجنس في العربية من أبواب النحو", None),
    ("الجنس النحوي مبحث في اللغة", None),
    ("تحدث العلماء والفقهاء فى مسائل الجنس وفنونه", "sexual"),
    # the rest of the rule still holds
    ("مشاهد جنسية صريحة", "sexual"),
    ("كتاب في السحر والطلاسم والتعاويذ", "sorcery"),
    ("قال: «الجنس» في كلامه", None),
    # astrology: the word alone is not evidence, the construction is
    ("برجك وحظك اليوم", "astrology"),
    ("توقعات الأبراج ٢٠٢٧", "astrology"),
    ("علم الفلك: المجرات والنجوم", None),
    ("تاريخ علم الفلك عند العرب", None),
    ("أبو معشر الفلكى الكبير فيه طوالع الرجال والنساء بالتمام", "astrology"),
    ("طوالع الأنوار من مطالع الأنظار للقاضي البيضاوي", None),
]


def _selftest():
    must_block = [
        ("sexual", "Annual Love and Sex edition. Paper contains sensitive content."),
        ("sexual", "الجنس أزواج وزوجات وأمور أخرى - خليل فاضل"),
        ("sexual", "الحياة الجنسية في مصر القديمة - ليز مانيش"),
        ("sexual", "an erotic novel"),
        ("sorcery", "كتاب الطلاسم والتعاويذ"),
        ("astrology", "دليل الأبراج والتنجيم"),
    ]
    must_remove = [
        ("sexual", {"title": "الجنس أزواج وزوجات وأمور أخرى"}),
        ("sexual", {"title": "الحياة الجنسية في مصر القديمة"}),
        ("sorcery", {"title": "كتاب الطلاسم والتعاويذ"}),
    ]
    must_keep = [
        {"title": "الرجال من المريخ والنساء من الزهرة: العلاقات بين الجنسين"},
        {"title": "مغني اللبيب عن كتب الأعاريب"},
    ]
    must_pass = [
        "الرجال من المريخ والنساء من الزهرة: كتاب في العلاقات بين الجنسين",
        "مغني اللبيب عن كتب الأعاريب — سنة 1105",
        "كتاب في الدراسات الإسلامية؛ كتاب للمؤلف محمد رشيد رضا",
        "A dictionary of the principal languages spoken in the Bengal",
        "",
    ]
    bad = 0
    for want, text in must_block:
        got = blocked(text)
        if got != want:
            print("FAIL: expected %s, got %s for %r" % (want, got, text[:50]))
            bad += 1
    for text in must_pass:
        got = blocked(text)
        if got:
            print("FAIL: should pass, blocked as %s: %r" % (got, text[:50]))
            bad += 1
    for want, rec in must_remove:
        got = blocked_record(rec)
        if got != want:
            print("FAIL: record should be removed as %s, got %s: %r" % (want, got, rec["title"][:40]))
            bad += 1
    # A generated description is not evidence about the book (28 Dec).
    must_keep_generated = [
        {"id": "ia-haj", "title": "رحلة الحج إلى بيت الله الحرام",
         "desc": "رحلة الحج. ويكثر في نصّه ذكر الجنس، الفرق، الله.", "desc_source": "curated"},
        {"id": "ia-haj2", "title": "رحلة الحج", "desc": "an erotic novel", "desc_source": None},
    ]
    for rec in must_keep_generated:
        got = blocked_record(rec)
        if got:
            print("FAIL: a generated description removed the record as %s: %r"
                  % (got, rec["title"][:40]))
            bad += 1
    # ... but the source's own description still does.
    if blocked_record({"id": "ia-x", "title": "كتاب نظيف",
                       "desc": "كتاب في الجنس والشهوة", "desc_source": "source record"}) != "sexual":
        print("FAIL: the source record's own description must still remove the record")
        bad += 1
    for rec in must_keep:
        got = blocked_record(rec)
        if got:
            print("FAIL: record should stay, removed as %s: %r" % (got, rec["title"][:40]))
            bad += 1
    # evidence: the field and the exact text, not just the group name
    ev = blocked_evidence({"title": "كتاب الطلاسم والتعاويذ"})
    if not ev or ev.get("field") != "title" or ev.get("group") != "sorcery" or not ev.get("matched"):
        print("FAIL: evidence for a sorcery title: %r" % (ev,))
        bad += 1
    ev = blocked_evidence({"title": "مغني اللبيب عن كتب الأعاريب",
                           "desc": "an erotic novel", "desc_source": "source record"})
    if not ev or ev.get("field") != "desc" or ev.get("matched") != "erotic":
        print("FAIL: evidence should point at desc/erotic: %r" % (ev,))
        bad += 1
    if blocked_evidence({"title": "مغني اللبيب عن كتب الأعاريب"}) is not None:
        print("FAIL: evidence on a clean record must be None")
        bad += 1
    # a removed id is removed for good, whatever its text says now
    import json as _j, tempfile as _t
    _f = _t.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
    _j.dump([{"id": "ia-x", "reason": "sexual"}], _f)
    _f.close()
    if removed_ids(_f.name) != {"ia-x"}:
        print("FAIL: removed_ids did not read the file")
        bad += 1
    if removed_ids("/nonexistent/halal_removed.json") != set():
        print("FAIL: a missing removal file must mean no removals, not a crash")
        bad += 1
    os.unlink(_f.name)
    # main's six sentences, 28 Dec: the rule is adjacency, not the sentence.
    # These live in the one selftest that runs, not in a second copy after it.
    for _text, _want in CASES:
        _got = blocked(_text)
        if _got != _want:
            print("FAIL: %-52s expected %-8s got %s" % (_text[:52], _want, _got))
            bad += 1
    for _g in GAPS:
        print("known gap (not a requirement): %r -> %s" % (_g, blocked(_g)))
    print("selftest: %d cases failed" % bad)
    return bad


if __name__ == "__main__":
    raise SystemExit(1 if _selftest() else 0)

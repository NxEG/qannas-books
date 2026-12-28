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
ASTROLOGY = [
    re.compile(r"\bastrolog(y|ical|er)\b|\bhoroscope", re.I),
    re.compile(r"التنجيم|تنجيم|الأبراج|أبراج(?![\u0621-\u064A])|horoscope|astrolog"),
]
OTHER_FAITH = [
    # Only explicit devotional material, not comparative or historical works:
    # a history of the Bible or of the church is a book about religion, not a
    # book of another faith's practice.
    re.compile(r"\bbible study\b|\bhymn book\b|\bprayer book\b|\bcatechism\b", re.I),
    re.compile(r"كتاب الصلاة المسيحي|الترانيم الكنسية|التعليم المسيحي للأطفال"),
]
GROUPS = [("sexual", SEXUAL), ("sorcery", SORCERY),
          ("astrology", ASTROLOGY), ("other-faith", OTHER_FAITH)]


# A word can be a subject and a coincidence: «الجنس» is a forbidden topic and
# «علم الجنس» is a noun class in Arabic grammar; «العين» is an eye and a letter.
# A filter that flags the word alone will keep asking the same question in a new
# shape (28 Dec: the Hajj book was removed for «عدم الفرق بين علم الجنس»).
# Arabic attaches its prepositions and its article to the word: «واسمه»,
# «بالجمع», «للنحو». A boundary test that only allows a non-letter before the
# marker misses every one of those, which is how «علم الجنس واسمه» stayed
# flagged on the first try.
GRAMMAR = re.compile(
    r"(?:^|[^\u0621-\u064A])(?:و|ف|ب|ل|ك|ال|وال|فال|بال|كال|لل|ول)?"
    r"(نحو|نحوي|مذكر|مؤنث|قواعد|إعراب|إعرابي|جمع|مفرد|فعل|اسم|مبتدأ|خبر|"
    # No trailing boundary: the marker carries a pronoun often enough
    # («واسمه», «فعله», «جمعها») that requiring one missed the case this rule
    # was written for.
    r"مصطلح|اصطلاح|بلاغة|صرف)")
QUOTES = ("«", "»", '"', "”", "“")


def _sentence_around(t, start, end, span=160):
    """The sentence a match sits in, near enough to judge it."""
    left = t[max(0, start - span):start]
    right = t[end:end + span]
    cut = max(left.rfind(c) for c in ".!?؟؛\n")
    if cut != -1:
        left = left[cut + 1:]
    ends = [right.find(c) for c in ".!?؟؛\n" if right.find(c) != -1]
    if ends:
        right = right[:min(ends)]
    return left + t[start:end] + right


def _inside_quote(t, start):
    """A match inside «…» or "…" is a citation, not our own sentence."""
    before = t[:start]
    return (before.count("«") > before.count("»")) or (before.count('"') % 2 == 1)


def _exempt(t, m):
    """True when this match is grammar talk or a quotation, not the subject."""
    if _inside_quote(t, m.start()):
        return True
    return bool(GRAMMAR.search(_sentence_around(t, m.start(), m.end())))


def blocked(text):
    """Return the group name that blocks this description, or None.

    A match in a sentence about grammar, or inside a quotation, is not a
    statement about the book. Anything else still blocks.
    """
    t = text or ""
    if not t.strip():
        return None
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
    print("selftest: %d cases failed" % bad)
    return bad


if __name__ == "__main__":
    raise SystemExit(1 if _selftest() else 0)

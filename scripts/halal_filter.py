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


def blocked(text):
    """Return the group name that blocks this description, or None."""
    t = text or ""
    if not t.strip():
        return None
    for name, pats in GROUPS:
        for p in pats:
            if p.search(t):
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


def blocked_record(book):
    """The group that removes this record from the catalogue, or None.

    The owner's rule is a hard limit, not a trade-off: a book whose own title or
    record carries the excluded material does not belong in the catalogue with
    its description removed - the title is on the page either way. Five records
    left the catalogue on 27 Dec for this reason.
    """
    if book.get("id") in _exempt_ids():
        return None
    for field in ("title", "desc", "original_title"):
        g = blocked(book.get(field))
        if g:
            return g
    g = blocked(" ".join(str(x) for x in (book.get("subjects") or [])))
    return g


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
    for rec in must_keep:
        got = blocked_record(rec)
        if got:
            print("FAIL: record should stay, removed as %s: %r" % (got, rec["title"][:40]))
            bad += 1
    print("selftest: %d cases failed" % bad)
    return bad


if __name__ == "__main__":
    raise SystemExit(1 if _selftest() else 0)

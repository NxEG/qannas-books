# -*- coding: utf-8 -*-
"""Catalogue values, cleaned for a reader.

Source records carry catalogue syntax in their values: ".London ; Belfast ; New
York : Marcus Ward & Co" starts with a dot and separates with colons and
semicolons, and "Crane, Thomas, b. 1843? Houghton, Ellen Elizabeth, 1853-1922"
is two people glued together. None of that is information a reader wants, and
none of it belongs inside an Arabic sentence - the owner's rule, 28 Dec: raw
catalogue values live in the table, and prose says the year and nothing more.

The dates stay exactly as the source wrote them: "b. 1843?" is honest
uncertainty, not a typo to be tidied away.
"""
import re

_EDGES = " .,;:/|-\u2014\u060c"


def clean_val(v):
    t = " ".join(str(v or "").split())
    return t.strip(_EDGES)


def split_authors(a):
    t = " ".join(str(a or "").split())
    if not t:
        return []
    parts = re.split(r"(?<=[\d?])\s+(?=[A-Z][a-z])", t)
    return [p.strip(_EDGES) for p in parts if p.strip(_EDGES)]


_AR = str.maketrans("0123456789", "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669")


def ar_num(n):
    """A number as it is written inside Arabic prose.

    Latin digits in an Arabic sentence read as a different language mid-sentence
    ("يظهر في نصّ الكتاب 1 عنوانًا"). Every count that reaches a sentence goes
    through here.
    """
    return str(n).translate(_AR)


def looks_like_name(v, letters=2):
    """True when a value carries an actual word (two letters or more).

    A source row whose author or publisher is "444" or "1" is a defect in the
    row, not a name. The page and the rejected-register both ask this function,
    so the page cannot drop a field the register never records.
    """
    return bool(re.search(r"[^\W\d_]{%d,}" % letters, str(v or "")))


def ar_digits(t):
    """Digits translated, nothing else: for a zero-padded time like "٠١:٥١"."""
    return str(t).translate(_AR)


def ar_group(n):
    """A count as it is read in Arabic: Arabic-Indic digits, Arabic thousands mark.

    "144,544" beside "١٩٩٥" is two numbering systems on one page. Interface
    numbers are one system; a foreign identifier (an ISBN, an archive id, a URL)
    stays in Latin digits because that is what it is.
    """
    try:
        n = int(n)
    except Exception:
        return str(n)
    return ("{:,}".format(n).replace(",", "\u066c")).translate(_AR)


def _selftest():
    bad = 0
    if clean_val(".London ; Belfast ; New York : Marcus Ward & Co") != "London ; Belfast ; New York : Marcus Ward & Co":
        print("FAIL: a leading dot survived")
        bad += 1
    got = split_authors("Crane, Thomas, b. 1843? Houghton, Ellen Elizabeth, 1853-1922")
    if got != ["Crane, Thomas, b. 1843?", "Houghton, Ellen Elizabeth, 1853-1922"]:
        print("FAIL: two authors not split: %r" % (got,))
        bad += 1
    if split_authors("Crane, Thomas, b. 1843?") != ["Crane, Thomas, b. 1843?"]:
        print("FAIL: one author was split")
        bad += 1
    if ar_num(1) != "\u0661" or ar_num(1882) != "\u0661\u0668\u0668\u0662":
        print("FAIL: ar_num did not convert digits")
        bad += 1
    if ar_group(144544) != "\u0661\u0664\u0664\u066c\u0665\u0664\u0664":
        print("FAIL: ar_group: %r" % ar_group(144544))
        bad += 1
    if clean_val("") != "" or split_authors("") != []:
        print("FAIL: empty value")
        bad += 1
    print("values selftest: %d cases failed" % bad)
    return bad


if __name__ == "__main__":
    raise SystemExit(1 if _selftest() else 0)

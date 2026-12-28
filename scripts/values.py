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
    if clean_val("") != "" or split_authors("") != []:
        print("FAIL: empty value")
        bad += 1
    print("values selftest: %d cases failed" % bad)
    return bad


if __name__ == "__main__":
    raise SystemExit(1 if _selftest() else 0)

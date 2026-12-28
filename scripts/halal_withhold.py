# -*- coding: utf-8 -*-
"""Withhold a description the filter excludes, instead of removing the book.

The owner's rule, 28 Dec: the halal filter removes a *record* only on the
source's own fields (title, subjects, the source record's description). The
words we generate are not evidence about the book, so when one of them trips the
filter the description is withheld - the page shows no description - and the
book stays in the catalogue.

Two stores say what a page shows: `desc` on the record and `about` in
content.json. Both are covered here, in one place, so a page cannot read the one
that was not cleaned.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import halal_filter  # noqa: E402


def withhold(books, content, probe=None):
    """Clear every description the filter excludes. Returns [(id, which)]."""
    probe = probe or halal_filter.blocked
    out = []
    for b in books:
        t = b.get("desc") or ""
        if t.strip() and probe(t):
            out.append((b.get("id"), "desc"))
            b["desc"] = ""
            b["desc_source"] = None
    for k, c in list((content or {}).items()):
        if isinstance(c, dict) and (c.get("about") or "").strip() and probe(c["about"]):
            out.append((k, "about"))
            c["about"] = ""
    return out


def _selftest():
    bad = 0
    books = [
        {"id": "a", "desc": "an erotic novel", "desc_source": "curated"},
        {"id": "b", "desc": "كتاب في الفقه", "desc_source": "curated"},
        {"id": "c", "desc": "", "desc_source": None},
    ]
    content = {"a": {"about": "كتاب الطلاسم والتعاويذ"}, "b": {"about": "مقدمة في النحو"}}
    got = withhold(books, content)
    if [x[0] for x in got] != ["a", "a"]:
        print("FAIL: expected the two excluded texts withheld, got %r" % (got,))
        bad += 1
    if books[0]["desc"] or books[0]["desc_source"] is not None:
        print("FAIL: a withheld desc was left on the record")
        bad += 1
    if content["a"]["about"]:
        print("FAIL: a withheld about was left in content")
        bad += 1
    if books[1]["desc"] != "كتاب في الفقه" or content["b"]["about"] != "مقدمة في النحو":
        print("FAIL: a clean description was touched")
        bad += 1
    if books[2]["desc"] != "":
        print("FAIL: an empty description changed")
        bad += 1
    print("halal_withhold selftest: %d cases failed" % bad)
    return bad


if __name__ == "__main__":
    raise SystemExit(1 if _selftest() else 0)

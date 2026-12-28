# -*- coding: utf-8 -*-
"""Withdraw every description that repeats its own title.

The rule the owner set: a description describes the book, or it is not there.
27 Dec: 2,751 records carried a "book text" description whose shape was
"<العنوان>، من مطبوعات القرن التاسع عشر. ومن موضوعاته الا، وان، عله." and the
pages showed a parallel store, content.json's `about`, built the same way -
title, year, publisher, then the four commonest words in the scan, which are
almost always stopwords. A 20-record sample read 20/20 template, 0 describing.

This pass reads both stores the pages read and removes what the guard
(desc_echo.py) rejects, then records what went and why. It refuses to write when
the rule matches nothing: a pass that removes zero records has not cleaned
anything, it has failed to look.

    python3 scripts/fix_descriptions.py            # report only
    python3 scripts/fix_descriptions.py --apply    # write
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import desc_echo as de  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")


def load(name, default):
    path = os.path.join(D, name)
    try:
        return json.load(open(path, encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        print("cannot read %s: %s" % (name, e))
        return default


def main(argv):
    apply = "--apply" in argv
    books = load("books.json", None)
    descs = load("descriptions.json", None)
    content = load("content.json", None)
    if not books or not descs or not content:
        print("REFUSING: books.json, descriptions.json or content.json is empty")
        return 2
    titles = {b["id"]: (b.get("title") or b.get("original_title") or "") for b in books}
    # A record held out of books.json is still a record with a title: without it
    # the echo test compares against an empty string and passes everything.
    try:
        for _h in (load("held_records.json", []) or []):
            if _h.get("id") and _h["id"] not in titles:
                titles[_h["id"]] = _h.get("title") or _h.get("original_title") or ""
    except Exception:
        pass

    gone_desc, gone_about = [], []
    for rid in list(descs):
        rec = descs[rid]
        text = (rec.get("text") if isinstance(rec, dict) else rec) or ""
        if de.is_template(titles.get(rid, ""), text):
            gone_desc.append({"id": rid,
                              "source": (rec.get("source") if isinstance(rec, dict) else None),
                              "text": text[:300]})
            if apply:
                del descs[rid]
    for rid, rec in (content or {}).items():
        if not isinstance(rec, dict):
            continue
        about = rec.get("about") or ""
        if isinstance(about, dict):   # an entry that kept its own source object
            about = about.get("text") or ""
        if de.is_template(titles.get(rid, ""), about):
            gone_about.append({"id": rid, "about": about[:300]})
            if apply:
                rec["about"] = ""

    print("withdrawn from descriptions.json (the record's desc): %d" % len(gone_desc))
    print("withdrawn from content.json about (the page's lede): %d" % len(gone_about))
    if not gone_desc and not gone_about:
        print("REFUSING: the rule matched nothing - a pass that removes zero has not looked")
        return 2
    if apply:
        json.dump(descs, open(os.path.join(D, "descriptions.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=0)
        json.dump(content, open(os.path.join(D, "content.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=0)
        json.dump({"at": "2026-12-27", "rule": "description must describe the book, not repeat its title",
                   "desc": gone_desc, "about": gone_about},
                  open(os.path.join(D, "desc_withdrawn.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=0)
        print("written: descriptions.json, content.json, desc_withdrawn.json")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

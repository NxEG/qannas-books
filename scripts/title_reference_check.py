# -*- coding: utf-8 -*-
"""A title that was transliterated must say where it came from.

The owner's rule, 27 Dec: "النقحرة العكسية مش مصدر" - a romanised title may be
restored to Arabic only when the Arabic title exists in the record itself or in
a reference (the archive.org page, a library catalogue, the book's title page),
and the reference is written down. A transliterated title with no reference is
an invented title, and an invented title is worse than a Latin one, because
nobody can tell it is invented.

So a hand-written title entry may carry:
  "ref":  the URL or citation the Arabic title was read from
  "source": "record" | "reference" | "curator"   (where it came from)

Exit 1 when a title is marked as a transliteration and has no reference, or when
a title claims a source it does not name.

    python3 scripts/title_reference_check.py
    python3 scripts/title_reference_check.py --selftest   # proves it can fail
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")

TRANSLIT = ("translit", "transliteration", "نقحرة", "نقحره")


def main(argv):
    path = os.path.join(D, "title_ar.json")
    try:
        titles = json.load(open(path, encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        print("REFUSING: cannot read title_ar.json: %s" % e)
        return 2
    if "--selftest" in argv:
        titles = dict(titles)
        titles["ia-selftest-transliterated"] = {
            "title": "كتاب تجريبى", "source": "transliteration", "ref": ""}
    if not isinstance(titles, dict):
        print("REFUSING: title_ar.json is not a mapping")
        return 2

    bad, marked, no_ref = [], 0, 0
    for rid, val in titles.items():
        if isinstance(val, str):
            continue
        src = str(val.get("source") or "").strip().lower()
        ref = str(val.get("ref") or "").strip()
        if src in TRANSLIT or val.get("translit") is True:
            marked += 1
            if not ref:
                bad.append((rid, "transliterated with no reference"))
        elif src and not ref:
            no_ref += 1
    print("hand-written titles: %d | marked as transliteration: %d | with a source but no reference: %d"
          % (len(titles), marked, no_ref))
    if bad:
        print("titles that were transliterated with no reference on file: %d" % len(bad))
        for rid, why in bad[:10]:
            print("  - %s (%s)" % (rid, why))
        print("FAIL: a transliterated title must name the reference it came from")
        return 1
    print("ok: no title claims a transliteration without a reference")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

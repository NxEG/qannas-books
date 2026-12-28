# -*- coding: utf-8 -*-
"""Register the fields the page refuses to print, with their reason.

A field the page drops in silence is worse than a wrong value: the batch line
then says "converted" for a record whose author never made it onto the page.
Every drop is written here with the id, the field, the raw value and the
reason, and the batch counters read this file instead of guessing.

  python scripts/field_rejects.py           write data/rejected_fields.json
  python scripts/field_rejects.py --check   fail when the file is stale
"""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from values import looks_like_name

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")
OUT = os.path.join(D, "rejected_fields.json")

REASON = {
    "author": "حقل المؤلف في السجل قيمته رقم أو علامات، مش اسم",
    "publisher": "حقل الناشر في السجل قيمته رقم أو علامات، مش اسم",
}


def collect(books):
    rows = []
    for b in books:
        for field in ("author", "publisher"):
            raw = (b.get(field) or "").strip()
            if not raw or looks_like_name(raw):
                continue
            rows.append({"id": b["id"], "slug": b.get("slug") or b["id"],
                         "field": field, "value": raw[:60], "reason": REASON[field]})
    rows.sort(key=lambda r: (r["id"], r["field"]))
    return rows


def main():
    books = json.load(open(os.path.join(D, "books.json"), encoding="utf-8"))
    rows = collect(books)
    if "--check" in sys.argv:
        try:
            old = json.load(open(OUT, encoding="utf-8")).get("entries", [])
        except Exception:  # noqa: BLE001
            old = None
        if old != rows:
            print("rejected_fields.json is stale: %s rows now, %s recorded"
                  % (len(rows), "none" if old is None else len(old)))
            return 1
        print("ok: %s dropped fields registered" % len(rows))
        return 0
    json.dump({"note": "Fields the page refuses to print, with the reason. "
                       "Read by the batch counters: a dropped field is a rejected "
                       "field, not a converted one.",
               "count": len(rows), "entries": rows},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("registered %s dropped fields" % len(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())

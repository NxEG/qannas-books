# -*- coding: utf-8 -*-
"""Stop a book page from telling search engines it is a copy of another book.

data/canonical_map.json points one record's rel=canonical at another record.
That is right for two copies of one work and wrong for two different works: the
page stays online but Google drops it as a duplicate, so the book stops
appearing without anyone noticing a 404.

Input: data/unmap_canonical.json — a list of slugs whose mapping is wrong. Each
slug's record id is removed from canonical_map.json, and the page is built with
its own canonical again. Safe to run twice.
"""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")
books = json.load(open(os.path.join(D, "books.json"), encoding="utf-8"))
cm = json.load(open(os.path.join(D, "canonical_map.json"), encoding="utf-8"))
targets = json.load(open(os.path.join(D, "unmap_canonical.json"), encoding="utf-8"))
by_slug = {b["slug"]: b for b in books}

removed = missing = 0
for slug in targets:
    b = by_slug.get(slug)
    if not b:
        missing += 1
        continue
    if b["id"] in cm:
        del cm[b["id"]]
        removed += 1

json.dump(cm, open(os.path.join(D, "canonical_map.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=0)
print("canonical mappings removed: %d | slug not found: %d | entries left: %d"
      % (removed, missing, len(cm)))

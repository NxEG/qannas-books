# -*- coding: utf-8 -*-
"""A record may not claim a description it does not have.

3,159 records carried desc_source="source record" with an empty description on
27 Dec: the page said the description came from the record, and there was no
description. That is worse than a blank, because a blank is visible and a false
label hides it.

Exit 1 with the count when any record breaks the rule.
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
books = json.load(open(os.path.join(ROOT, "data", "books.json"), encoding="utf-8"))

bad = [b for b in books
       if (b.get("desc_source") or "").strip() and not (b.get("desc") or "").strip()]
print("records claiming a description they do not have: %d" % len(bad))
for b in bad[:10]:
    print("  - %s | desc_source=%s | desc=%r" % (b.get("id"), b.get("desc_source"), b.get("desc")))
if bad:
    print("FAIL: a label may not claim a description that is not there")
    sys.exit(1)
print("ok: every desc_source has a description under it")

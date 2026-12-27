# -*- coding: utf-8 -*-
"""No published description may carry what the owner's filter excludes.

Runs on data/books.json after the build, so it sees exactly what the site will
publish. Exits 1 with the offending ids when a description is sexual, sorcery,
astrology or other-faith devotional material, or when one description is used
verbatim on more than one record.
"""
import json, os, sys, collections

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import halal_filter

ROOT = os.path.dirname(HERE)
books = json.load(open(os.path.join(ROOT, "data", "books.json"), encoding="utf-8"))

bad = [(b.get("id"), halal_filter.blocked_record(b))
       for b in books if halal_filter.blocked_record(b)]
counts = collections.Counter((b.get("desc") or "").strip() for b in books
                             if (b.get("desc") or "").strip())
dupes = [(b.get("id"), (_b := (b.get("desc") or "").strip())[:60], counts[_b])
         for b in books if (_b := (b.get("desc") or "").strip()) and counts[_b] > 1]

print("records blocked by the halal filter (title, description or subjects): %d" % len(bad))
for i, g in bad[:10]:
    print("  - %s | %s" % (i, g))
print("descriptions used verbatim on more than one record: %d records in %d texts"
      % (len(dupes), len({d for _, d, _ in dupes})))
for i, d, n in dupes[:5]:
    print("  - %s | x%d | %s" % (i, n, d))
if bad or dupes:
    print("FAIL: a description the filter excludes, or one shared by several records")
    sys.exit(1)
print("ok: no excluded description and no shared description")

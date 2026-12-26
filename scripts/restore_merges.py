# -*- coding: utf-8 -*-
"""Undo merges that dedupe made on a generated title.

December 2026: 49 records whose title this project generated itself («... — بلا
بيانات عنوان في السجل») were merged into unrelated books, because every one of
them produced the same empty key. Each of those records is a book with its own
archive.org identifier; merging it away replaced its page with a redirect to a
different book.

dedupe no longer merges on a generated title. This script puts the records back:
the record returns to data/books.json, its redirect line leaves
data/url_redirects.json, and the next build gives it its own page again.

Input: data/restore_candidates.json (old slug, new slug, the record as it stood
before the merge). Safe to run twice: a record already in books.json is skipped.
"""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")
BOOKS = os.path.join(D, "books.json")
REDIR = os.path.join(D, "url_redirects.json")
CAND = os.path.join(D, "restore_candidates.json")

books = json.load(open(BOOKS, encoding="utf-8"))
red = json.load(open(REDIR, encoding="utf-8"))
cand = json.load(open(CAND, encoding="utf-8"))
have = {b["id"] for b in books}

restored = skipped = unredirected = 0
for c in cand:
    r = c["record"]
    if r["id"] not in have:
        books.append(r)
        have.add(r["id"])
        restored += 1
    else:
        skipped += 1
    if c["old"] in red:
        del red[c["old"]]
        unredirected += 1

json.dump(books, open(BOOKS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump(red, open(REDIR, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("restored: %d | already present: %d | redirect lines removed: %d | books now: %d | redirects now: %d"
      % (restored, skipped, unredirected, len(books), len(red)))

# -*- coding: utf-8 -*-
"""A record that leaves the catalogue must leave a redirect behind.

GitHub Pages cannot answer 301, so 404.html carries a map from an old page to
the live one. This gate refuses to publish when an id that was once published is
gone from the catalogue and has no line in that map.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")


def slugify(s):
    s = re.sub(r"[^a-z0-9\-]+", "-", (s or "").lower())
    return re.sub(r"-{2,}", "-", s).strip("-")[:90] or "book"


def load(name, default):
    try:
        return json.load(open(os.path.join(DATA, name), encoding="utf-8"))
    except Exception:
        return default


def main():
    books = load("books.json", [])
    pub = load("published_ids.json", {})
    redir = load("url_redirects.json", {})
    # What a reader loses is a URL, and the URL is the slug, not the id. An id
    # whose spelling changed (capital letters, underscores) but whose slug did
    # not has not lost anything: the page is still at the same address.
    live_ids = {b["id"] for b in books}
    live_slugs = {b.get("slug") or slugify(b["id"]) for b in books}
    gone = {i: s for i, s in pub.items() if s not in live_slugs}
    renamed = {i: s for i, s in pub.items() if i not in live_ids and s in live_slugs}
    missing = {i: s for i, s in gone.items() if s not in redir}
    print("published ids remembered: %d | live: %d | gone: %d | with a redirect: %d"
          % (len(pub), len(live_ids), len(gone), len(gone) - len(missing)))
    print("ids renamed but the URL is unchanged: %d" % len(renamed))
    if missing:
        print("FAIL: %d page(s) left the catalogue with no redirect:" % len(missing))
        for i, s in list(missing.items())[:20]:
            print("  %s -> %s" % (i, s))
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())

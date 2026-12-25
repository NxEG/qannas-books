# -*- coding: utf-8 -*-
"""A record that leaves the catalogue must leave a redirect behind.

GitHub Pages cannot answer 301, so 404.html carries a map from an old page to
the live one. This gate refuses to publish when an id that was once published is
gone from the catalogue and has no line in that map.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")


def load(name, default):
    try:
        return json.load(open(os.path.join(DATA, name), encoding="utf-8"))
    except Exception:
        return default


def main():
    books = load("books.json", [])
    pub = load("published_ids.json", {})
    redir = load("url_redirects.json", {})
    live = {b["id"] for b in books}
    gone = {i: s for i, s in pub.items() if i not in live}
    missing = {i: s for i, s in gone.items() if s not in redir}
    print("published ids remembered: %d | live: %d | gone: %d | with a redirect: %d"
          % (len(pub), len(live), len(gone), len(gone) - len(missing)))
    if missing:
        print("FAIL: %d page(s) left the catalogue with no redirect:" % len(missing))
        for i, s in list(missing.items())[:20]:
            print("  %s -> %s" % (i, s))
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())

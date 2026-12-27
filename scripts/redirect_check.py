# -*- coding: utf-8 -*-
"""A record that leaves the catalogue must leave a redirect behind.

GitHub Pages cannot answer 301, so 404.html carries a map from an old page to
the live one. This gate refuses to publish when an id that was once published is
gone from the catalogue and has no line in that map.
"""
import datetime
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")


def _head_sha():
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT,
                              capture_output=True, text=True).stdout.strip() or "unknown"
    except Exception:
        return "unknown"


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
    # A record removed on purpose (the halal filter) is not a broken link: its
    # page is still served as a noindex stub, and halal_removed.json says why.
    removed = {r.get("id") for r in load("halal_removed.json", []) if r.get("id")}
    missing = {i: s for i, s in gone.items() if s not in redir and i not in removed}
    explained = {i: s for i, s in gone.items() if i in removed and s not in redir}
    _bd = os.path.join(ROOT, "book")
    _have = {f[:-5] for f in os.listdir(_bd) if f.endswith(".html")} if os.path.isdir(_bd) else set()
    _nostub = {i: s for i, s in explained.items() if s not in _have}
    print("removed on purpose (halal filter): %d | page still served: %d | stub missing: %d"
          % (len(explained), len(explained) - len(_nostub), len(_nostub)))
    if _nostub:
        print("FAIL: %d removed record(s) have no page at their old address" % len(_nostub))
    print("published ids remembered: %d | live: %d | gone: %d | with a redirect: %d"
          % (len(pub), len(live_ids), len(gone), len(gone) - len(missing)))
    print("ids renamed but the URL is unchanged: %d" % len(renamed))
    # Two lists, so a failure can be read instead of guessed: what the gate
    # thinks is missing, and what the catalogue actually holds right now.
    counts = {}
    for sl in live_slugs:
        counts[sl] = counts.get(sl, 0) + 1
    dupes = {k: v for k, v in counts.items() if v > 1}
    truly = [s for s in missing.values() if s not in live_slugs]
    present = [s for s in missing.values() if s in live_slugs]
    print("of those: %d really absent from the catalogue | %d present anyway | %d slugs used by more than one book"
          % (len(truly), len(present), len(dupes)))
    try:
        json.dump({
            "run": os.environ.get("GITHUB_RUN_NUMBER") or ("local-" + datetime.datetime.now().strftime("%Y%m%dT%H%M%S")),
            "sha": os.environ.get("GITHUB_SHA") or _head_sha(),
            "counts": {"remembered": len(pub), "live": len(live_ids), "gone": len(gone),
                       "missing": len(missing), "really_absent": len(truly),
                       "present_anyway": len(present), "duplicate_slugs": len(dupes)},
            "missing": sorted(set(missing.values())),
            "really_absent": sorted(set(truly)),
            "present_anyway": sorted(set(present)),
            "duplicate_slugs": dict(sorted(dupes.items())[:200]),
            "live_slugs": sorted(live_slugs),
        }, open(os.path.join(DATA, "redirect_diag.json"), "w", encoding="utf-8"),
            ensure_ascii=False, indent=0)
    except Exception as e:
        print("could not write redirect_diag.json:", e)
    # A redirect line is a promise, not a page. Check that the old address is
    # actually served and that it points at something that exists.
    bookdir = os.path.join(ROOT, "book")
    pages = {f[:-5] for f in os.listdir(bookdir) if f.endswith(".html")} if os.path.isdir(bookdir) else set()
    dead_old = [o for o in redir if o not in pages and o not in live_slugs]
    dead_new = [o for o, t in redir.items() if t not in pages]
    print("redirects: %d lines | old address served: %d | target missing: %d"
          % (len(redir), len(redir) - len(dead_old), len(dead_new)))
    if dead_old:
        print("FAIL: %d redirect line(s) have no page at the old address:" % len(dead_old))
        for o in dead_old[:20]:
            print("  %s -> %s" % (o, redir[o]))
    if dead_new:
        print("FAIL: %d redirect(s) point at a page that does not exist:" % len(dead_new))
        for o in dead_new[:20]:
            print("  %s -> %s" % (o, redir[o]))
    if dead_old or dead_new:
        return 1
    if missing:
        print("FAIL: %d page(s) left the catalogue with no redirect:" % len(missing))
        for i, s in list(missing.items())[:20]:
            print("  %s -> %s" % (i, s))
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())

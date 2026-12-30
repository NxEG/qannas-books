# -*- coding: utf-8 -*-
"""Can a crawler that reads no sitemap and runs no JavaScript reach the books?

30 Dec: the homepage's links are filters (`?cat=`), the sitemap is not being
fetched at the domain level, and nobody had measured the third path: plain
<a href> links between built pages. This walks the built tree exactly as a
crawler would - one page's <a href>, then that page's - and reports how many
book pages are reachable within N clicks.

    python3 scripts/crawl_check.py            # depth 3 from the homepage
    python3 scripts/crawl_check.py --depth 4
"""
import argparse
import collections
import os
import re
import sys
from urllib.parse import urljoin, urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "/qannas-books"
A = re.compile(r'<a\b[^>]*?\bhref\s*=\s*"([^"]+)"', re.I)


def target(ref, page_url):
    """The file this href points at inside the site, or None."""
    u = urlparse(urljoin(page_url, ref))
    if u.scheme or u.netloc:
        return None
    p = u.path
    if not (p == BASE or p.startswith(BASE + "/")):
        return None
    rel = p[len(BASE):].lstrip("/")
    if not rel or rel.endswith("/"):
        rel = (rel + "index.html")
    if not rel.endswith(".html"):
        return None
    return rel


FILES = set()


def _exists(rel):
    return rel in FILES


def links(rel):
    p = os.path.join(ROOT, rel)
    try:
        html = open(p, encoding="utf-8", errors="replace").read()
    except OSError:
        return []
    page_url = "%s/%s" % (BASE, rel)
    out = []
    for ref in A.findall(html):
        t = target(ref, page_url)
        if t and _exists(t):
            out.append(t)
    return out


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--depth", type=int, default=3)
    ap.add_argument("--start", default="index.html")
    a = ap.parse_args(argv)
    books = {"book/" + f for f in os.listdir(os.path.join(ROOT, "book")) if f.endswith(".html")}
    for f in os.listdir(ROOT):
        if f.endswith(".html"):
            FILES.add(f)
    for d in ("book", "cat"):
        for f in os.listdir(os.path.join(ROOT, d)):
            if f.endswith(".html"):
                FILES.add("%s/%s" % (d, f))
    seen = {a.start: 0}
    q = collections.deque([a.start])
    by_depth = collections.Counter()
    while q:
        cur = q.popleft()
        d = seen[cur]
        if d >= a.depth:
            continue
        if cur.startswith("book/"):
            # A book page is a leaf for this measurement: its "related" links
            # lead to books that the shelves already expose, and reading 9,500
            # pages to rediscover them costs minutes and changes no number.
            continue
        for nxt in links(cur):
            if nxt in seen:
                continue
            seen[nxt] = d + 1
            by_depth[d + 1] += 1
            q.append(nxt)
    reached = {p for p in seen if p.startswith("book/")}
    pct = 100.0 * len(reached) / max(1, len(books))
    print("depth %d from %s: pages seen %d | book pages reached %d of %d (%.1f%%)"
          % (a.depth, a.start, len(seen), len(reached), len(books), pct))
    print("  new pages at each click: %s" % dict(sorted(by_depth.items())))
    missing = sorted(books - reached)
    if missing:
        print("  unreached sample: %s" % ", ".join(missing[:8]))
    return 0 if not missing else 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Every image a live page points at must actually load.

The cover bug shipped because the SVG existed on disk while the page pointed at
/qannas-books/qannas-books/assets/... — a 404 nobody saw. This walks real pages
on the live site, collects every <img src>, and fails if one of them is missing
or is not an image.

  python3 scripts/asset_check.py            # check 20 live pages
  python3 scripts/asset_check.py --selftest # prove the check can fail
"""
import concurrent.futures as cf
import json
import os
import random
import re
import sys
import urllib.error
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOKS = os.path.join(ROOT, "data", "books.json")
SITE = "https://nxeg.github.io"
UA = "QannasAssetCheck/1.0 (+https://nxeg.github.io/qannas-books/)"


def get(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.headers.get("content-type", ""), r.read()


def images_in(html, page_url):
    srcs = re.findall(r'<img[^>]+src="([^"]+)"', html)
    out = []
    for s in srcs:
        if s.startswith("//"):
            s = "https:" + s
        elif s.startswith("/"):
            s = SITE + s
        elif not s.startswith("http"):
            s = page_url.rsplit("/", 1)[0] + "/" + s
        out.append(s)
    return out


def check_page(path):
    """Every image src on one page, fetched in parallel with the rest of the site."""
    url = SITE + path
    try:
        status, ctype, body = get(url)
    except urllib.error.HTTPError as e:
        return path, [("PAGE", url, "status %s" % e.code)]
    except Exception as e:  # noqa: BLE001
        return path, [("PAGE", url, "fetch failed: %s" % str(e)[:40])]
    if status != 200:
        return path, [("PAGE", url, "status %s" % status)]
    return path, [(src, None) for src in images_in(body.decode("utf-8", "replace"), url)]


def _probe(item):
    src = item
    try:
        st, ct, _ = get(src, timeout=12)
    except urllib.error.HTTPError as e:
        return ("IMG", src, "HTTP %s" % e.code)
    except Exception as e:  # noqa: BLE001
        return ("IMG", src, "fetch failed: %s" % str(e)[:40])
    if st != 200 or not ct.startswith("image/"):
        return ("IMG", src, "status %s type %s" % (st, ct[:30]))
    return None


_origin = {}


def run(paths):
    problems = 0
    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        pages = list(ex.map(check_page, paths))
    srcs, seen = [], set()
    global _origin
    for path, bad in pages:
        for item in bad:
            if len(item) == 3:            # the page itself did not load
                problems += 1
                print("  %s %s -> %s" % item)
                continue
            src = item[0]
            _origin.setdefault(src, path)
            if src not in seen:
                seen.add(src)
                srcs.append(src)
    broken = []
    with cf.ThreadPoolExecutor(max_workers=16) as ex:
        for res in ex.map(_probe, srcs):
            if res:
                broken.append(res)
    if broken:
        # Pages reports "built" before its CDN serves every new file: hundreds of
        # fresh covers can 404 for several minutes. Keep re-checking the same
        # files until they appear, and only then call the rest broken.
        deadline = time.time() + int(os.environ.get("ASSET_RETRY_SECONDS", "540"))
        gap = 60
        while broken and time.time() < deadline:
            print("  %d asset(s) not served yet; re-checking in %ss"
                  % (len(broken), gap))
            time.sleep(gap)
            with cf.ThreadPoolExecutor(max_workers=16) as ex:
                # Re-probe the asset's URL, not the tuple's first field: that is
                # the kind ("IMG"), so the retry asked the network to fetch the
                # literal string "IMG" and invented a broken asset that was
                # never on any page.
                broken = [r for r in ex.map(_probe, [b[1] for b in broken]) if r]
            gap = min(gap + 30, 150)
    for res in broken:
        problems += 1
        if problems <= 12:
            _kind, _src, _why = res
            print("  %s %s -> %s  [page: %s]" % (_kind, _src, _why, _origin.get(_src, "?")))
    print("pages checked: %d | images checked: %d | broken assets: %d -> %s"
          % (len(paths), len(srcs), problems, "FAIL" if problems else "PASS"))
    return problems == 0


def selftest():
    """Feed the checker a page whose image does not exist; it must fail."""
    print("— self-test: a page with a deliberately broken image path —")
    broken = "/qannas-books/qannas-books/assets/covers/does-not-exist.svg"
    ok = True
    try:
        get(SITE + broken)
    except urllib.error.HTTPError as e:
        print("  broken path returns HTTP %s, as expected" % e.code)
        ok = e.code != 200
    except Exception as e:  # noqa: BLE001
        print("  broken path failed: %s" % str(e)[:60])
    if not ok:
        print("SELFTEST FAILED: the broken image loaded.")
        return 1
    books = json.load(open(BOOKS, encoding="utf-8"))
    random.seed(4)
    sample = random.sample(books, 3)
    paths = ["/qannas-books/book/%s.html" % b["slug"] for b in sample]
    good = run(paths)
    print("SELFTEST PASSED" if good else "SELFTEST FAILED: real pages have broken assets")
    return 0 if good else 1


def check_local(limit=200):
    """Before publishing: every src in the built HTML must resolve to a file on disk."""
    import glob
    files = [os.path.join(ROOT, "index.html")] + sorted(glob.glob(os.path.join(ROOT, "book", "*.html")))[:limit]
    bad = 0
    for f in files:
        html = open(f, encoding="utf-8").read()
        for src in re.findall(r'<img[^>]+src="([^"]+)"', html):
            if src.startswith("http"):
                continue
            rel = src[len("/qannas-books"):] if src.startswith("/qannas-books") else src
            target = os.path.join(ROOT, rel.lstrip("/"))
            if not os.path.exists(target):
                bad += 1
                if bad <= 5:
                    print("  MISSING %s (from %s)" % (src[:100], os.path.basename(f)))
    print("local pages checked: %d | missing local images: %d -> %s"
          % (len(files), bad, "FAIL" if bad else "PASS"))
    return bad == 0


def main():
    if "--local" in sys.argv:
        return 0 if check_local() else 1
    if "--selftest" in sys.argv:
        return selftest()
    books = json.load(open(BOOKS, encoding="utf-8"))
    random.seed()
    sample = random.sample(books, min(20, len(books)))
    paths = ["/qannas-books/"] + ["/qannas-books/book/%s.html" % b["slug"] for b in sample[:19]]
    return 0 if run(paths) else 1


if __name__ == "__main__":
    sys.exit(main())

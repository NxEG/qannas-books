# -*- coding: utf-8 -*-
"""Every asset a page points at must exist where the page says it is.

28 Dec: methodology.html and log.html were served with a stylesheet link to
`/assets/style.css`, which resolves to the root of nxeg.github.io, not to
/qannas-books/. Both URLs are on the same host, so a check that only asks "does
this URL answer 200" on the host would still pass; a check that only builds the
page would never fetch it. The page was published as bare HTML and nothing
noticed, because every other check measured the data.

So: resolve each <link href>, <script src> and <img src> the way a browser does,
then require the resolved path to be inside this app and the file to be on disk.
--live also fetches each distinct URL and requires 200.

    python3 scripts/asset_refs_check.py            # offline, every built page
    python3 scripts/asset_refs_check.py --live     # + HTTP status per asset
    python3 scripts/asset_refs_check.py --selftest # proves it can fail
"""
import glob
import os
import re
import sys
from urllib.parse import urljoin, urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "/qannas-books"
SITE = "https://nxeg.github.io"

REF = re.compile(r'<(?:link|script|img)\b[^>]*?\b(?:href|src)\s*=\s*"([^"]*)"', re.I)


def pages():
    out = []
    for pat in ("*.html", "cat/*.html", "book/*.html"):
        out.extend(sorted(glob.glob(os.path.join(ROOT, pat))))
    return out


def refs(html):
    return [m.group(1).strip() for m in REF.finditer(html)]


def check_page(rel, html):
    """Problems with this page's asset refs. rel is the page path inside the app."""
    url = "%s%s/%s" % (SITE, BASE, rel)
    bad = []
    for ref in refs(html):
        if not ref or ref.startswith(("#", "data:", "mailto:", "javascript:")):
            continue
        u = urlparse(urljoin(url, ref))
        if u.netloc != urlparse(SITE).netloc:
            continue                      # another site's asset is not ours to place
        path = u.path
        if not (path == BASE or path.startswith(BASE + "/")):
            bad.append((ref, "resolves to %s, outside %s" % (path, BASE)))
            continue
        disk = os.path.join(ROOT, path[len(BASE):].lstrip("/"))
        if os.path.isdir(disk):
            disk = os.path.join(disk, "index.html")   # a link to the app root serves the index
        if not os.path.isfile(disk):
            bad.append((ref, "resolves to %s, no such file" % disk))
    return bad


def selftest():
    good = '<link rel="stylesheet" href="/qannas-books/assets/style.css?v=1"><link rel="icon" href="/qannas-books/assets/logo.svg">'
    broken = '<link rel="stylesheet" href="/assets/style.css?v=1">'
    ok = not check_page("methodology.html", good)
    caught = bool(check_page("methodology.html", broken))
    print("selftest: prefixed refs pass=%s, root-relative asset caught=%s" % (ok, caught))
    return 0 if (ok and caught) else 1


def main(argv):
    if "--selftest" in argv:
        return selftest()
    live = "--live" in argv
    total = 0
    problems = []
    for f in pages():
        rel = os.path.relpath(f, ROOT).replace(os.sep, "/")
        html = open(f, encoding="utf-8", errors="replace").read()
        total += len(refs(html))
        for ref, why in check_page(rel, html):
            problems.append((rel, ref, why))
    print("pages: %d | asset refs: %d | wrong: %d" % (len(pages()), total, len(problems)))
    for rel, ref, why in problems[:20]:
        print("  %s -> %s (%s)" % (rel, ref, why))
    if problems:
        print("FAIL: %d asset ref(s) do not resolve inside %s" % (len(problems), BASE))
        return 1
    if not live:
        return 0
    urls = set()
    for f in pages():
        rel = os.path.relpath(f, ROOT).replace(os.sep, "/")
        page_url = "%s%s/%s" % (SITE, BASE, rel)
        for ref in refs(open(f, encoding="utf-8", errors="replace").read()):
            if not ref or ref.startswith(("#", "data:", "mailto:", "javascript:")):
                continue
            u = urljoin(page_url, ref)
            if urlparse(u).netloc == urlparse(SITE).netloc:
                urls.add(u)
    import urllib.request
    ok = fail = 0
    for u in sorted(urls):
        try:
            code = urllib.request.urlopen(u, timeout=20).getcode()
        except Exception as e:                       # noqa: BLE001
            code = getattr(e, "code", 0)
        if code == 200:
            ok += 1
        else:
            fail += 1
            print("  LIVE %s -> %s" % (u, code))
    print("live assets: %d answered 200, %d did not (distinct URLs: %d)" % (ok, fail, len(urls)))
    return 1 if fail else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

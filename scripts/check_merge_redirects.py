# -*- coding: utf-8 -*-
"""Every merged record's old URL must still answer, and answer by pointing on.

A record merged into another leaves a live URL behind. If that URL 404s the
reader loses the book; if it still serves a page the catalogue has a duplicate.
This asks the live site about every loser in merges.json and says which of the
three it got: 301 to the winner, 404, or still 200.

  python scripts/check_merge_redirects.py            # the live site
  python scripts/check_merge_redirects.py --local    # the built tree
"""
import argparse, json, os, sys, urllib.error, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")
BASE = "https://nxeg.github.io/qannas-books/book/%s.html"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from slugs import slugify


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # keep the 3xx instead of following it


def body(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "qannas-merge-check"}), timeout=20) as r:
            return r.status, r.read(4000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:  # noqa: BLE001
        return 0, ""


def status(url):
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(urllib.request.Request(url, headers={"User-Agent": "qannas-merge-check"}), timeout=20) as r:
            return r.status, r.headers.get("Location") or ""
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Location") or ""
    except Exception as e:  # noqa: BLE001
        return 0, repr(e)[:60]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--local", action="store_true")
    a = ap.parse_args()
    merges = json.load(open(os.path.join(D, "merges.json"), encoding="utf-8"))
    merges = merges if isinstance(merges, list) else merges.get("merges", [])
    red = {}
    try:
        red = json.load(open(os.path.join(D, "url_redirects.json"), encoding="utf-8"))
    except Exception:  # noqa: BLE001
        pass
    smap = ""
    try:
        smap = open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8").read()
    except OSError:
        pass

    counts = {"301": 0, "404": 0, "200": 0, "other": 0, "redirect-page": 0}
    wrong_target, in_sitemap, no_redirect_entry = [], [], []
    for m in merges:
        loser, winner = m.get("loser_id"), m.get("winner_id")
        if not (loser and winner):
            continue
        lslug, wslug = slugify(loser), slugify(winner)
        if lslug not in red:
            no_redirect_entry.append(lslug)
        if ("/book/%s.html" % lslug) in smap:
            in_sitemap.append(lslug)
        # GitHub Pages is static: it cannot answer 301. The old address serves a
        # redirect stub (meta refresh + canonical to the winner + noindex), and
        # that is the correct answer here. Asking for a 301 measured the host,
        # not the catalogue - the first version of this check reported "0 × 301"
        # for 35 pages that were pointing at their winner all along.
        if a.local:
            p = os.path.join(ROOT, "book", lslug + ".html")
            code = 200 if os.path.exists(p) else 404
            loc = ""
            html = open(p, encoding="utf-8").read()[:4000] if os.path.exists(p) else ""
        else:
            code, loc = status(BASE % lslug)
            if code == 200:
                html = body(BASE % lslug)[1]
            else:
                html = ""
        if code == 200 and wslug in (html or ""):
            counts["redirect-page"] = counts.get("redirect-page", 0) + 1
        elif code == 301 or code == 302 or code == 308:
            counts["301"] += 1
            if wslug not in (loc or ""):
                wrong_target.append((lslug, loc))
        elif code == 404:
            counts["404"] += 1
        elif code == 200:
            counts["200"] += 1
        else:
            counts["other"] += 1

    print("merged records: %d" % len(merges))
    print("redirect page to the winner: %d | http 301: %d | 404: %d | still its own page: %d | other: %d"
          % (counts.get("redirect-page", 0), counts["301"], counts["404"], counts["200"], counts["other"]))
    print("in url_redirects.json: %d | missing from it: %d"
          % (len(merges) - len(no_redirect_entry), len(no_redirect_entry)))
    print("still listed in sitemap.xml: %d" % len(in_sitemap))
    for name, rows in (("wrong redirect target", wrong_target),
                       ("missing redirect entry", no_redirect_entry[:5]),
                       ("in the sitemap", in_sitemap[:5])):
        if rows:
            print("  %s: %s" % (name, rows[:5]))
    # Three conditions, and the third is the one that was true today: a merged
    # record still serving its own page is a duplicate in the catalogue, even
    # though the URL "works".
    ok = (counts["404"] == 0 and counts["200"] == 0 and not wrong_target and not in_sitemap
          and counts.get("redirect-page", 0) + counts["301"] == len([m for m in merges if m.get("loser_id")]))
    if ok:
        print("ok: every merged URL answers by pointing at its winner, and none is in the sitemap")
    else:
        print("FAIL: %d still serve their own page, %d are missing a redirect entry, %d are in "
              "the sitemap, %d are 404" % (counts["200"], len(no_redirect_entry), len(in_sitemap), counts["404"]))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

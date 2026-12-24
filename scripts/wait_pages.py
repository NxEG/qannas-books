# -*- coding: utf-8 -*-
"""Wait until GitHub Pages has published the commit that was just pushed.

The live-site image check runs right after the push, and Pages deploys a few
minutes later. Without this wait, every cover added in the run looks broken.
"""
import json
import os
import sys
import time
import urllib.request

REPO = "NxEG/qannas-books"
SHA = (os.environ.get("SHA") or "").strip()
TOKEN = (os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or "").strip()
BUDGET = int(os.environ.get("WAIT_SECONDS") or 360)


def latest():
    req = urllib.request.Request(
        "https://api.github.com/repos/%s/pages/builds/latest" % REPO,
        headers={"Authorization": "token " + TOKEN,
                 "Accept": "application/vnd.github+json",
                 "User-Agent": "qannas-books"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def main():
    started = time.time()
    seen = ""
    while time.time() - started < BUDGET:
        try:
            d = latest()
        except Exception as e:
            print("pages build: could not read (%s)" % e)
            time.sleep(20)
            continue
        st = d.get("status") or "?"
        cm = (d.get("commit") or "")[:40]
        seen = "%s %s" % (st, cm)
        print("pages build: %s for %s" % (st, cm))
        if st == "built" and (not SHA or cm.startswith(SHA) or SHA.startswith(cm)):
            print("the live site is serving this commit")
            return 0
        time.sleep(20)
    print("gave up waiting for the deploy (%s)" % seen)
    return 1


if __name__ == "__main__":
    sys.exit(main())

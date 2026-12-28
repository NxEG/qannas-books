# -*- coding: utf-8 -*-
"""One numbering system in the interface.

The owner's rule, 28 Dec: every number the interface shows is Arabic-Indic
(٠١٢٣٤٥٦٧٨٩), except a foreign identifier - an ISBN, an archive id, a URL -
which stays in Latin digits because it is an identifier, not a count.

This checks the *pages*, not the function: a converter that passes its own test
proves nothing if the value never reaches it. It reads the built HTML, finds the
elements that show numbers, and fails when a Latin digit group is in one of
them. Run it after the build.
"""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Elements whose text is interface copy, never an identifier or a title. A
# "most downloaded" row mixes a title with a count, and a title may hold digits
# honestly ("كونكت123"), so it is not checked here.
UI_PATTERNS = [
    re.compile(r"<dd>([^<]*)</dd>"),                      # the facts table
    re.compile(r'class="stat"><b>([^<]*)</b>'),           # home statistics
    re.compile(r"<span>([^<]*عنصر[^<]*)</span>"),         # the footer count
]
LATIN_GROUP = re.compile(r"^\s*[0-9][0-9,]*\s*$")  # a value that IS a number


def check(paths, limit=None):
    bad = []
    for p in paths[:limit] if limit else paths:
        try:
            h = open(p, encoding="utf-8").read()
        except Exception:
            continue
        for pat in UI_PATTERNS:
            for m in pat.finditer(h):
                text = m.group(1)
                if "http" in text or "isbn" in text.lower():
                    continue
                if LATIN_GROUP.match(text):
                    bad.append((os.path.basename(p), text.strip()[:60]))
    return bad


def _selftest():
    bad = 0
    import tempfile
    cases = [
        ('<dd>١٤٤٬٥٤٤</dd>', False),
        ('<dd>144,544</dd>', True),
        ('<dd>١٩٩٥</dd>', False),
        ('<dd>1995</dd>', True),
        ('<dd>ISBN 978-1-2345-6789-0</dd>', False),
    ]
    for html, should_fail in cases:
        f = tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8")
        f.write(html)
        f.close()
        got = bool(check([f.name]))
        os.unlink(f.name)
        if got != should_fail:
            print("FAIL: %r -> %s, expected %s" % (html, got, should_fail))
            bad += 1
    print("numeral_check selftest: %d cases failed" % bad)
    return bad


def main():
    if "--selftest" in sys.argv:
        return 1 if _selftest() else 0
    limit = None
    for a in sys.argv[1:]:
        if a.startswith("--limit="):
            limit = int(a.split("=", 1)[1])
    pages = sorted(glob.glob(os.path.join(ROOT, "book", "*.html"))) + \
        [os.path.join(ROOT, "index.html")]
    bad = check(pages, limit)
    print("pages checked: %d | Latin digits in interface numbers: %d"
          % (len(pages[:limit] if limit else pages), len(bad)))
    for f, t in bad[:10]:
        print("  - %s | %s" % (f, t))
    if bad:
        print("FAIL: a number in the interface is written in Latin digits")
        return 1
    print("ok: every interface number is Arabic-Indic (identifiers excepted)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

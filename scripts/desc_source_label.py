# -*- coding: utf-8 -*-
"""Every description on a page says where it came from.

Three labels, no fourth: «وصف من نص الكتاب» · «الوصف كما فى السجل الأصلى» ·
«الوصف غير متاح». A page that shows a description with no label lets a copy of
the archive record read as if we wrote it, so that page fails here.

  python scripts/desc_source_label.py --check
"""
import glob, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOK = os.path.join(ROOT, "book")

LABELS = ("وصف من نص الكتاب", "الوصف كما فى السجل الأصلى", "الوصف غير متاح")
LEDE = re.compile(r'class="lede">')
NOTE = re.compile(r'class="[^"]*desc-source[^"]*">([^<]*)<')
NODESC = re.compile(r'class="[^"]*no-desc[^"]*">([^<]*)<')


def pages(limit=None):
    files = sorted(glob.glob(os.path.join(BOOK, "*.html")))
    return files[:limit] if limit else files


def check_one(html):
    """None when the page is honest, else the reason it is not."""
    if LEDE.search(html):
        m = NOTE.search(html)
        if not m:
            return "a description with no source label"
        if not any(m.group(1).strip().startswith(lbl) for lbl in LABELS):
            return "source label not one of the three: %r" % m.group(1)[:40]
        return None
    m = NODESC.search(html)
    if m and not any(m.group(1).strip().startswith(lbl) for lbl in LABELS):
        return "no-description note without the «الوصف غير متاح» label"
    return None


def main():
    limit = None
    for a in sys.argv[1:]:
        if a.startswith("--limit="):
            limit = int(a.split("=", 1)[1])
    bad = []
    n = 0
    for f in pages(limit):
        n += 1
        why = check_one(open(f, encoding="utf-8", errors="replace").read())
        if why:
            bad.append((os.path.basename(f), why))
    print("pages checked: %d | pages without a source label: %d" % (n, len(bad)))
    for name, why in bad[:10]:
        print("  - %s | %s" % (name, why))
    if bad:
        print("FAIL: a description does not say where it came from")
        return 1
    print("ok: every description carries its source label")
    return 0


if __name__ == "__main__":
    sys.exit(main())

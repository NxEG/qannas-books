# -*- coding: utf-8 -*-
"""A public-domain book must offer its file, not its source record page.

Some archive.org items were published with the source page as their link. For a
book whose rights are documented that is wrong: the file exists and the reader
should get it. This finds those and puts the direct link back.
"""
import concurrent.futures as cf
import json
import os
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "data", "books.json")
UA = {"User-Agent": "QannasBooksBot/1.0 (+https://nxeg.github.io/qannas-books/)"}


def pdf_of(b):
    try:
        req = urllib.request.Request(
            "https://archive.org/metadata/" + urllib.parse.quote(b["src_id"]), headers=UA)
        with urllib.request.urlopen(req, timeout=25) as r:
            m = json.load(r)
        for f in (m.get("files") or []):
            name = str(f.get("name", ""))
            if name.lower().endswith(".pdf"):
                return b["id"], name
    except Exception:
        return b["id"], ""
    return b["id"], ""


def main():
    books = json.load(open(P, encoding="utf-8"))
    todo = [b for b in books
            if (b.get("file_url") or "") == (b.get("source_url") or "")
            and b.get("source") == "archive"
            and (b.get("rights") or {}).get("key") in ("public_domain", "open_license", "open_access")]
    print("public-domain books linking to their source page:", len(todo))
    if not todo:
        return 0
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        found = dict(ex.map(pdf_of, todo))
    fixed = 0
    for b in todo:
        name = found.get(b["id"]) or ""
        if not name:
            print("  no file at the source:", b["id"])
            continue
        b["file_url"] = "https://archive.org/download/%s/%s" % (
            urllib.parse.quote(b["src_id"]), urllib.parse.quote(name))
        b["format"] = "PDF"
        fixed += 1
        print("  restored:", b["id"], "->", name[:50])
    json.dump(books, open(P, "w", encoding="utf-8"), ensure_ascii=False)
    print("restored", fixed)
    return 0


if __name__ == "__main__":
    sys.exit(main())

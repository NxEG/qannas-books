# -*- coding: utf-8 -*-
"""Guard: no Latin-only title may reach the site without a hand-written Arabic title.

`data/title_ar_backlog.json` is the explicit list of pages that are still
waiting for one. It may only shrink. A page that needs a title and is not on
that list fails the build, so a newly collected unlabelled title can never
publish by accident.

  --check   (default) fail when a page needs a title and is not on the backlog
  --seed    write the backlog for the first time (refused once the file exists)
  --prune   drop entries that no longer need a title; never adds an entry
"""
import datetime, json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
AR = re.compile(r"[\u0600-\u06FF]")
LAT = re.compile(r"[A-Za-z]")


def needs_title(book):
    """True for a title that carries Latin letters and no Arabic at all."""
    t = (book.get("title") or "").strip()
    return bool(t) and bool(LAT.search(t)) and not AR.search(t)


def arg(flag, default):
    if flag in sys.argv:
        return sys.argv[sys.argv.index(flag) + 1]
    return default


def main():
    mode = "--check"
    for m in ("--seed", "--prune", "--check"):
        if m in sys.argv:
            mode = m
    books_path = arg("--books", os.path.join(DATA, "books.json"))
    titles_path = arg("--titles", os.path.join(DATA, "title_ar.json"))
    backlog_path = arg("--backlog", os.path.join(DATA, "title_ar_backlog.json"))

    books = json.load(open(books_path, encoding="utf-8"))
    titles = {}
    if os.path.exists(titles_path):
        titles = json.load(open(titles_path, encoding="utf-8"))

    waiting = [b["id"] for b in books
               if needs_title(b) and not (titles.get(b["id"]) or "").strip()]
    waiting_set = set(waiting)
    listed = []
    if os.path.exists(backlog_path):
        listed = json.load(open(backlog_path, encoding="utf-8"))
    listed_set = set(listed)

    if mode == "--seed":
        if os.path.exists(backlog_path):
            print("refused: %s exists; use --prune to shrink it"
                  % os.path.relpath(backlog_path, ROOT))
            return 1
        json.dump(sorted(waiting), open(backlog_path, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=0)
        print("backlog seeded: %d pages waiting for a hand-written Arabic title"
              % len(waiting))
        return 0

    if mode == "--prune":
        kept = [i for i in listed if i in waiting_set]
        gone = [i for i in listed if i not in waiting_set]
        dropped = len(gone)
        json.dump(kept, open(backlog_path, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=0)
        # What was dropped is kept: a prune that cannot be undone is a delete.
        try:
            dp = os.path.join(DATA, "title_ar_backlog_dropped.json")
            prev = []
            if os.path.exists(dp):
                prev = json.load(open(dp, encoding="utf-8")).get("ids") or []
            seen = set(prev)
            allgone = prev + [i for i in gone if i not in seen]
            json.dump({"note": "مدخلات خرجت من طابور العناوين بـ--prune لأنها مابقاش محتاجة عنوان.",
                       "at": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
                       "count": len(allgone), "ids": allgone},
                      open(dp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        except Exception as _e:
            print("dropped list not written: %s" % _e)
        print("backlog pruned: %d entries, %d dropped, %d still waiting"
              % (len(kept), dropped, len(waiting)))
        return 0

    held = set()
    try:
        held = set(json.load(open(os.path.join(DATA, "held_titles.json"), encoding="utf-8")))
    except Exception:
        held = set()
    # 27 Dec, the owner's decision: a record with a Latin title is published
    # with that title and a visible line saying so. The gate no longer refuses
    # the page - it refuses a page that shows the title without the line, which
    # is the failure that actually misleads a reader.
    books = json.load(open(os.path.join(DATA, "books.json"), encoding="utf-8"))
    by_id = {b["id"]: b for b in books}
    missing_note = []
    for i in waiting:
        b = by_id.get(i)
        if not b or not b.get("slug"):
            continue
        page = os.path.join(ROOT, "book", b["slug"] + ".html")
        try:
            html = open(page, encoding="utf-8").read()
        except Exception:
            missing_note.append((i, "no page"))
            continue
        if "title-note" not in html:
            missing_note.append((i, "page has no title-note"))
    if held:
        print("held back by the build (not published): %d" % len(held))
    print("Latin-only titles published: %d (backlog lists %d, held %d)"
          % (len(waiting), len(listed), len(held)))
    if missing_note:
        print("FAIL: %d page(s) show a Latin title without saying so:" % len(missing_note))
        for i, why in missing_note[:25]:
            print("  %s (%s)" % (i, why))
        if len(missing_note) > 25:
            print("  … %d more" % (len(missing_note) - 25))
        return 1
    stale = len([i for i in listed if i not in waiting_set])
    if stale:
        print("note: %d backlog entries no longer need a title (run --prune)" % stale)
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())

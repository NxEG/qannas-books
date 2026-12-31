# -*- coding: utf-8 -*-
"""Do the day numbers in data/updates.json match the catalogue they describe?

31 Dec: the file said 65 added on 26 Dec while the catalogue held 279 records
carrying that date, and 24 Dec said added_arabic 3217 beside added 467 - a
number larger than its own total. Nothing compared the ledger to the records,
so both numbers were published and a reader could not tell which was the site's.

build.py now counts every field from `books` on every build. This gate is what
keeps it that way: it fails when a day claims more than its own total, when the
split does not add up, when a day's count differs from the records carrying that
date, or when sum(added) is not the number of records in the catalogue.

  python scripts/updates_check.py            # check the committed files
  python scripts/updates_check.py --selftest # prove it fails on a broken copy
"""
import argparse, collections, json, os, shutil, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")


def check(books_path, updates_path):
    """Return the problems found; an empty list means the two files agree."""
    problems = []
    try:
        books = json.load(open(books_path, encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        return ["books.json could not be read: %s" % e]
    try:
        upd = json.load(open(updates_path, encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        return ["updates.json could not be read: %s" % e]
    if not isinstance(upd, list) or not upd:
        return ["updates.json is not a non-empty list"]
    day = collections.Counter((b.get("added") or "?") for b in books)
    ar = collections.Counter((b.get("added") or "?") for b in books if b.get("language") == "ar")
    seen = set()
    running = 0
    for e in upd:
        d = e.get("date")
        if d in seen:
            problems.append("day %s appears twice" % d)
        seen.add(d)
        try:
            a = int(e.get("added") or 0)
            aa = int(e.get("added_arabic") or 0)
            ao = int(e.get("added_other") or 0)
            tot = int(e.get("total") or 0)
        except (TypeError, ValueError):
            problems.append("day %s has a non-numeric count" % d)
            continue
        if aa > a:
            problems.append("day %s: added_arabic %d is larger than added %d" % (d, aa, a))
        if ao > a:
            problems.append("day %s: added_other %d is larger than added %d" % (d, ao, a))
        if aa + ao != a:
            problems.append("day %s: %d Arabic + %d other != %d added" % (d, aa, ao, a))
        if a != day.get(d, 0):
            problems.append("day %s: says %d added, the catalogue holds %d record(s) "
                            "carrying that date" % (d, a, day.get(d, 0)))
        if aa != ar.get(d, 0):
            problems.append("day %s: says %d Arabic, the catalogue holds %d" % (d, aa, ar.get(d, 0)))
        running += a
        if tot != running:
            problems.append("day %s: total %d, the records up to that day are %d" % (d, tot, running))
    extra = sorted(set(day) - seen)
    if extra:
        problems.append("day(s) with records but no line in updates.json: %s" % ", ".join(extra))
    if running != len(books):
        problems.append("sum(added) is %d but the catalogue has %d record(s)" % (running, len(books)))
    if int(upd[-1].get("total") or 0) != len(books):
        problems.append("the newest total is %s, the catalogue has %d record(s)"
                        % (upd[-1].get("total"), len(books)))
    return problems


def _selftest():
    """A check is only real once it fails on a deliberately broken copy."""
    bad = 0
    tmp = tempfile.mkdtemp()
    try:
        bp = os.path.join(tmp, "books.json")
        up = os.path.join(tmp, "updates.json")
        books = json.load(open(os.path.join(D, "books.json"), encoding="utf-8"))
        upd = json.load(open(os.path.join(D, "updates.json"), encoding="utf-8"))

        def write(b, u):
            json.dump(b, open(bp, "w", encoding="utf-8"), ensure_ascii=False)
            json.dump(u, open(up, "w", encoding="utf-8"), ensure_ascii=False)

        # 0. the files as they are must pass, or every case below proves nothing
        write(books, upd)
        p = check(bp, up)
        if p:
            print("FAIL: the untouched copy was rejected: %s" % (p[:2],))
            bad += 1

        # 1. one record moved to another day: the day it left and the day it
        #    joined both stop matching
        b2 = json.loads(json.dumps(books))
        days = sorted({r.get("added") for r in b2 if r.get("added")})
        b2[0]["added"] = days[-1] if b2[0].get("added") != days[-1] else days[0]
        write(b2, upd)
        if not check(bp, up):
            print("FAIL: moving one record's date was not caught")
            bad += 1

        # 2. a day claiming more Arabic records than it has, and more than its
        #    own total (the 24 Dec shape: added_arabic 3217 beside added 467)
        u2 = json.loads(json.dumps(upd))
        u2[-1]["added_arabic"] = int(u2[-1].get("added") or 0) + 1
        write(books, u2)
        if not check(bp, up):
            print("FAIL: added_arabic larger than added was not caught")
            bad += 1

        # 3. one record taken out of the catalogue
        write(books[:-1], upd)
        if not check(bp, up):
            print("FAIL: a missing record was not caught")
            bad += 1

        # 4. a day line deleted from the ledger
        if len(upd) > 1:
            write(books, upd[1:])
            if not check(bp, up):
                print("FAIL: a deleted day line was not caught")
                bad += 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if bad:
        print("selftest: %d case(s) failed" % bad)
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--books", default=os.path.join(D, "books.json"))
    ap.add_argument("--updates", default=os.path.join(D, "updates.json"))
    a = ap.parse_args()
    if a.selftest:
        raise SystemExit(1 if _selftest() else 0)
    problems = check(a.books, a.updates)
    if problems:
        print("FAIL: the day numbers do not match the catalogue")
        for p in problems[:20]:
            print("  - %s" % p)
        raise SystemExit(1)
    upd = json.load(open(a.updates, encoding="utf-8"))
    books = json.load(open(a.books, encoding="utf-8"))
    print("ok: %d day(s), sum(added) %d = %d record(s), newest %s added %d (ar %d / other %d)"
          % (len(upd), sum(int(e.get("added") or 0) for e in upd), len(books),
             upd[-1]["date"], int(upd[-1].get("added") or 0),
             int(upd[-1].get("added_arabic") or 0), int(upd[-1].get("added_other") or 0)))


if __name__ == "__main__":
    main()

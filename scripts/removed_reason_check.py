# -*- coding: utf-8 -*-
"""Every record that leaves the catalogue leaves a reason behind.

27 Dec: five records were found missing from books.json with no line in
halal_removed.json - they turned out to be merges, but the check that found
them only knew about one reason file, so a silent third path would have looked
exactly the same. A record that disappears with a 200 page and no recorded
reason is lost data: nobody can tell later whether it was removed on purpose.

The rule: an id that was published and is not in books.json must appear in one
of the reason files. Exit 1 with the ids when one does not.

    python3 scripts/removed_reason_check.py
    python3 scripts/removed_reason_check.py --selftest   # proves it can fail
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")

# Every file that can explain a record leaving the catalogue. A new removal path
# must add its file here in the same commit that adds the path.
REASONS = (
    ("halal_removed.json", "halal filter"),
    ("merges.json", "merged into another record"),
    ("dup_exact.json", "exact duplicate"),
    ("held_records.json", "held for a hand-written title"),
)


def load(name, default):
    try:
        return json.load(open(os.path.join(D, name), encoding="utf-8"))
    except Exception:
        return default


def ids_in(obj):
    out = set()
    if isinstance(obj, list):
        for x in obj:
            if isinstance(x, dict):
                for k in ("id", "old", "from", "dup", "loser_id"):
                    if isinstance(x.get(k), str):
                        out.add(x[k])
            elif isinstance(x, str):
                out.add(x)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            out.add(k)
            if isinstance(v, dict):
                for kk in ("id", "old", "from", "dup", "loser_id"):
                    if isinstance(v.get(kk), str):
                        out.add(v[kk])
    return out


def main(argv):
    books = load("books.json", [])
    published = load("published_ids.json", [])
    if not books or not published:
        print("REFUSING: books.json or published_ids.json is empty")
        return 2
    live = {b["id"] for b in books}
    gone = set(published) - live
    if "--selftest" in argv:
        # A record that left with no reason must be caught. This is the same
        # check the run does, with one made-up id added to the gone set.
        gone = gone | {"ia-selftest-record-that-never-existed"}
    explained = {}
    for name, label in REASONS:
        for rid in ids_in(load(name, [])) & gone:
            explained[rid] = label
    missing = sorted(gone - set(explained))
    counts = {}
    for rid, label in explained.items():
        counts[label] = counts.get(label, 0) + 1
    print("records that left the catalogue: %d" % len(gone))
    for label, n in sorted(counts.items(), key=lambda x: -x[1]):
        print("  %-28s %d" % (label, n))
    if missing:
        print("records that left with no recorded reason: %d" % len(missing))
        for rid in missing[:10]:
            print("  - %s" % rid)
        print("FAIL: a record may not leave the catalogue without a reason")
        return 1
    # A merge the reviewer already judged wrong must not keep its loser out of
    # the catalogue: 27 Dec, five McGill records were merged as losers and then
    # marked "خطأ — مؤلف وسنة مختلفان" - a different author and year - and stayed
    # gone. A reason on file is not enough when the file says the reason is wrong.
    wrong = [e.get("loser_id") for e in load("merges.json", [])
             if isinstance(e, dict) and str(e.get("verdict") or "").startswith("خطأ")
             and e.get("loser_id") in gone]
    if wrong:
        print("merges judged wrong whose loser is still out of the catalogue: %d" % len(wrong))
        for rid in sorted(set(wrong))[:10]:
            print("  - %s" % rid)
        print("FAIL: an undoable merge must be undone, not just recorded")
        return 1
    print("ok: every record that left has a reason on file")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

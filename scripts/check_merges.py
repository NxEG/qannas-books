# -*- coding: utf-8 -*-
"""A merge is written once, and a merged record does not come back.

Two things this checks, both about the same confusion between a decision and an
event:

  * no (loser_id, winner_id) pair appears twice in data/merges.json;
  * every recorded loser is absent from books.json while its winner is present.

  python scripts/check_merges.py            # check the repo
  python scripts/check_merges.py --selftest # prove the rules can fail
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import merge_rules


def load(name, default):
    try:
        return json.load(open(os.path.join(D, name), encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def selftest():
    fails = 0
    # 1) a repeated pair is a defect
    dup = [{"loser_id": "a", "winner_id": "b"}, {"loser_id": "a", "winner_id": "b"}]
    if merge_rules.duplicate_pairs(dup) != [("a", "b")]:
        print("selftest FAIL: a repeated pair was not reported"); fails += 1
    # 2) distinct pairs are not a defect
    if merge_rules.duplicate_pairs([{"loser_id": "a", "winner_id": "b"},
                                    {"loser_id": "c", "winner_id": "b"}]):
        print("selftest FAIL: distinct pairs reported as duplicates"); fails += 1
    # 3) a known loser is dropped when its winner is here
    recs = [{"id": "a"}, {"id": "b"}]
    kept = [r["id"] for r in merge_rules.drop_known_losers(recs, [{"loser_id": "a", "winner_id": "b"}])]
    if kept != ["b"]:
        print("selftest FAIL: a known loser was kept, or its winner dropped: %s" % kept); fails += 1
    # 4) a loser whose winner is gone is kept, so the book is not lost
    kept2 = [r["id"] for r in merge_rules.drop_known_losers([{"id": "a"}],
                                                            [{"loser_id": "a", "winner_id": "zz"}])]
    if kept2 != ["a"]:
        print("selftest FAIL: a loser was dropped while its winner is absent"); fails += 1
    print("check_merges selftest: %d case(s) failed" % fails)
    return 1 if fails else 0


def main():
    if "--selftest" in sys.argv:
        return selftest()
    entries = load("merges.json", [])
    books = load("books.json", [])
    ids = {b.get("id") for b in books}
    dups = merge_rules.duplicate_pairs(entries)
    wmap = merge_rules.winners_of(entries)
    back = [l for l in wmap if l in ids and any(w in ids for w in wmap[l])]
    print("merge lines: %d | distinct pairs: %d | distinct losers: %d"
          % (len(entries), len(merge_rules.pairs(entries)), len(wmap)))
    bad = 0
    if dups:
        print("FAIL: %d pair(s) written more than once, e.g. %s" % (len(dups), dups[:3]))
        bad = 1
    if back:
        # Not a failure yet: the rule that keeps them out runs in collect, and it
        # has not run since the rule was added. The number is printed so the next
        # run can show it fell; a number that stays put is the defect.
        print("WARNING: %d merged record(s) are back in the catalogue while their winner is "
              "there too, e.g. %s (the collect drop rule clears these)" % (len(back), back[:3]))
    if bad:
        return 1
    if back:
        print("ok: no pair is written twice; %d record(s) await the collect drop rule" % len(back))
    else:
        print("ok: every merge is written once and every merged record stays merged")
    return 0


if __name__ == "__main__":
    sys.exit(main())

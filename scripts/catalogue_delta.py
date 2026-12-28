# -*- coding: utf-8 -*-
"""A run may add books; it may not lose them without saying why.

28 Dec: a run staged its old working tree over the remote and a book that had
been restored went back to the removal list. The workflow said success. Nobody
counted the catalogue before and after, so nobody could see it.

    python3 scripts/catalogue_delta.py --base <sha>   # exit 1 on an unexplained loss
    python3 scripts/catalogue_delta.py --selftest     # proves it can fail
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")

# Every file that can explain a record leaving the catalogue. A new removal path
# must add its file here in the same commit that adds the path.
REASONS = ("halal_removed.json", "merges.json", "dup_exact.json", "held_records.json")


def ids(obj):
    out = set()
    if isinstance(obj, list):
        for x in obj:
            if isinstance(x, dict):
                for k in ("id", "old", "from", "dup", "loser_id"):
                    if isinstance(x.get(k), str):
                        out.add(x[k])
    elif isinstance(obj, dict):
        out.update(obj.keys())
    return out


def reason_ids():
    out = set()
    for name in REASONS:
        try:
            out |= ids(json.load(open(os.path.join(D, name), encoding="utf-8")))
        except Exception:                      # noqa: BLE001
            pass
    return out


def compare(base_ids, now_ids, explained):
    lost = sorted(set(base_ids) - set(now_ids))
    unexplained = [i for i in lost if i not in explained]
    return lost, unexplained, sorted(set(now_ids) - set(base_ids))


def selftest():
    b, n = ["a", "b", "c"], ["a", "c"]
    _, unexp, _ = compare(b, n, set())
    _, exp, _ = compare(b, n, {"b"})
    ok = (unexp == ["b"]) and (exp == [])
    print("selftest: silent loss caught=%s, recorded loss allowed=%s" % (unexp == ["b"], exp == []))
    return 0 if ok else 1


def main(argv):
    if "--selftest" in argv:
        return selftest()
    base = ""
    if "--base" in argv:
        base = argv[argv.index("--base") + 1]
    now = json.load(open(os.path.join(D, "books.json"), encoding="utf-8"))
    now_ids = {b["id"] for b in now if b.get("id")}
    if base:
        out = subprocess.run(("git", "show", "%s:data/books.json" % base),
                             cwd=ROOT, capture_output=True, text=True).stdout
        base_ids = {b["id"] for b in json.loads(out) if b.get("id")} if out.strip() else set()
    else:
        base_ids = set()
    lost, unexplained, added = compare(base_ids, now_ids, reason_ids())
    print("catalogue: %d before, %d now | lost %d (explained %d, unexplained %d) | added %d"
          % (len(base_ids), len(now_ids), len(lost), len(lost) - len(unexplained),
             len(unexplained), len(added)))
    if unexplained:
        print("FAIL: records left the catalogue with no recorded reason: %d" % len(unexplained))
        for i in unexplained[:10]:
            print("  - %s" % i)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

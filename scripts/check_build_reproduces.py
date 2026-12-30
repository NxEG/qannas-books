# -*- coding: utf-8 -*-
"""Are the committed pages the ones this code produces from this data?

A run can rebuild with one version of the code and commit beside a newer one
(26 Dec: a 25-category fix was erased that way; 28 Dec: a run started before
nine commits and would have published pages built by the code it started with).
Nothing noticed, because nobody compared the pages to the code that made them.

build.py writes data/build_stamp.json: a hash of the code, a hash of the data,
and a hash of every page file. This compares the tree against that stamp.

  python scripts/check_build_reproduces.py            # 100 pages
  python scripts/check_build_reproduces.py --all      # every page
"""
import argparse, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")
STAMP = os.path.join(D, "build_stamp.json")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_stamp
BOOK = os.path.join(ROOT, "book")


code_hash = build_stamp.code_hash
data_hash = build_stamp.data_hash
page_hash = build_stamp.page_hash


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--sample", type=int, default=100)
    a = ap.parse_args()
    try:
        stamp = json.load(open(STAMP, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        print("FAIL: no data/build_stamp.json - the build did not stamp what it wrote")
        return 1

    problems = []
    now_code = code_hash()
    if now_code != stamp.get("code"):
        problems.append("the code changed after the build: scripts were %s when the pages "
                        "were written, %s now" % (stamp.get("code"), now_code))
    now_data = data_hash()
    if now_data != stamp.get("data"):
        problems.append("the data changed after the build: data was %s when the pages were "
                        "written, %s now" % (stamp.get("data"), now_data))

    # A file written after the build that nobody declared: name it, so the next
    # person does not have to find it in the log.
    undeclared = build_stamp.changed_after(stamp.get("at") or "", recorded=stamp.get("files"))
    if undeclared:
        problems.append("written after the build and not declared in "
                        "build_stamp.POST_BUILD_OUTPUTS: " + ", ".join(undeclared[:6]))

    pages = stamp.get("pages") or {}
    names = sorted(pages)
    if not a.all and len(names) > a.sample:
        step = max(1, len(names) // a.sample)
        names = names[::step][:a.sample]
    for name in names:
        path = os.path.join(BOOK, name)
        if not os.path.exists(path):
            problems.append("%s: in the stamp, missing from the tree" % name)
            continue
        if page_hash(path) != pages[name]:
            problems.append("%s: the file on disk is not the page the build wrote" % name)

    print("pages compared: %d of %d%s" % (len(names), len(pages), "" if a.all else " (sample)"))
    for p in problems[:10]:
        print("  - " + p)
    if problems:
        print("FAIL: the committed pages are not the pages this code produces from this data")
        return 1
    print("ok: the pages on disk are the ones this code built from this data")
    return 0


if __name__ == "__main__":
    sys.exit(main())

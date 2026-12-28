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
import argparse, hashlib, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")
STAMP = os.path.join(D, "build_stamp.json")
BOOK = os.path.join(ROOT, "book")


def hfiles(paths):
    m = hashlib.sha256()
    for p in sorted(paths):
        try:
            m.update(p.encode("utf-8"))
            m.update(open(p, "rb").read())
        except OSError:
            pass
    return m.hexdigest()[:16]


def code_hash():
    sd = os.path.join(ROOT, "scripts")
    return hfiles([os.path.join(sd, f) for f in os.listdir(sd) if f.endswith(".py")]
                  + [os.path.join(ROOT, ".github", "workflows", "daily.yml")])


def data_hash():
    return hfiles([os.path.join(D, f) for f in os.listdir(D) if f.endswith(".json")
                   and f not in ("build_stamp.json", "page_hashes.json")])


def page_hash(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()[:16]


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

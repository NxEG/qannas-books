# -*- coding: utf-8 -*-
"""Are the pages the same every time this code builds this data?

The old version compared the tree against a stamp that the same build wrote. A
build that drew different numbers on every run wrote its own stamp and then
matched it: the check measured itself. 31 Dec: the covers were seeded with
Python's salted hash(), so all 9,544 covers changed on every build and every
commit touched ~19,000 files - and this guard passed every time.

So it builds twice, in two separate directories, and compares the two results
file by file. Nothing saved is trusted; the second build is the witness. It also
compares the first build against the pages in this checkout, which keeps the
original question ("are the committed pages the ones this code produces from
this data?") answered.

  python scripts/check_build_reproduces.py             # two builds + compare
  python scripts/check_build_reproduces.py --selftest  # plant a random seed, must fail
"""
import argparse, filecmp, hashlib, json, os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Inputs the build reads. Everything else in the tree is an output of it.
INPUT_DIRS = ("scripts", ".github", ".git", "__pycache__")
# Every file that goes into the asset version hash: a file the build READS but
# the staged tree does not carry makes the two builds differ on every page that
# quotes ?v= (31 Dec: theme.js, 9,636 pages "different" for one missing input).
INPUT_FILES = (os.path.join("assets", "style.css"), os.path.join("assets", "app.js"),
               os.path.join("assets", "theme.js"))

# Written by the gates that run AFTER the build, on purpose: they are not the
# build's output, so comparing them would report a difference that is not one.
# The stamp is a measuring tool, not an output. Comparing it against a fresh
# build compares the ruler with itself: the only file that ever differed was the
# stamp, in every run, while two builds agreed on all 19,256 others. Excluding
# exactly this one file keeps every real data file in the comparison.
EXCLUDE_FROM_CHECKOUT = {"data/build_stamp.json"}

POST_BUILD = {"run_log.json", "redirect_diag.json", "quarantine.json",
              "last_failure.json", "similarity_review.json", "first50_review.json",
              "rejected_fields.json", "rights_check.json", "crawl_check.json",
              "halal_review.json", "no-description.json"}


def stage(dst, src=ROOT):
    """Copy the inputs the build needs into an empty directory."""
    os.makedirs(os.path.join(dst, "assets", "covers"), exist_ok=True)
    os.makedirs(os.path.join(dst, "book"), exist_ok=True)
    os.makedirs(os.path.join(dst, "cat"), exist_ok=True)
    shutil.copytree(os.path.join(src, "scripts"), os.path.join(dst, "scripts"),
                    ignore=shutil.ignore_patterns("__pycache__"))
    os.makedirs(os.path.join(dst, "data"), exist_ok=True)
    for f in sorted(os.listdir(os.path.join(src, "data"))):
        if f.endswith(".json"):
            shutil.copy2(os.path.join(src, "data", f), os.path.join(dst, "data", f))
    for f in INPUT_FILES:
        s = os.path.join(src, f)
        if os.path.exists(s):
            shutil.copy2(s, os.path.join(dst, f))
    # The code hash covers this file, so the staged tree has to carry it or the
    # two hashes differ for a reason that is not the code.
    wf = os.path.join(".github", "workflows", "daily.yml")
    if os.path.exists(os.path.join(src, wf)):
        os.makedirs(os.path.join(dst, ".github", "workflows"), exist_ok=True)
        shutil.copy2(os.path.join(src, wf), os.path.join(dst, wf))


def build(dst):
    r = subprocess.run([sys.executable, os.path.join(dst, "scripts", "build.py")],
                       cwd=dst, capture_output=True, text=True)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def tree(dst):
    """Every file the build wrote, as relpath -> content hash."""
    out = {}
    for base, dirs, files in os.walk(dst):
        rel_base = os.path.relpath(base, dst)
        if rel_base.split(os.sep)[0] in INPUT_DIRS:
            continue
        for f in files:
            rel = os.path.normpath(os.path.join(rel_base, f)) if rel_base != "." else f
            if rel in INPUT_FILES:
                continue
            if rel_base == "data" and f in POST_BUILD:
                continue
            try:
                out[rel] = hashlib.sha256(open(os.path.join(base, f), "rb").read()).hexdigest()[:16]
            except OSError:
                pass
    return out


def compare(a, b, label, limit=10):
    """Report the files whose content differs between two trees."""
    only_a = sorted(set(a) - set(b))
    only_b = sorted(set(b) - set(a))
    diff = sorted(k for k in set(a) & set(b) if a[k] != b[k])
    if not (only_a or only_b or diff):
        print("ok: %s - %d file(s) identical" % (label, len(a)))
        return []
    problems = []
    if diff:
        problems.append("%s: %d file(s) differ, e.g. %s" % (label, len(diff), ", ".join(diff[:limit])))
    if only_a:
        problems.append("%s: %d file(s) only in the first, e.g. %s"
                        % (label, len(only_a), ", ".join(only_a[:limit])))
    if only_b:
        problems.append("%s: %d file(s) only in the second, e.g. %s"
                        % (label, len(only_b), ", ".join(only_b[:limit])))
    return problems


def checkout_problems(build_tree, checkout_tree):
    """The checkout against a fresh build, with the ruler left out of both sides."""
    bt = {k: v for k, v in build_tree.items() if k not in EXCLUDE_FROM_CHECKOUT}
    ct = {k: v for k, v in checkout_tree.items() if k not in EXCLUDE_FROM_CHECKOUT}
    return compare(bt, {k: ct[k] for k in bt if k in ct}, "this checkout vs a fresh build")


def _run_selftest(a_tree, tmp):
    """Plant a random seed in a copy of the code: the comparison must notice."""
    c = os.path.join(tmp, "C")
    stage(c)
    p = os.path.join(c, "scripts", "build.py")
    src = open(p, encoding="utf-8").read()
    planted = 'seed = abs(hash(b["id"])) % 10000'
    marker = "seed = int(hashlib.sha256(b[\"id\"].encode(\"utf-8\")).hexdigest()[:8], 16) % 10000"
    if marker in src:
        src = src.replace(marker, planted, 1)
    else:
        # the seed moved: patch whatever line starts with "seed ="
        lines = src.split("\n")
        for i, l in enumerate(lines):
            if l.strip().startswith("seed ="):
                lines[i] = "    " + planted
                break
        src = "\n".join(lines)
    open(p, "w", encoding="utf-8").write(src)
    rc, out = build(c)
    if rc != 0:
        print("FAIL: the planted copy did not build: %s" % out[-300:])
        return 1
    # The exclusion is only allowed to cover the stamp. Plant a difference in a
    # real data file and the checkout comparison must still name it.
    checkout = dict(a_tree)
    planted_key = "data/books.json"
    if planted_key in checkout:
        checkout[planted_key] = "0" * 16
        if not checkout_problems(a_tree, checkout):
            print("FAIL: a planted difference in %s was NOT caught - the exclusion "
                  "is too wide" % planted_key)
            return 1
        print("ok: a planted difference in %s was caught" % planted_key)
    problems = compare(a_tree, tree(c), "planted random seed vs the clean build")
    if problems:
        print("ok: the planted random seed was caught")
        return 0
    print("FAIL: a random seed in the build was NOT caught - this check cannot see "
          "a build that draws different numbers each run")
    return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true",
                    help="also prove the comparison fails on a build with a random seed")
    ap.add_argument("--keep", action="store_true", help="keep the two build directories")
    a = ap.parse_args()
    tmp = tempfile.mkdtemp(prefix="qannas-repro-")
    problems = []
    try:
        d1, d2 = os.path.join(tmp, "A"), os.path.join(tmp, "B")
        stage(d1)
        stage(d2)
        rc1, out1 = build(d1)
        if rc1 != 0:
            print("FAIL: the first build failed\n%s" % out1[-1500:])
            return 1
        t1 = tree(d1)
        rc2, out2 = build(d2)
        if rc2 != 0:
            print("FAIL: the second build failed\n%s" % out2[-1500:])
            return 1
        t2 = tree(d2)
        problems += compare(t1, t2, "two builds of the same tree")
        # Only the files the build writes: the checkout also holds the repo's
        # own files (.github, RUNBOOK, .gitignore), which the build never writes.
        problems += checkout_problems(t1, tree(ROOT))
        if a.selftest:
            bad = _run_selftest(t1, tmp)
            if bad:
                problems.append("selftest: a random seed was not caught")
        if problems:
            print("FAIL: the build does not reproduce")
            for p in problems:
                print("  - %s" % p)
            return 1
        print("ok: two builds agree, and this checkout is the tree they produce")
        return 0
    finally:
        if a.keep:
            print("kept:", tmp)
        else:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())

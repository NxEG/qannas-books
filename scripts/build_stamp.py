# -*- coding: utf-8 -*-
"""The hashes that say what produced the pages, in one place.

Both build.py (which writes the stamp) and check_build_reproduces.py (which
compares against it) ask these functions, so the two cannot drift apart.

The data hash covers the files the build reads. Files that later gates write
are left out on purpose: similarity_review.json, last_failure.json and
run_log.json are written after the build, and including them made the guard
report "the data changed after the build" for a run that was correct.
"""
import hashlib, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")

# Declared in one place, not discovered one failure at a time. Three times in
# one day the build guard failed because a file was written after the build
# (run_log, first50_review, rejected_fields) and each time the file was added
# to the list by hand; the next writer broke it again. A file that changes
# after the build and is not declared here is a failure the guard NAMES.

# Written by the build itself.
BUILD_OUTPUTS = {"build_stamp.json", "page_hashes.json", "books.json",
                 "held_records.json", "published_ids.json"}

# Written by the gates that run after the build, on purpose.
POST_BUILD_OUTPUTS = {"similarity_review.json", "first50_review.json",
                      "redirect_diag.json",   # written by redirect_check.py, read by nobody
                      "quarantine.json", "rejected_fields.json",
                      "last_failure.json", "run_log.json", "updates.json"}

NOT_INPUTS = BUILD_OUTPUTS | POST_BUILD_OUTPUTS


def hfiles(paths):
    """Hash the files' contents and their paths INSIDE the repo.

    30 Dec: the absolute path went into the hash, so the same commit hashed
    d6d0c2c6 in CI, 635e5dcf in a clean export and af969900 in the working copy.
    The guard says "are the committed pages the ones this code produces from this
    data", and with a location-dependent hash it could only ever answer for one
    directory: it cried wolf anywhere else and could never compare a page against
    the code that made it in another checkout.
    """
    m = hashlib.sha256()
    for p in sorted(paths, key=lambda x: os.path.relpath(x, ROOT)):
        try:
            m.update(os.path.relpath(p, ROOT).encode("utf-8"))
            m.update(open(p, "rb").read())
        except OSError:
            pass
    return m.hexdigest()[:16]


def code_hash():
    sd = os.path.join(ROOT, "scripts")
    return hfiles([os.path.join(sd, f) for f in os.listdir(sd) if f.endswith(".py")]
                  + [os.path.join(ROOT, ".github", "workflows", "daily.yml")])


def data_hash():
    return hfiles([os.path.join(D, f) for f in os.listdir(D)
                   if f.endswith(".json") and f not in NOT_INPUTS])


def changed_after(stamp_time, declared=None):
    """Data files written after the build that nobody declared.

    The guard must say which file it is looking at, and why: "the data changed
    after the build" sent me to the log three times today to find a filename
    the check already knew.
    """
    import datetime
    declared = set(declared if declared is not None else NOT_INPUTS)
    # The stamp FILE's own mtime is the moment the build stopped writing; the
    # timestamp inside it is only accurate to the second, which is how a file
    # written one second later slipped past the first version of this check.
    try:
        t = os.path.getmtime(os.path.join(D, "build_stamp.json"))
    except OSError:
        try:
            t = datetime.datetime.strptime(stamp_time, "%Y-%m-%dT%H:%M:%SZ").replace(
                tzinfo=datetime.timezone.utc).timestamp()
        except Exception:  # noqa: BLE001
            return []
    out = []
    for f in sorted(os.listdir(D)):
        if not f.endswith(".json") or f in declared:
            continue
        p = os.path.join(D, f)
        try:
            if os.path.getmtime(p) > t:
                out.append(f)
        except OSError:
            pass
    return out


def page_hash(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()[:16]

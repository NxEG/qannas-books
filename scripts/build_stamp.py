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

# Written by the build or by the gates that run after it: not inputs. Run 86
# failed on rejected_fields.json, which field_rejects.py writes after the build:
# the guard was right about the rule and wrong about the file. The code
# hash and the page hashes are what make this guard strong; the data hash is the
# second signal, and it must not fire on a file the build itself just wrote.
NOT_INPUTS = {"build_stamp.json", "page_hashes.json", "books.json",
              "held_records.json", "published_ids.json", "first50_review.json",
              "quarantine.json", "similarity_review.json", "last_failure.json",
              "run_log.json", "updates.json", "rejected_fields.json"}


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
    return hfiles([os.path.join(D, f) for f in os.listdir(D)
                   if f.endswith(".json") and f not in NOT_INPUTS])


def page_hash(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()[:16]

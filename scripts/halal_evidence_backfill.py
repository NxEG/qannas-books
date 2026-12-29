# -*- coding: utf-8 -*-
"""Give every halal removal the evidence behind it, and open a review queue.

The owner's decision, 27 Dec: a removal that records only the group name cannot
be reviewed. Nobody can tell whether the filter caught the book or a bad
generated description, and a filter that decides in people's lives without a
record is a black box. So each removal carries the field and the exact text that
fired, and every removal sits in a queue until someone reads it.

Removals made before this existed are reconstructed from git: the newest commit
whose data/books.json still contained the record is the state the filter saw.
Where the filter no longer fires on that state, the evidence is *missing* and
the entry says so. It is not guessed, and the record is not restored: a return
is an explicit edit, never a side effect.
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import halal_filter  # noqa: E402


def _git(*args):
    return subprocess.run(("git",) + args, cwd=ROOT, capture_output=True, text=True).stdout


def _commits_with_books(limit=80):
    out = _git("log", "--format=%H", "-n", str(limit), "--", "data/books.json")
    return [c for c in out.split() if c]


def _field_at(commit, path):
    out = subprocess.run(("git", "show", "%s:%s" % (commit, path)),
                         cwd=ROOT, capture_output=True, text=True).stdout
    if not out.strip():
        return {}
    try:
        return json.loads(out)
    except Exception:
        return {}


def _generated_text(commit, rid):
    """The description we were showing for this record when it was removed.

    The filter runs on what the page says, and that text is built from the
    book's own text, so a removal can come from a generated description that
    the record itself never carried. Reconstructing only the record would leave
    those removals unexplained.
    """
    d = _field_at(commit, "data/descriptions.json")
    e = d.get(rid) if isinstance(d, dict) else None
    if isinstance(e, dict) and (e.get("text") or "").strip():
        return "desc", e["text"]
    c = _field_at(commit, "data/content.json")
    e = c.get(rid) if isinstance(c, dict) else None
    if isinstance(e, dict) and (e.get("about") or "").strip():
        return "about", e["about"]
    return None, ""


def _books_at(commit):
    out = subprocess.run(("git", "show", "%s:data/books.json" % commit),
                         cwd=ROOT, capture_output=True, text=True).stdout
    if not out.strip():
        return {}
    try:
        return {b["id"]: b for b in json.loads(out) if b.get("id")}
    except Exception:
        return {}


def main():
    path = os.path.join(DATA, "halal_removed.json")
    removed = json.load(open(path, encoding="utf-8"))
    want = [e["id"] for e in removed if e.get("id") and not e.get("field")]
    found = {}
    if want:
        print("reconstructing evidence for %d removal(s) from git" % len(want))
        for commit in _commits_with_books():
            left = [i for i in want if i not in found]
            if not left:
                break
            books = _books_at(commit)
            for i in left:
                if i in books:
                    found[i] = (books[i], commit)
        print("  found the pre-removal record for %d of %d" % (len(found), len(want)))

    books_now = {}
    try:
        books_now = {b["id"]: b for b in json.load(open(os.path.join(DATA, "books.json"), encoding="utf-8"))}
    except Exception:
        pass

    for e in removed:
        if e.get("field"):
            # Evidence present: the entry is no longer unexplained.
            e.pop("evidence_missing", None)
            e.pop("evidence_note", None)
            continue
        hit = found.get(e["id"])
        if hit:
            rec, commit = hit
            ev = halal_filter.blocked_evidence(rec)
            if ev:
                e["field"] = ev["field"]
                e["matched"] = ev["matched"]
                e["text"] = ev["text"]
                e["evidence_from"] = "git:%s" % commit[:11]
                continue
        # Not in the record: look at what the page was saying about it.
        for commit in _commits_with_books():
            kind, text = _generated_text(commit, e["id"])
            if not kind:
                continue
            g = halal_filter.blocked(text)
            if g:
                e["field"] = kind + " (generated)"
                e["matched"] = halal_filter._matched(text, g)
                e["text"] = text
                e["evidence_from"] = "git:%s" % commit[:11]
                e.pop("evidence_missing", None)
                e.pop("evidence_note", None)
                break
        if e.get("field"):
            continue
        e["evidence_missing"] = True
        e["evidence_note"] = ("the record's text no longer fires the filter, so the "
                              "field and text that removed it are not recoverable")
    json.dump(removed, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    entries = []
    for e in removed:
        entries.append({
            "id": e.get("id"),
            "title": e.get("title"),
            "reason": e.get("reason"),
            "removed_at": e.get("removed_at"),
            "field": e.get("field"),
            "matched": e.get("matched"),
            "text": e.get("text"),
            "evidence_from": e.get("evidence_from"),
            "evidence_missing": bool(e.get("evidence_missing")),
            "state": "published-again" if e.get("id") in books_now else "stub-only",
            # A decision recorded on the removal travels into the queue: a run
            # must not reopen a question that was already closed (29 Dec).
            "verdict": e.get("decision") and "closed-out" or "unread",
            "decision": e.get("decision") or "",
        })
    q = {"generated_at": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
         "note": ("Every record the halal filter removed, with the field and text that "
                  "removed it. A record here never returns on its own: restoring one is "
                  "an explicit edit to data/halal_removed.json."),
         "count": len(entries),
         "unread": sum(1 for x in entries if x["verdict"] == "unread"),
         "evidence_missing": sum(1 for x in entries if x["evidence_missing"]),
         "entries": entries}
    json.dump(q, open(os.path.join(DATA, "halal_review.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("halal_removed.json: %d entries | evidence missing: %d | still published: %d"
          % (len(entries), q["evidence_missing"],
             sum(1 for x in entries if x["state"] == "published-again")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Record who refreshed the catalogue and when (auto cron vs manual)."""
import json, os, sys, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "data", "run_log.json")
kind = sys.argv[1] if len(sys.argv) > 1 else "manual"
# A run that failed still happened. The log used to be written only on the way
# to a commit, so a failed run left no line at all and the next check read
# "newest scheduled run: 23:51" while three runs had happened since (28 Dec).
status = "success"
if "--status" in sys.argv:
    i = sys.argv.index("--status")
    if i + 1 < len(sys.argv):
        status = sys.argv[i + 1]
log = []
if os.path.exists(P):
    try:
        log = json.load(open(P, encoding="utf-8"))
    except Exception:
        log = []
items = 0
try:
    items = len(json.load(open(os.path.join(ROOT, "data", "books.json"), encoding="utf-8")))
except Exception:
    pass
# A failed run publishes nothing. Its working tree can hold records that never
# reached the site (31 Dec: run 117 recorded 9,581 from a tree it never
# committed, and the next run's row read -33 — a drop nobody could explain from
# the catalogue). The row must always carry the PUBLISHED count, so a failure
# keeps the previous number and says it published nothing.
published = status == "success"
if not published:
    _prev = log[-1].get("items") if log else None
    items = _prev if isinstance(_prev, int) else 0
# The day's numbers belong with the run, not in a separate file nobody joins:
# how many records were added in Arabic and how many in any other language.
# These are THIS run's numbers: collect.py rewrites the newest updates.json
# entry on every run, so the newest entry is the one to read. Matching on
# today's date lost them whenever a run straddled UTC midnight (collect ran
# before it, mark_run after it) and the log showed null (run 49, 26 Dec).
today = datetime.date.today().isoformat()
added_ar = added_other = numbers_for = None
try:
    upd = json.load(open(os.path.join(ROOT, "data", "updates.json"), encoding="utf-8"))
    if upd:
        e = upd[-1]
        numbers_for = e.get("date")
        added_ar = e.get("added_arabic")
        added_other = e.get("added_other")
except Exception:
    pass
backlog_waiting = None
try:
    backlog_waiting = len(json.load(open(os.path.join(ROOT, "data", "title_ar_backlog.json"), encoding="utf-8")))
except Exception:
    pass
# added_arabic/added_other are the DAY's numbers (every record published today,
# from every run of that day), not this run's. 29 Dec: a run's row said 18 added
# while that run's own delta was 6, and the row read like six records had gone
# missing. A number whose scope is unstated gets read as the scope the reader
# assumes, so the row now says which is which and carries its own delta.
_prev_items = log[-1].get("items") if log else None
log.append({"ts": datetime.datetime.utcnow().replace(microsecond=0).isoformat() + "Z",
            "type": kind, "status": status, "items": items,
            "items_delta": ((items - _prev_items) if (published and isinstance(_prev_items, int))
                            else (0 if not published else None)),
            "published": published,
            "added_arabic": added_ar, "added_other": added_other,
            "numbers_scope": "day" if numbers_for else None,
            "numbers_for": numbers_for,
            "backlog_waiting": backlog_waiting})
json.dump(log[-40:], open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("run recorded:", kind, status, items)

# One number that has to fall every day: pages whose title is Latin only and
# still has no hand-written Arabic title.
try:
    bp = os.path.join(ROOT, "data", "title_ar_backlog.json")
    waiting = len(json.load(open(bp, encoding="utf-8"))) if os.path.exists(bp) else 0
    print("latin titles waiting for a hand-written Arabic title: %d" % waiting)
except Exception:
    pass

# The day's report has to say what is held back and why: a quarantined page is
# invisible to search engines until a person releases it.
try:
    q = json.load(open(os.path.join(ROOT, "data", "quarantine.json"), encoding="utf-8"))
    recs = q.get("records") or []
    print("quarantine: %d pages held" % len(recs))
    for r in recs[:10]:
        print("  - %s | %s | score %.2f | volume differs: %s | since %s"
              % (r.get("id"), (r.get("title") or "")[:40], r.get("score") or 0,
                 r.get("volume_differs"), r.get("since")))
    if q.get("stale"):
        print("  ALERT: held 48h without review:", ", ".join(q["stale"][:10]))
except Exception:
    pass

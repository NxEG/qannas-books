"""Record who refreshed the catalogue and when (auto cron vs manual)."""
import json, os, sys, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "data", "run_log.json")
kind = sys.argv[1] if len(sys.argv) > 1 else "manual"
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
# The day's numbers belong with the run, not in a separate file nobody joins:
# how many records were added in Arabic and how many in any other language.
today = datetime.date.today().isoformat()
added_ar = added_other = None
try:
    upd = json.load(open(os.path.join(ROOT, "data", "updates.json"), encoding="utf-8"))
    for e in reversed(upd):
        if e.get("date") == today:
            added_ar = e.get("added_arabic")
            added_other = e.get("added_other")
            break
except Exception:
    pass
backlog_waiting = None
try:
    backlog_waiting = len(json.load(open(os.path.join(ROOT, "data", "title_ar_backlog.json"), encoding="utf-8")))
except Exception:
    pass
log.append({"ts": datetime.datetime.utcnow().replace(microsecond=0).isoformat() + "Z",
            "type": kind, "items": items,
            "added_arabic": added_ar, "added_other": added_other,
            "backlog_waiting": backlog_waiting})
json.dump(log[-40:], open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("run recorded:", kind, items)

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

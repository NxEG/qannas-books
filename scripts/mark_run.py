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
log.append({"ts": datetime.datetime.utcnow().replace(microsecond=0).isoformat() + "Z",
            "type": kind, "items": items})
json.dump(log[-40:], open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("run recorded:", kind, items)

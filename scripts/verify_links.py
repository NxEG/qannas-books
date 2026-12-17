"""Bounded, resumable link health check.

Each run verifies a slice of the catalogue (default 350 items), oldest-checked
first, so a full sweep completes across a few nightly runs instead of one long
job. Failures fall back to the item's source record page.
"""
import json, os, sys, time, datetime, concurrent.futures as cf, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "data", "books.json")
STATE = os.path.join(ROOT, "data", "link_state.json")
UA = {"User-Agent": "QannasBooksBot/1.0 (+https://nxeg.github.io/qannas-books/)"}
SLICE = int(os.environ.get("VERIFY_SLICE", "350"))
TODAY = datetime.date.today().isoformat()

books = json.load(open(P, encoding="utf-8"))
state = {}
if os.path.exists(STATE):
    try:
        state = json.load(open(STATE, encoding="utf-8"))
    except Exception:
        state = {}

def age(b):
    return state.get(b["id"], "")

todo = sorted(books, key=lambda b: age(b))[:SLICE]
print("verifying", len(todo), "of", len(books))

def check(b):
    url = b["file_url"]
    for _ in range(2):
        try:
            req = urllib.request.Request(url, method="HEAD", headers=UA)
            with urllib.request.urlopen(req, timeout=20) as r:
                ct = (r.headers.get("Content-Type") or "").lower()
                if r.status < 400 and ("pdf" in ct or "octet-stream" in ct or ct == ""):
                    return b, True
        except Exception:
            time.sleep(0.5)
    return b, False

ok = bad = 0
with cf.ThreadPoolExecutor(max_workers=24) as ex:
    for b, fine in ex.map(check, todo):
        state[b["id"]] = TODAY
        if fine:
            ok += 1
        else:
            bad += 1
            b["file_url"] = b["source_url"]
            b["format"] = "عرض"

json.dump(books, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump(state, open(STATE, "w", encoding="utf-8"))
print("ok", ok, "fell back", bad)

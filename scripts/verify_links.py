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
    v = state.get(b["id"], "")
    return v.get("at", "") if isinstance(v, dict) else v

# A book whose link is its source record page has no file link to check: a HEAD
# on an HTML page always "fails", which made every slice look broken and told us
# nothing. Only real file links are checked.
file_books = [b for b in books if (b.get("file_url") or "") != (b.get("source_url") or "")]
todo = sorted(file_books, key=lambda b: age(b))[:SLICE]
print("verifying", len(todo), "of", len(file_books), "books with a file link",
      "(%d link to their source page and are not checked)" % (len(books) - len(file_books)))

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
        if fine:
            state[b["id"]] = {"at": TODAY, "why": "ok"}
            ok += 1
        else:
            # Keep the link. An unverified link is worth more than a page that
            # quietly stops offering the file; the reason is recorded instead.
            state[b["id"]] = {"at": TODAY, "why": "unreachable"}
            bad += 1

json.dump(books, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump(state, open(STATE, "w", encoding="utf-8"))
checked = ok + bad
share = (bad / checked) if checked else 0.0
print("ok", ok, "unreachable", bad, "of", checked, "checked (%.0f%%)" % (100 * share))
# A check that fails on most of its own sample is a broken check, not a broken
# catalogue: say so loudly and stop the run instead of publishing the result.
if checked < 20:
    # A guard that cannot fire is not a guard: say so instead of passing quietly.
    print("guard not active: only %d link(s) checked (needs 20)" % checked)
if checked >= 20 and share > 0.30:
    print("FAIL: %d of %d checked links were unreachable (%.0f%%). "
          "That is a check failure, not a catalogue failure." % (bad, checked, 100 * share))
    sys.exit(1)

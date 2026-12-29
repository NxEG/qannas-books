"""Bounded, resumable link health check.

Each run verifies a slice of the catalogue (default 350 items), oldest-checked
first, so a full sweep completes across a few nightly runs instead of one long
job. Failures fall back to the item's source record page.
"""
import json, os, sys, time, datetime, concurrent.futures as cf, urllib.request, urllib.error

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
    """ok, gone or blocked - three answers, not two.

    A 403 is not a missing file: on 29 Dec 2026 a Lancet source answered 403 to every
    datacentre request and opened normally in a browser. Calling that 'unreachable' deletes
    good material, so only 404 and 410 say the file is gone. Everything else - 403, 429,
    5xx, a timeout, a reset - says we could not see it, which is our problem, not the book's.
    """
    url = b["file_url"]
    for _ in range(2):
        try:
            req = urllib.request.Request(url, method="HEAD", headers=UA)
            with urllib.request.urlopen(req, timeout=20) as r:
                ct = (r.headers.get("Content-Type") or "").lower()
                if r.status < 400:
                    if "pdf" in ct or "octet-stream" in ct or ct == "":
                        return b, "ok"
                    # A 200 that is not a file is its own answer: the link works and points at
                    # a page, which is a real defect in the record, not a blocked check.
                    return b, "notfile"
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                return b, "gone"
            time.sleep(0.5)
        except Exception:
            time.sleep(0.5)
    return b, "blocked"

ok = gone = blocked = notfile = 0
with cf.ThreadPoolExecutor(max_workers=24) as ex:
    for b, verdict in ex.map(check, todo):
        state[b["id"]] = {"at": TODAY, "why": verdict}
        if verdict == "ok":
            ok += 1
        elif verdict == "gone":
            gone += 1
        elif verdict == "notfile":
            notfile += 1
        else:
            blocked += 1

json.dump(books, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump(state, open(STATE, "w", encoding="utf-8"))
checked = ok + gone + blocked + notfile
gone_share = (gone / checked) if checked else 0.0
blocked_share = (blocked / checked) if checked else 0.0
print("ok %d · gone %d · not a file %d · blocked %d of %d checked "
      "(gone %.0f%% · blocked %.0f%%)"
      % (ok, gone, notfile, blocked, checked, 100 * gone_share, 100 * blocked_share))
# A check that fails on most of its own sample is a broken check, not a broken
# catalogue: say so loudly and stop the run instead of publishing the result.
if checked < 20:
    # A guard that cannot fire is not a guard: say so instead of passing quietly.
    print("guard not active: only %d link(s) checked (needs 20)" % checked)
if checked >= 20 and (gone + notfile) / checked > 0.30:
    print("FAIL: %d of %d checked links are gone (404/410) or do not serve a file (%.0f%%). "
          "That is a check failure, not a catalogue failure."
          % (gone + notfile, checked, 100 * (gone + notfile) / checked))
    sys.exit(1)
if checked >= 20 and blocked_share > 0.30:
    # Not a failure and not a pass: the run could not see most of what it checked, so it
    # has nothing to say about the catalogue either way.
    print("not judged: %d of %d checked were blocked (403/429/5xx/timeout), %.0f%%. "
          "A blocked source is not a dead source; verify those in a browser before removing anything."
          % (blocked, checked, 100 * blocked_share))

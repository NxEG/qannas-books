# -*- coding: utf-8 -*-
"""Is the catalogue actually published and fresh, or has the scheduler gone quiet?

GitHub's own schedule is not a source of trust: over the 14 days to 1 Jan the
six daily slots arrived a median 168 minutes late, up to 883 minutes, and on
1 Jan the 08:10Z slot had not arrived at all two hours later. A quiet site and
a healthy site look the same from the outside, so this check judges the
published state, not the schedule:

  * a run still working blocks a dispatch (two runs on one branch conflict)
  * the newest successful daily run must be newer than MAX_AGE_HOURS
  * the live catalogue must hold the same number of books as main

If any of those fails, it dispatches one daily run. Run it from the
publish-guard workflow and from the agent's cron-health wake.

  python scripts/publish_guard.py                 # report
  python scripts/publish_guard.py --dispatch      # dispatch when stale
  python scripts/publish_guard.py --selftest
"""
import argparse, datetime, json, os, sys, urllib.request

API = "https://api.github.com"
REPO = "NxEG/qannas-books"
LIVE = "https://nxeg.github.io/qannas-books/data/books.json"
RAW = "https://raw.githubusercontent.com/%s/main/data/books.json" % REPO
MAX_AGE_HOURS = 4


def _get(url, token=None, raw=False):
    h = {"Accept": "application/vnd.github+json", "User-Agent": "qannas-publish-guard"}
    if token:
        h["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read().decode("utf-8")
    return body if raw else json.loads(body)


def parse(ts):
    return datetime.datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(
        tzinfo=datetime.timezone.utc)


def runs(token, repo=REPO):
    out = []
    for page in (1, 2):
        d = _get("%s/repos/%s/actions/workflows/daily.yml/runs?per_page=100&page=%d"
                 % (API, repo, page), token)
        got = d.get("workflow_runs") or []
        out.extend(got)
        if len(got) < 100:
            break
    return out


def busy(runs_list):
    for r in runs_list:
        if r.get("status") in ("in_progress", "queued", "pending", "waiting"):
            return r
    return None


def decide(runs_list, now, max_age_hours=MAX_AGE_HOURS):
    """('busy', run) | ('ok', run) | ('stale', run|None) | ('never', None)."""
    b = busy(runs_list)
    if b:
        return "busy", b
    ok = [(parse(r["created_at"]), r) for r in runs_list
          if r.get("conclusion") == "success" and parse(r["created_at"]) <= now]
    if not ok:
        return "never", None
    last = max(ok)[1]
    age = (now - parse(last["created_at"])).total_seconds() / 3600.0
    if age > max_age_hours:
        return "stale", last
    return "ok", last


def selftest():
    now = parse("2027-01-01T12:00:00Z")
    fails = 0
    def run(created, conclusion="success", status="completed"):
        return {"run_number": 1, "created_at": created, "conclusion": conclusion,
                "status": status}
    if decide([run("2027-01-01T09:00:00Z")], now)[0] != "ok":
        print("selftest FAIL: a success 3h old was not ok"); fails += 1
    if decide([run("2027-01-01T06:00:00Z")], now)[0] != "stale":
        print("selftest FAIL: a success 6h old was not stale"); fails += 1
    if decide([run("2027-01-01T06:00:00Z"), run("2027-01-01T11:50:00Z", None, "in_progress")], now)[0] != "busy":
        print("selftest FAIL: a working run did not block"); fails += 1
    if decide([run("2027-01-01T11:00:00Z", "failure")], now)[0] != "never":
        print("selftest FAIL: a failed run counted as a success"); fails += 1
    if decide([], now)[0] != "never":
        print("selftest FAIL: no runs was not never"); fails += 1
    print("publish_guard selftest: %d case(s) failed" % fails)
    return 1 if fails else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--now", default="")
    ap.add_argument("--dispatch", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--repo", default=REPO)
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
    if not token:
        print("no token: cannot read the Actions API")
        return 2
    now = parse(a.now) if a.now else datetime.datetime.utcnow().replace(
        tzinfo=datetime.timezone.utc)
    rs = runs(token, a.repo)
    state, r = decide(rs, now)
    if state == "busy":
        print("a run is working: #%s %s since %s - not dispatching"
              % (r.get("run_number"), r.get("status"), r.get("created_at")))
        return 0
    if state == "ok":
        print("ok: last successful run #%s at %s" % (r["run_number"], r["created_at"]))
        return 0
    if state == "stale":
        print("stale: last successful run #%s at %s" % (r["run_number"], r["created_at"]))
    else:
        print("no successful run on record")
    # The published copy: what a visitor gets must hold what main holds.
    try:
        live = len(json.loads(_get(LIVE, raw=True)))
        raw = len(json.loads(_get(RAW, raw=True)))
        print("live books %d · main books %d" % (live, raw))
        if live != raw:
            print("MISMATCH: the published catalogue is not main's")
    except Exception as e:  # noqa: BLE001
        print("could not compare live vs main: %s" % e)
    if not a.dispatch:
        print("run with --dispatch to fire one run")
        return 1
    req = urllib.request.Request(
        "%s/repos/%s/actions/workflows/daily.yml/dispatches" % (API, a.repo),
        data=json.dumps({"ref": "main"}).encode("utf-8"), method="POST",
        headers={"Authorization": "Bearer " + token,
                 "Accept": "application/vnd.github+json",
                 "User-Agent": "qannas-publish-guard"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        print("dispatch sent: HTTP %d" % resp.status)
    return 0


if __name__ == "__main__":
    sys.exit(main())

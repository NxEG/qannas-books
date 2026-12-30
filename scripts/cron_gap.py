# -*- coding: utf-8 -*-
"""Is a scheduled slot actually missing, or is the log just quiet?

run_log.json records what a run did. A run that failed before the log was
fixed leaves no line at all, so "newest scheduled entry" said 23:51Z while a
scheduled run had fired at 06:08Z and failed (28 Dec). The Actions API knows
what happened; the log knows what was written.

The rule (28 Dec): dispatch only when a scheduled slot is more than two hours
past AND no successful run of any kind has been created since that slot. A
slot covered by a dispatch that succeeded needs nothing - another run would
only write an empty commit.

  python scripts/cron_gap.py                 # report
  python scripts/cron_gap.py --now 2026-12-28T10:00:00Z
  python scripts/cron_gap.py --dispatch      # dispatch for the missed slots
"""
import argparse, datetime, json, os, sys, urllib.request

SLOTS = (0, 4, 8, 12, 16, 20)     # minutes past the hour is 10, see the workflow
API = "https://api.github.com"
GRACE_HOURS = 2


def _get(url, token):
    req = urllib.request.Request(url, headers={
        "Authorization": "Bearer " + token,
        "Accept": "application/vnd.github+json",
        "User-Agent": "qannas-cron-gap"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def runs(token, repo, per_page=60):
    out = []
    page = 1
    while page <= 2:
        d = _get("%s/repos/%s/actions/workflows/daily.yml/runs?per_page=%d&page=%d"
                 % (API, repo, per_page, page), token)
        out.extend(d.get("workflow_runs") or [])
        if len(d.get("workflow_runs") or []) < per_page:
            break
        page += 1
    return out


def parse(ts):
    return datetime.datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(
        tzinfo=datetime.timezone.utc)


def slots_since(now, hours=24):
    """Every scheduled slot in the window, oldest first."""
    out = []
    start = now - datetime.timedelta(hours=hours)
    day = start.replace(hour=0, minute=10, second=0, microsecond=0)
    while day <= now:
        for h in SLOTS:
            s = day.replace(hour=h)
            if start <= s <= now:
                out.append(s)
        day += datetime.timedelta(days=1)
    return out


def evaluate(all_runs, now, grace_hours=GRACE_HOURS):
    """[(slot, state, covering_run)] — state is 'covered' or 'missed'.

    A run created AFTER the moment being judged cannot cover a slot: replaying
    the morning at 08:00Z must not see the 10:12Z run and call 04:10Z covered.
    """
    done = [(parse(r["created_at"]), r) for r in all_runs
            if r.get("conclusion") == "success" and parse(r["created_at"]) <= now]
    out = []
    for s in slots_since(now):
        if (now - s).total_seconds() < grace_hours * 3600:
            out.append((s, "too-early", None))
            continue
        cover = next((r for t, r in done if t > s), None)
        out.append((s, "covered" if cover else "missed", cover))
    return out


def selftest():
    busy = [{"run_number": 7, "status": "in_progress", "created_at": "x"}]
    idle = [{"run_number": 7, "status": "completed", "created_at": "x"}]
    if busy_run(busy) is None or busy_run(idle) is not None:
        print("FAIL: the busy-run check does not tell a working run from a finished one")
        return 1
    print("selftest: a working run blocks a dispatch, a finished one does not")
    """The decision rule, on made-up runs, so it can fail on purpose."""
    now = parse("2026-12-28T15:00:00Z")
    slot = parse("2026-12-28T12:10:00Z")
    fails = 0
    # 1) no success after the slot: missed
    rows = evaluate([{"created_at": "2026-12-28T08:05:00Z", "conclusion": "success",
                      "run_number": 1}], now)
    got = dict((s.strftime("%H:%M"), st) for s, st, _ in rows if s == slot)
    if got.get("12:10") != "missed":
        print("selftest FAIL: a slot with no success after it was not called missed"); fails += 1
    # 2) a success after the slot: covered
    rows = evaluate([{"created_at": "2026-12-28T12:40:00Z", "conclusion": "success",
                      "run_number": 2}], now)
    got = dict((s.strftime("%H:%M"), st) for s, st, _ in rows if s == slot)
    if got.get("12:10") != "covered":
        print("selftest FAIL: a slot with a success after it was called missed"); fails += 1
    # 3) a failure after the slot does not cover it
    rows = evaluate([{"created_at": "2026-12-28T12:40:00Z", "conclusion": "failure",
                      "run_number": 3}], now)
    got = dict((s.strftime("%H:%M"), st) for s, st, _ in rows if s == slot)
    if got.get("12:10") != "missed":
        print("selftest FAIL: a failed run was counted as covering the slot"); fails += 1
    # 4) a slot inside the grace window is not judged
    rows = evaluate([], parse("2026-12-28T13:00:00Z"))
    got = dict((s.strftime("%H:%M"), st) for s, st, _ in rows if s.strftime("%H:%M") == "12:10")
    if got.get("12:10") != "too-early":
        print("selftest FAIL: a slot inside the two-hour grace was judged"); fails += 1
    print("cron_gap selftest: %d case(s) failed" % fails)
    return 1 if fails else 0


def busy_run(runs_list):
    """The run that is still working, or None.

    Dispatching on top of a working run is how run 109 died on 30 Dec: two runs
    writing the same generated pages, a rebase conflict at the commit step.
    """
    for r in runs_list:
        if r.get("status") in ("in_progress", "queued", "pending"):
            return r
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--now", default="")
    ap.add_argument("--dispatch", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--repo", default="NxEG/qannas-books")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
    now = parse(a.now) if a.now else datetime.datetime.utcnow().replace(
        tzinfo=datetime.timezone.utc)
    if not token:
        print("no token: cannot read the Actions API")
        return 2
    rs = runs(token, a.repo)
    rows = evaluate(rs, now)
    missed = []
    for s, state, cover in rows:
        if state == "covered":
            mark = "covered by #%s at %s" % (cover["run_number"], cover["created_at"])
        elif state == "missed":
            mark = "MISSED"
        else:
            mark = "too early to tell"
        print("%s  %-12s %s" % (s.strftime("%Y-%m-%dT%H:%M:%SZ"), state, mark))
        if state == "missed":
            missed.append(s)
    if not missed:
        print("ok: every scheduled slot in the window is covered or too early")
        return 0
    print("missed slots: %d (oldest %s)" % (len(missed), missed[0].strftime("%Y-%m-%dT%H:%M:%SZ")))
    if not a.dispatch:
        print("run with --dispatch to fire one run for the oldest missed slot")
        return 1
    # Never dispatch on top of a run that is still working. 30 Dec: run 109 was
    # dispatched while run 108 was mid-build, their rebase conflicted on generated
    # pages, and 109 died at the commit step while the site looked healthy.
    # A concurrent run on the same branch costs more time than waiting.
    b = busy_run(rs)
    if b:
        print("not dispatching: run #%s is %s since %s - waiting for it"
              % (b.get("run_number"), b.get("status"), b.get("created_at")))
        return 0
    req = urllib.request.Request(
        "%s/repos/%s/actions/workflows/daily.yml/dispatches" % (API, a.repo),
        data=json.dumps({"ref": "main"}).encode("utf-8"), method="POST",
        headers={"Authorization": "Bearer " + token,
                 "Accept": "application/vnd.github+json",
                 "User-Agent": "qannas-cron-gap"})
    with urllib.request.urlopen(req, timeout=30) as r:
        print("dispatch sent: HTTP %d" % r.status)
    return 0


if __name__ == "__main__":
    sys.exit(main())

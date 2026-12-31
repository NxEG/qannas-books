# -*- coding: utf-8 -*-
"""Reading the archive's text is a favour, not a right — but say what you saw.

This used to print "the archive is throttling" and stop the run whenever fetches
failed. On 31 Dec that sentence sent two rounds of work to the wrong place: 63
of the failures were 401s on items that DO have a text file, and the real cause
was our own URL — the file name came out of the JSON metadata still escaped
(\\u0627\\u0644...) and we asked for a file literally named that.

So this gate reports the numbers it measured and draws no conclusion. It stops
the run only for the answers that mean the archive is refusing us (429, 5xx).
401/404 are printed and recorded: they are usually our bug, not their refusal,
and a gate that halts on them hides the bug behind a diagnosis.

  python scripts/check_toc_health.py
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "data", "toc_run.json")
CEILING = 0.128          # the share of refused fetches in the measured sample
BLOCKING = ("429", "5xx")


def _bucket(code):
    """429 and 5xx mean "slow down"; everything else is just a number."""
    c = str(code)
    if c == "429":
        return "429"
    if c[:1] == "5" and len(c) == 3 and c.isdigit():
        return "5xx"
    return c


def main():
    try:
        r = json.load(open(P, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        print("ok: no toc run recorded yet")
        return 0
    n = int(r.get("attempted") or 0)
    if not n:
        print("ok: the last run fetched nothing")
        return 0
    failed = int(r.get("fetch-failed") or 0)
    codes = {str(k): int(v) for k, v in (r.get("codes") or {}).items()}
    buckets = {}
    for c, v in codes.items():
        b = _bucket(c)
        buckets[b] = buckets.get(b, 0) + v
    breakdown = " · ".join("%s×%d" % (b, buckets[b])
                           for b in sorted(buckets, key=lambda x: -buckets[x])) or "none recorded"
    print("fetch-failed %d of %d (%.1f%%) — status breakdown: %s | extracted %d | read-none %d"
          % (failed, n, 100.0 * failed / n, breakdown,
             r.get("extracted") or 0, r.get("read-none") or 0))
    refused = sum(v for b, v in buckets.items() if b in BLOCKING)
    share = refused / n
    if not codes:
        print("note: this run recorded no status codes, so the ceiling falls back to "
              "every failure (%.1f%% of %d)" % (100.0 * failed / n, n))
        share = failed / n
    if share > CEILING:
        print("FAIL: the archive refused %d of %d fetches (%.1f%%, ceiling %.1f%%) — "
              "429/5xx are the answers that mean it is asking us to slow down. "
              "Set `python scripts/toc.py --limit` back to 400 and say so."
              % (refused, n, 100 * share, 100 * CEILING))
        return 1
    print("ok: no refusal pattern (%.1f%% refused, ceiling %.1f%%); 401/404 are recorded, "
          "not fatal — they are usually our own URL" % (100 * share, 100 * CEILING))
    return 0


if __name__ == "__main__":
    sys.exit(main())

# -*- coding: utf-8 -*-
"""Reading the archive's text is a favour, not a right.

Raising the table-of-contents scan to 600 books a run (28 Dec) is only safe
while the archive keeps answering. This looks at the LAST run only, not at a
lifetime average: throttling shows up as a run whose fetches fail, and an
average over 9,000 books would hide it.

  python scripts/check_toc_health.py
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "data", "toc_run.json")
CEILING = 0.128          # the share of failed fetches in the measured sample
THROTTLE = ("429", "503")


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
    share = failed / n
    print("last toc run: %d attempts | fetch-failed %d (%.1f%%) | extracted %d | read-none %d"
          % (n, failed, 100 * share, r.get("extracted") or 0, r.get("read-none") or 0))
    codes = r.get("codes") or {}
    throttled = {c: n2 for c, n2 in codes.items() if str(c) in THROTTLE}
    if throttled:
        print("FAIL: the archive answered with %s (%s) — it is asking us to slow down. "
              "Set `python scripts/toc.py --limit` back to 400 and say so."
              % ("/".join(sorted(throttled)), throttled))
        return 1
    if share > CEILING:
        print("FAIL: %.1f%% of fetches failed (ceiling %.1f%%) — the archive is throttling. "
              "Set `python scripts/toc.py --limit` back to 400 and say so." % (100 * share, 100 * CEILING))
        return 1
    print("ok: the archive is answering (%.1f%% failed, ceiling %.1f%%)" % (100 * share, 100 * CEILING))
    return 0


if __name__ == "__main__":
    sys.exit(main())

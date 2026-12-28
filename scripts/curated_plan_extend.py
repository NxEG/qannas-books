# -*- coding: utf-8 -*-
"""Keep the curated plan at the top of the catalogue, not at a fixed number.

The plan is the queue of records that deserve a description written from the
book's own text. Ordering is by downloads, and the downloads are the Internet
Archive's metadata for the item, not traffic on this site: a book downloaded
two million times at the Archive is in demand, and that is what the order is
for.

A plan of 6,629 records is an archive, not a plan, so this keeps a rolling
window: extend to --to (default 500) records, and when the unprocessed tail
drops under --floor (default 200), extend again by --grow (default 200).

  python scripts/curated_plan_extend.py            # extend to 500 if needed
  python scripts/curated_plan_extend.py --check    # report, change nothing
"""
import argparse, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")
PLAN = os.path.join(D, "curated_plan.json")
METRIC = os.path.join(D, "curated_metric.json")


def arabic(book):
    lang = (book.get("language_label") or "") + " " + (book.get("lang") or "")
    return "العربية" in lang or lang.strip().lower() in ("ar", "arabic") or (book.get("is_arabic") is True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--to", type=int, default=500)
    ap.add_argument("--floor", type=int, default=200)
    ap.add_argument("--grow", type=int, default=200)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()

    books = json.load(open(os.path.join(D, "books.json"), encoding="utf-8"))
    plan = json.load(open(PLAN, encoding="utf-8"))
    old = {e["id"]: e for e in plan.get("entries", [])}
    try:
        metric = {r["id"]: r for r in json.load(open(METRIC, encoding="utf-8")).get("records", [])}
    except Exception:  # noqa: BLE001
        metric = {}

    try:
        written = set(json.load(open(os.path.join(D, "curated_descriptions.json"), encoding="utf-8")))
    except Exception:  # noqa: BLE001
        written = set()

    pool = [b for b in books if arabic(b)]
    pool.sort(key=lambda b: -(b.get("downloads") or 0))
    size = max(a.to, len(old))
    chosen = pool[:size]

    entries = []
    for n, b in enumerate(chosen, 1):
        m = metric.get(b["id"]) or {}
        prev = old.get(b["id"]) or {}
        entries.append({
            "id": b["id"],
            # A record is done when its description is written, not when it was
            # measured: the two used to be the same flag and they drifted.
            "done": b["id"] in written,
            # The metric keeps "read" as the status and "usable" as a separate
            # boolean; the plan's `text` field is what the batch picks from, so
            # a readable record must be recorded as usable, not as "read".
            "text": ("usable" if m.get("usable") else (m.get("status") or prev.get("text") or "")),
            "chars": m.get("chars", prev.get("chars", 0)),
            "downloads_rank": n,
        })

    unmeasured = [e for e in entries if not e.get("text")]
    unprocessed = [e for e in entries if not e.get("done")]
    summary = {"entries": len(entries), "unmeasured": len(unmeasured),
               "unprocessed": len(unprocessed), "floor": a.floor, "grow": a.grow}
    print(json.dumps(summary, ensure_ascii=False))
    if a.check:
        return 0

    # The rolling window: when the unprocessed tail is short, take more records.
    if len(unprocessed) < a.floor and size < len(pool):
        print("tail under the floor: run again with --to %d" % (size + a.grow))
    plan["entries"] = entries
    plan["criterion"] = {"order": "downloads desc",
                         "note": "downloads are the Internet Archive's metadata for the item, "
                                 "not traffic on this site",
                         "language": "ar", "min_text_chars": 2000}
    plan["measured"] = {"entries": len(entries), "unmeasured": len(unmeasured)}
    json.dump(plan, open(PLAN, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("plan written: %d entries, %d unmeasured" % (len(entries), len(unmeasured)))
    return 0


if __name__ == "__main__":
    sys.exit(main())

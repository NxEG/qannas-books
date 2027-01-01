# -*- coding: utf-8 -*-
"""Read archive.org metadata for the undocumented records and sort them.

Classification only - reads, never writes the catalogue.
"""
import json, os, sys, time, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = "/tmp/rights_census.json"
API = "https://archive.org/metadata/%s"


def fetch(ident):
    for attempt in range(2):
        try:
            req = urllib.request.Request(API % urllib.parse.quote(ident),
                                         headers={"User-Agent": "qannas-census"})
            with urllib.request.urlopen(req, timeout=8) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # noqa: BLE001
            err = str(e)
            time.sleep(1 + attempt * 2)
    return {"_error": err}


def fields(ident):
    md = fetch(ident)
    if "_error" in md:
        return {"id": "ia-" + ident, "error": md["_error"]}
    m = md.get("metadata") or {}
    return {
        "id": "ia-" + ident,
        "pcs": (m.get("possible-copyright-status") or "").strip(),
        "licenseurl": (m.get("licenseurl") or "").strip(),
        "rights": (m.get("rights") or "").strip()[:200] if isinstance(m.get("rights"), str) else str(m.get("rights"))[:200],
        "date": str(m.get("date") or m.get("year") or "")[:40],
        "creator": str(m.get("creator") or "")[:120],
        "collection": m.get("collection") if isinstance(m.get("collection"), list) else ([m.get("collection")] if m.get("collection") else []),
        "access_restricted": str(m.get("access-restricted-item") or "").lower(),
    }


def main():
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
    books = json.load(open(os.path.join(ROOT, "data", "books.json"), encoding="utf-8"))
    U = [b for b in books if b.get("rights_label") == "بلا ترخيص موثّق"]
    done = {}
    if os.path.exists(OUT):
        done = {r["id"]: r for r in json.load(open(OUT, encoding="utf-8"))}
    todo = [b["src_id"] for b in U if b["id"] not in done][:limit]
    print("undocumented", len(U), "cached", len(done), "to fetch", len(todo))
    from concurrent.futures import as_completed
    with ThreadPoolExecutor(max_workers=24) as ex:
        futs = [ex.submit(fields, t) for t in todo]
        for i, f in enumerate(as_completed(futs)):
            r = f.result()
            done[r["id"]] = r
            if (i + 1) % 200 == 0:
                print("  fetched", i + 1, flush=True)
                json.dump(list(done.values()), open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(list(done.values()), open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
    print("saved", len(done))


if __name__ == "__main__":
    main()

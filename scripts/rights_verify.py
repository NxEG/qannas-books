# -*- coding: utf-8 -*-
"""Ask the source what it says about a record's rights, and write the answer down.

main, 30 Dec: «بلاش ندّعي في أي اتجاه. اللي يتحقق يبقى موثّق، واللي مايتحققش يبقى
غير معروف — مش ملكية عامة ومش بلا ترخيص.»

The catalogue carried two labels for one key (public_domain): 707 «موثّق ملكية
عامة» and 2822 «ملكية عامة», both with evidence strings of the same kinds. So the
question is not what the label says but whether the source still says it.

This asks archive.org's metadata API for one identifier at a time and records:
  documented  - NOT_IN_COPYRIGHT, a public-domain mark, a PD licence URL, or an
                institutional scan of an imprint before 1929
  unknown     - the source does not say, or says something else
Each verdict carries the exact field and value that decided it, and is cached in
data/rights_check.json so a second run costs nothing.

    python3 scripts/rights_verify.py --limit 25        # a measured sample
    python3 scripts/rights_verify.py --all             # the whole catalogue
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")
CACHE = os.path.join(D, "rights_check.json")
API = "https://archive.org/metadata/%s"

INSTITUTIONAL = {"americana", "cdl", "toronto", "robarts", "university_of_toronto",
                 "mcgilluniversity", "mcgilluniversityislamicstudies",
                 "mcgilluniversityislamiclithographs", "library_of_americas",
                 "library_of_congress", "getty", "bostonlibrary", "universallibrary",
                 "wellcomelibrary", "smithsonian", "metropolitanmuseum", "folkscanomy",
                 "allen_county", "cornell", "harvard", "princeton", "yale",
                 "universityofcolorado", "emory", "northcarolina", "duke"}
PD_URL = re.compile(r"publicdomain|creativecommons\.org/publicdomain|/zero/|mark/1\.0", re.I)


def _year(md):
    for k in ("year", "date", "publicdate"):
        v = md.get(k) or (md.get("metadata") or {}).get(k)
        if v:
            m = re.search(r"(1[0-9]{3}|20[0-2][0-9])", str(v))
            if m:
                return int(m.group(1))
    return None


CC_PARTS = (("by-nc-nd", "CC BY-NC-ND"), ("by-nc-sa", "CC BY-NC-SA"),
            ("by-nc", "CC BY-NC"), ("by-sa", "CC BY-SA"), ("by-nd", "CC BY-ND"),
            ("/by/", "CC BY"))


def licence_name(value):
    """The licence's own name, version included, or "" when it is not one we read."""
    s = str(value or "")
    m = re.search(r"creativecommons\.org/licenses/([a-z-]+)/([0-9.]+)", s, re.I)
    if m:
        code, ver = m.group(1).lower(), m.group(2)
        for part, name in CC_PARTS:
            if part.strip("/") == code or ("/" + code + "/") == part:
                return "%s %s" % (name, ver)
        return "CC %s %s" % (code.upper(), ver)
    m = re.search(r"creativecommons\.org/publicdomain/(zero|mark)/([0-9.]+)", s, re.I)
    if m:
        return ""      # public domain, handled as documented above
    return ""


def verdict_of(md):
    """(verdict, field, value) for one archive.org metadata document."""
    meta = md.get("metadata") or {}
    for field in ("possible-copyright-status", "rights", "licenseurl", "license"):
        v = meta.get(field) or md.get(field)
        if not v:
            continue
        s = v[0] if isinstance(v, list) else str(v)
        if re.search(r"NOT_IN_COPYRIGHT|public.?domain|no known copyright", s, re.I) \
                or PD_URL.search(s):
            return "documented", field, s[:120]
        if re.search(r"copyrighted|in copyright|licen[cs]e", s, re.I) and not PD_URL.search(s):
            # A licence we can read is not an unknown right. Name it: CC BY-NC-ND
            # is not CC0, and putting both in one bucket either forbids what is
            # allowed or allows what is not (31 Dec).
            name = licence_name(s)
            if name:
                return "licensed", field, name
            return "unknown", field, s[:120]
    coll = md.get("collections") or meta.get("collection") or []
    if isinstance(coll, str):
        coll = [coll]
    y = _year(meta) or _year(md)
    if y and y < 1929 and any(c in INSTITUTIONAL for c in coll):
        return "documented", "collection+year", "%s / %s" % (",".join(sorted(set(coll) & INSTITUTIONAL))[:60], y)
    if y and y < 1929:
        return "unknown", "year", "%s (no institutional collection)" % y
    return "unknown", "", "the source says nothing about rights"


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--sleep", type=float, default=0.15)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args(argv)

    books = json.load(open(os.path.join(D, "books.json"), encoding="utf-8"))
    targets = [b for b in books
               if (b.get("rights") or {}).get("key") == "public_domain" and b.get("source") == "archive"]
    cache = {}
    if os.path.exists(CACHE):
        try:
            cache = json.load(open(CACHE, encoding="utf-8"))
        except Exception:  # noqa: BLE001
            cache = {}
    todo = [b for b in targets if b.get("src_id") and b["id"] not in cache]
    if not a.all:
        todo = todo[:a.limit or 25]
    print("public_domain archive records: %d | already checked: %d | checking now: %d"
          % (len(targets), len(cache), len(todo)))
    t0 = time.time()
    import queue
    import threading
    q = queue.Queue()
    for b in todo:
        q.put(b)
    done = [0]
    lock = threading.Lock()

    def worker():
        while True:
            try:
                b = q.get_nowait()
            except queue.Empty:
                return
            ident = b["src_id"]
            rec = None
            for attempt in (1, 2):
                try:
                    with urllib.request.urlopen(API % urllib.parse.quote(ident), timeout=25) as r:
                        md = json.load(r)
                    v, field, value = verdict_of(md)
                    rec = {"verdict": v, "field": field, "value": value,
                           "stored_evidence": (b.get("rights") or {}).get("evidence") or "",
                           "stored_label": (b.get("rights") or {}).get("label") or "",
                           "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
                    break
                except Exception as e:  # noqa: BLE001
                    if attempt == 2:
                        with lock:
                            errors[0] += 1
                            if errors[0] <= 3:
                                print("  ! %s: %s" % (ident, str(e)[:70]))
                    else:
                        time.sleep(1.5)
            if rec:
                with lock:
                    cache[b["id"]] = rec
            with lock:
                done[0] += 1
                if done[0] % 50 == 0:
                    print("  %d/%d  (%.1fs)" % (done[0], len(todo), time.time() - t0))
                    # Write as we go: a run that is killed at the time limit must
                    # not lose what it already paid for.
                    json.dump(cache, open(CACHE, "w", encoding="utf-8"),
                              ensure_ascii=False, indent=0)
            time.sleep(a.sleep)

    errors = [0]
    threads = [threading.Thread(target=worker) for _ in range(max(1, a.workers))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    errors = errors[0]
    json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    doc = sum(1 for v in cache.values() if v["verdict"] == "documented")
    print("checked %d this run | total %d | documented %d (%.1f%%) | unknown %d | errors %d | %.1fs"
          % (len(todo), len(cache), doc, 100.0 * doc / max(1, len(cache)),
             len(cache) - doc, errors, time.time() - t0))
    return 0


if __name__ == "__main__":
    import urllib.parse  # noqa: E402
    raise SystemExit(main(sys.argv[1:]))

# -*- coding: utf-8 -*-
"""Re-derive each record's language from its source, once.

The catalogue's language was a guess: LANG_MAP had no ISO 639-2 codes, so a
record whose source said "fre" fell through to "und", and the build then guessed
"en" from the shape of the title. A 100-record sample of the English shelf found
30 records in another language (12 German, 4 French, 3 Latin, 2 Arabic, plus
Spanish, Swedish, Japanese, Uyghur and two multi-language items).

collect.py only fetches metadata for records that are NOT already in the
catalogue, so these values would never repair themselves. This script walks the
records that are already published, asks the source, and writes the answer.

    python scripts/fix_languages.py            # report only
    python scripts/fix_languages.py --write    # update books.json
"""
import json, os, sys, collections, concurrent.futures as cf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collect import lang_of, ia_meta, prune_meta  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")
BOOKS = os.path.join(D, "books.json")
CACHE = os.path.join(D, "meta_cache.json")
OUT = os.path.join(D, "language_fix.json")
WRITE = "--write" in sys.argv

books = json.load(open(BOOKS, encoding="utf-8"))
try:
    cache = json.load(open(CACHE, encoding="utf-8"))
except Exception:
    cache = {}

targets = [b for b in books if b.get("source") == "archive"]
if "--non-ar" in sys.argv:
    # The defect is in the non-Arabic shelf: an Arabic title kept its language,
    # everything else fell through to "und" and was guessed to be English. The
    # Arabic-labelled records are checked by sample instead (20/20 agreed with
    # the source), so the migration does not spend 6,000 fetches on them.
    targets = [b for b in targets if b.get("language") != "ar"]
    print("scope: non-Arabic shelf only", flush=True)
print("archive records:", len(targets), flush=True)


def source_lang(b):
    ident = b.get("src_id") or b["id"].replace("ia-", "", 1)
    meta = cache.get(ident)
    if not meta:
        try:
            meta = prune_meta(ia_meta(ident))
        except Exception as e:  # noqa: BLE001
            return ident, None, "fetch failed: %s" % str(e)[:40]
        if meta:
            cache[ident] = meta
    # prune_meta keeps the item's fields under "metadata"; the language lives
    # there, not at the top level (reading the top level found nothing and made
    # the first migration run report 0 changes).
    md = (meta or {}).get("metadata") if isinstance(meta, dict) and "metadata" in meta else (meta or {})
    raw = (md or {}).get("language")
    if raw is None:
        return ident, None, "source has no language"
    code, label = lang_of(raw)
    return ident, (code, label, str(raw)[:40]), ""


changes, unknown, failed = [], 0, 0
with cf.ThreadPoolExecutor(max_workers=10) as ex:
    for i, (b, (ident, got, err)) in enumerate(zip(targets, ex.map(source_lang, targets)), 1):
        if err:
            failed += 1
        elif got is None:
            unknown += 1
        else:
            code, label, raw = got
            old = b.get("language")
            if code != old and code not in ("und", ""):
                changes.append({"id": b["id"], "src_id": ident, "old": old,
                                "new": code, "source_says": raw})
                if WRITE:
                    b["language"], b["language_label"] = code, label
        if i % 100 == 0:
            print("  %d / %d  changed so far: %d" % (i, len(targets), len(changes)), flush=True)
            if WRITE:
                json.dump(books, open(BOOKS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                json.dump(dict(cache), open(CACHE, "w", encoding="utf-8"), ensure_ascii=False)

report = {"checked": len(targets), "changed": len(changes),
          "no_language_at_source": unknown, "fetch_failed": failed,
          "by_new_language": dict(collections.Counter(c["new"] for c in changes)),
          "by_old_language": dict(collections.Counter(c["old"] for c in changes)),
          "changes": changes}
json.dump(report, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
if WRITE:
    json.dump(books, open(BOOKS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(dict(cache), open(CACHE, "w", encoding="utf-8"), ensure_ascii=False)
print("checked %d | changed %d | no language at source %d | fetch failed %d"
      % (len(targets), len(changes), unknown, failed))
print("new languages:", dict(collections.Counter(c["new"] for c in changes)))
print("wrote", OUT, "| books.json written:", WRITE)

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Read a book's own text and keep the signals a description can be built from.

Nothing here copies a description from anywhere: it reads the first pages of the
scanned text at the source (Internet Archive `_djvu.txt`) and stores what it
finds — opening lines, chapter/heading lines, and the words the book itself
repeats. `write_descriptions.py` turns those signals into prose.

Usage:
  python3 scripts/describe.py --limit 600        # fetch signals for the next batch
  python3 scripts/describe.py --limit 5 --verbose
"""
import argparse
import concurrent.futures as cf
import json
import os
import re
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
BOOKS = os.path.join(DATA, "books.json")
SIGNALS = os.path.join(DATA, "desc_signals.json")
UA = "QannasBooksBot/1.0 (+https://nxeg.github.io/qannas-books/; catalogue maintenance)"
AR = re.compile(r"[\u0600-\u06FF]")
STOP = set("""في من على إلى عن أن إن ما لا هذا هذه ذلك التي الذي هو هي هم كان كانت قد وقد ثم
مع بين كل بعض غير حيث كما أو أم لكن إذا حتى منذ خلال بعد قبل حول نحو دون سوى عند لدى
the of and to in a is for on that with as by from his her their this was are be or an at it""".split())
LATIN_STOP = set("""the and for with from that this these those which their there where when what
have has had was were are been being not but all any can may its his her they them then than into
over under about after before more most other some such only also upon whom whose whom""".split())
HEAD_RE = re.compile(r"^(الباب|الفصل|القسم|المقدمة|الخاتمة|باب|فصل|مقدمة|خاتمة|الجزء|كتاب)\b")


def fetch(url, limit=None, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        if limit:
            return r.read(limit).decode("utf-8", "replace")
        return r.read().decode("utf-8", "replace")


def text_file(src_id):
    """Find the plain-text OCR file for an item, whatever its name."""
    meta = json.loads(fetch("https://archive.org/metadata/" + urllib.parse.quote(src_id, safe="")))
    for f in meta.get("files", []):
        n = f.get("name", "")
        if n.endswith("_djvu.txt"):
            return n
    return None


def gate_fields(m, sample):
    """The numbers the gate actually looked at, in the record itself.

    Every disagreement about a count today came from a number whose input was
    invisible: which sample, how long, which measure. These fields travel with
    the verdict so the next argument is about the data, not about memory.
    """
    m = m or {}
    return {"sample_chars": len(sample),
            "ar": round(m.get("arabic_ratio") or 0, 3),
            "lat": round(m.get("latin_ratio") or 0, 3),
            "one": round(m.get("one_char_ratio") or 0, 3),
            "wl": round(m.get("avg_word_len") or 0, 2),
            "unk": round(m.get("unknown_ratio") or 0, 3)}


def signals_for(book):
    src = book.get("src_id")
    if not src or book.get("source") != "archive":
        return book["id"], {"ok": False, "why": "no source text"}
    try:
        name = text_file(src)
        if not name:
            return book["id"], {"ok": False, "why": "no text file at source"}
        raw = fetch("https://archive.org/download/%s/%s"
                    % (urllib.parse.quote(src, safe=""), urllib.parse.quote(name, safe="")),
                    limit=120000)
    except Exception as e:  # noqa: BLE001
        return book["id"], {"ok": False, "why": "fetch failed: %s" % str(e)[:60]}
    # A long text is not a readable one: measure it before calling it ok.
    latin = False
    try:
        import text_quality
        # limit above is BYTES: 20,000 bytes of Arabic is ~7,000 characters, so
        # the gate was judging a third of the sample it meant to judge and sat
        # on its own threshold (27 Dec: 9 of 60 rejected records pass on the
        # full 20,000 characters). Measure the characters, and say how many.
        _sample = raw[:20000]
        _ok, _m = text_quality.usable(_sample)
        if not _ok:
            # A book in English is not a broken Arabic scan. When the record's
            # language is not Arabic, ask the question in that script's terms
            # before calling the text unreadable.
            if (book.get("language") or "") != "ar":
                _lok, _lm = text_quality.usable_latin(_sample)
                if not _lok:
                    # Mark it as tested under the Latin rules even when it fails,
                    # or the retry condition picks it up again every run and the
                    # same 896 records are re-fetched forever.
                    _f = {"ok": False, "script": "latin",
                          "why": "text not readable %s" % _lm,
                          "chars": len(raw)}
                    _f.update(gate_fields(_lm, _sample))
                    return book["id"], _f
                latin = True
            else:
                _f = {"ok": False, "why": "text not readable %s" % _m,
                      "chars": len(raw)}
                _f.update(gate_fields(_m, _sample))
                return book["id"], _f
    except Exception:
        pass
    lines = [re.sub(r"\s+", " ", l).strip() for l in raw.splitlines()]
    lines = [l for l in lines if len(l) > 3]
    good = [l for l in lines if len(AR.findall(l)) + len(re.findall(r"[A-Za-z]", l)) > 0.5 * len(l)]
    if latin:
        # Words the book itself repeats, in its own script. Latin words under
        # four letters are mostly grammar; the frequent longer ones say what the
        # book is about, the way the Arabic terms do.
        lw = [w.lower() for w in re.findall(r"[A-Za-z]{4,}", " ".join(good[:400]))]
        freq = {}
        for w in lw:
            if w in LATIN_STOP:
                continue
            freq[w] = freq.get(w, 0) + 1
        ltopics = [w for w, c in sorted(freq.items(), key=lambda x: -x[1])[:14] if c > 1]
        lhead = " ".join(good[len(good) // 4:len(good) // 4 + 12])[:700]
        lheads = [l for l in good if len(l) < 90][:8]
        return book["id"], {"ok": bool(lhead), "chars": len(raw), "head": lhead,
                            "headings": lheads, "topics": ltopics,
                            "script": "latin"}
    # Read the book, not its cover. The first lines of a scanned book are the
    # title page and the printer's line, and they are rubble in most scans: a
    # description built from them describes the front matter. 27 Dec: the middle
    # of the same file is clean Arabic while the first 400 bytes are noise.
    _start = len(good) // 4
    head = " ".join(good[_start:_start + 12])[:700]
    heads = [l for l in good if HEAD_RE.match(l)][:8]
    words = re.findall(r"[\u0600-\u06FF]{3,}", " ".join(good[_start:_start + 400]))
    freq = {}
    for w in words:
        if w in STOP:
            continue
        freq[w] = freq.get(w, 0) + 1
    topics = [w for w, c in sorted(freq.items(), key=lambda x: -x[1])[:14] if c > 1]
    ratio = round(len(AR.findall(head)) / max(1, len(head)), 2)
    if book.get("language") == "ar" and ratio < 0.45:
        return book["id"], {"ok": False, "why": "OCR unusable (arabic ratio %.2f)" % ratio,
                            "chars": len(raw), "arabic_ratio": ratio}
    return book["id"], {"ok": bool(head), "chars": len(raw), "head": head,
                        "headings": heads, "topics": topics, "arabic_ratio": ratio}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=600)
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()

    books = json.load(open(BOOKS, encoding="utf-8"))
    done = {}
    if os.path.exists(SIGNALS):
        try:
            done = json.load(open(SIGNALS, encoding="utf-8"))
        except Exception:
            done = {}
    # A record stored as unreadable under the Arabic test is asked again in its
    # own script, once. Without this the 3,000 English books stay filed as
    # unreadable forever, because their verdict is already on disk.
    todo = [b for b in books
            if b["id"] not in done
            or (not (done[b["id"]] or {}).get("ok")
                and (done[b["id"]] or {}).get("script") != "latin"
                and (b.get("language") or "") != "ar")]
    todo.sort(key=lambda b: (0 if b["language"] == "ar" else 1, -int(b.get("downloads") or 0)))
    todo = todo[: args.limit]
    print("signals: have %d, fetching %d of %d remaining" % (len(done), len(todo), len(todo)))
    if not todo:
        return
    got = ok = 0
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        _lang = {b["id"]: (b.get("language") or "") for b in todo}
        for bid, sig in ex.map(signals_for, todo):
            # Whatever the outcome, a non-Arabic record has now been asked in
            # its own script. Without this, the ones that fail before the text
            # is even read ("no text file at source") come back every run.
            if _lang.get(bid) != "ar" and "script" not in sig:
                sig["script"] = "latin"
            done[bid] = sig
            got += 1
            if sig.get("ok"):
                ok += 1
            if args.verbose or got % 50 == 0:
                print("  %d/%d ok=%d" % (got, len(todo), ok), flush=True)
            if got % 100 == 0:
                json.dump(done, open(SIGNALS, "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(done, open(SIGNALS, "w", encoding="utf-8"), ensure_ascii=False)
    print("stored signals: %d (readable text: %d, no text: %d)" % (len(done), ok, got - ok))


if __name__ == "__main__":
    main()

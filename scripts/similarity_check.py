#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reject near-duplicate page text.

Every book page must carry its own text (the owner's rule, 8 December). This
script measures how close the pages actually are and exits non-zero when two
pages are identical or too similar.

Usage:
  python3 scripts/similarity_check.py            # check the built catalogue
  python3 scripts/similarity_check.py --selftest # prove the check can fail
"""
import datetime
import hashlib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOKS = os.path.join(ROOT, "data", "books.json")
DESCS = os.path.join(ROOT, "data", "descriptions.json")
REVIEW = os.path.join(ROOT, "data", "similarity_review.json")
THRESHOLD = 0.82          # Jaccard on 3-word shingles: review line
HARD = 0.90               # at or above this, two pages say the same thing
MIN_CHARS = 60            # shorter text is not a description worth comparing


def norm(t):
    if not isinstance(t, str):
        # Never crash on a value that is not text: say nothing is comparable.
        return ""
    t = (t or "").lower()
    t = re.sub(r"[\u064B-\u0652\u0640]", "", t)
    t = re.sub(r"[^\w\u0600-\u06FF]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def shingles(t, n=3):
    w = norm(t).split()
    if len(w) < n:
        return {norm(t)} if t else set()
    return {" ".join(w[i:i + n]) for i in range(len(w) - n + 1)}


def signature(sh, k=64):
    """Min-hash signature (k values) used for banded LSH."""
    if not sh:
        return ()
    vals = sorted(int(hashlib.md5(s.encode()).hexdigest()[:8], 16) for s in sh)[:k]
    return tuple(vals)


def bands(sig, b=8):
    """Split the signature into b bands: pairs sharing a band become candidates."""
    if not sig:
        return []
    r = max(1, len(sig) // b)
    return [tuple(sig[i * r:(i + 1) * r]) for i in range(b)]


def jaccard(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def check(items, threshold=THRESHOLD, label=""):
    """items: list of (id, text). Returns (exact_dupes, worst_pair, worst_score)."""
    seen, exact = {}, []
    shingle_sets = {}
    bucket = {}
    for bid, text in items:
        if len(norm(text)) < MIN_CHARS:
            continue
        sh = shingles(text)
        h = hashlib.md5(" ".join(sorted(sh)).encode()).hexdigest()
        if h in seen:
            exact.append((seen[h], bid))
        else:
            seen[h] = bid
        shingle_sets[bid] = sh
        for band in set(bands(signature(sh))):
            bucket.setdefault(band, []).append(bid)
    worst, worst_pair = 0.0, None
    review_pairs = []
    seen_pairs = set()
    for band, ids in bucket.items():
        if len(ids) < 2:
            continue
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                if ids[i] == ids[j]:
                    continue
                pair = (ids[i], ids[j]) if ids[i] < ids[j] else (ids[j], ids[i])
                if pair in seen_pairs:
                    continue
                seen_pairs.add(pair)
                sc = jaccard(shingle_sets[pair[0]], shingle_sets[pair[1]])
                if sc > worst:
                    worst, worst_pair = sc, pair
                if threshold <= sc < HARD:
                    review_pairs.append((pair[0], pair[1], round(sc, 3)))
    print("%s pages compared: %d | exact duplicates: %d | worst similarity: %.2f%s"
          % (label, len(items), len(exact), worst,
             (" (%s ~ %s)" % worst_pair) if worst_pair else ""))
    if exact:
        print("   first exact duplicates:", exact[:3])
    # Two tiers: an exact copy or a page that says the same thing as another is a
    # failure. A high-but-not-identical score is only allowed when the two records
    # are different works (their titles differ), which the caller supplies.
    # A pair already written down as held (noindex + canonical on the copy that
    # stays) is resolved, not a new problem: the gate passes with it named. A
    # NEW exact copy fails the run so a person sees it before it is held.
    _held = set()
    try:
        for _e in json.load(open(os.path.join(ROOT, "data", "dup_exact.json"), encoding="utf-8")):
            _held.add((_e.get("loser"), _e.get("keeper")))
            _held.add((_e.get("keeper"), _e.get("loser")))
    except Exception:
        _held = set()
    # A documented pair is exempt by STATE, not by name: the copy that stays has
    # to be the canonical page and the copy that goes has to carry noindex. A
    # line in dup_exact.json that no page honours is a written-down intention,
    # not a fix - and an exemption nobody verifies is how a guard turns into
    # decoration (27 Dec: the owner asked for exactly this).
    _unhonoured = []
    for _a, _b in exact:
        if tuple((_a, _b)) not in _held and tuple((_b, _a)) not in _held:
            continue
        try:
            _books = {x["id"]: x for x in json.load(open(BOOKS, encoding="utf-8"))}
        except Exception:
            _books = {}
        _loser, _keeper = None, None
        for _e in json.load(open(os.path.join(ROOT, "data", "dup_exact.json"), encoding="utf-8")):
            if {_e.get("loser"), _e.get("keeper")} == {_a, _b}:
                _loser, _keeper = _e.get("loser"), _e.get("keeper")
                break
        if not _loser:
            continue
        _lp = (_books.get(_loser) or {}).get("slug")
        _kp = (_books.get(_keeper) or {}).get("slug")
        try:
            _html = open(os.path.join(ROOT, "book", _lp + ".html"), encoding="utf-8").read()
        except Exception:
            _unhonoured.append((_loser, "no page"))
            continue
        if "noindex" not in _html:
            _unhonoured.append((_loser, "page has no noindex"))
        elif _kp and (_kp + ".html") not in _html:
            _unhonoured.append((_loser, "canonical does not point at " + _kp))
    if _unhonoured:
        print("documented duplicates whose pages do not honour the rule: %d" % len(_unhonoured))
        for _i, _w in _unhonoured[:5]:
            print("   %s (%s)" % (_i, _w))
    _new_exact = ([pr for pr in exact if tuple(pr) not in _held and (pr[1], pr[0]) not in _held]
                  or _unhonoured)
    # A pair a person has already looked at and judged two different works is
    # written down in data/similarity_reviewed.json with the reason. Without
    # that file the same six pairs put the build in REVIEW every run, and a
    # warning that fires every day is a warning nobody reads.
    _reviewed = set()
    try:
        for _r in json.load(open(os.path.join(ROOT, "data", "similarity_reviewed.json"), encoding="utf-8")):
            _reviewed.add((_r.get("a"), _r.get("b")))
            _reviewed.add((_r.get("b"), _r.get("a")))
    except Exception:
        _reviewed = set()
    _unreviewed = [pr for pr in review_pairs if (pr[0], pr[1]) not in _reviewed]
    if review_pairs:
        print("   review band: %d pair(s), %d written down as different works, %d new"
              % (len(review_pairs), len(review_pairs) - len(_unreviewed), len(_unreviewed)))
    review_pairs = _unreviewed
    if exact:
        print("   exact pairs already held: %d | new: %d" % (len(exact) - len(_new_exact), len(_new_exact)))
    _worst_held = bool(worst_pair) and (tuple(worst_pair) in _held or (worst_pair[1], worst_pair[0]) in _held)
    hard = bool(_new_exact) or (worst >= HARD and not _worst_held)
    review_pairs.sort(key=lambda x: -x[2])
    # The worst pair decides REVIEW; if a person already wrote that pair down as
    # two different works, it is answered, not pending.
    _worst_reviewed = bool(worst_pair) and ((worst_pair[0], worst_pair[1]) in _reviewed
                                            or (worst_pair[1], worst_pair[0]) in _reviewed)
    review = ((not hard) and worst >= threshold and not _worst_reviewed
              and not _worst_held)
    print("   verdict:", "FAIL" if hard else ("REVIEW" if review else "PASS"))
    print("   review band (%0.2f-%0.2f): %d pairs" % (threshold, HARD, len(review_pairs)))
    return exact, worst, hard, review_pairs


def load_items():
    """Compare the text the page actually shows, not raw source metadata.

    Priority matches build order: a hand-written description wins, then the
    generated page text in content.json, then the cached source description.
    """
    books = json.load(open(BOOKS, encoding="utf-8"))
    descs = json.load(open(DESCS, encoding="utf-8")) if os.path.exists(DESCS) else {}
    content = {}
    cp = os.path.join(ROOT, "data", "content.json")
    if os.path.exists(cp):
        content = json.load(open(cp, encoding="utf-8"))
    curated = {}
    cpath = os.path.join(ROOT, "data", "curated_descriptions.json")
    if os.path.exists(cpath):
        curated = json.load(open(cpath, encoding="utf-8"))
    items = []
    for b in books:
        # A record with no title is not a duplicate, it is a record waiting for
        # its title: the title gate holds it a few steps later. Comparing two of
        # them on the fields they share called three untitled volumes of one
        # book exact copies on 27 Dec and failed the run.
        if not (b.get("title") or "").strip():
            items.append((b["id"], ""))
            continue
        sec = content.get(b["id"]) or {}
        if sec.get("specs"):
            # This page carries no prose: it shows the record's fields. Compare
            # what it shows, or two books that happen to share a long title look
            # identical when both pages are bare.
            # Only the fields that identify the book. «العربية» and «أرشيف
            # الإنترنت» sit on thousands of pages; counting them as shared text
            # would call every pair a duplicate.
            _const = ("اللغة", "حالة الحقوق", "المصدر")
            text = " ".join(str(v) for k, v in sec["specs"]
                            if str(v or "").strip() and k not in _const)
        else:
            # A curated entry may be the text or an object that also names its
            # source; either way what reaches the comparison is text.
            _cv = curated.get(b["id"])
            if isinstance(_cv, dict):
                _cv = _cv.get("text") or ""
            text = (_cv or sec.get("about")
                    or (descs.get(b["id"]) or {}).get("text") or b.get("desc") or "")
        # Compare page text, not titles. A record with no prose of its own (a
        # fields-only page, or one whose text is just its title) has nothing to
        # be a duplicate of: two records of one book share a title, and two
        # records with no prose share nothing else.
        _t = b.get("title") or ""
        if "بلا بيانات عنوان" in _t or "— عنوانه الأصلي" in _t:
            _t = ""
        _body = text if len(norm(text)) >= MIN_CHARS else ""
        if not _body:
            items.append((b["id"], ""))
            continue
        items.append((b["id"], _body + " " + _t))
    return items


def selftest():
    """The check must reject a deliberately duplicated pair. If this passes,
    the checker is broken, not the catalogue."""
    good = [
        ("a", "كتاب في النحو العربي يشرح أبواب الإعراب والبناء بمثال لكل باب، ويعرض خلاف البصريين والكوفيين "
              "في المسائل الخلافية، ثم يختم بفصل في إعراب القرآن الكريم. نسخة مطبوعة حجرية سنة 1882، "
              "مرتبة على أبواب الفعل والاسم والحرف، ومخاطبة لطلاب المدارس الدينية."),
        ("b", "ديوان شعر يجمع قصائد المدح والرثاء والغزل، مرتب على حروف المعجم، ويضم مقدمات نثرية قصيرة "
              "لكل قسم، مع شرح لغوي للغريب في الهامش. طبعة قديمة مصورة، والقصائد تعود إلى القرن التاسع عشر "
              "وتعكس أسلوب الشعراء في بلاد الشام. يبدأ الديوان بمقدمة في نقد الشعر وأوزانه، ثم ينتقل إلى "
              "قصائد المدح مرتبة على أسماء الممدوحين، ويليها باب الرثاء ثم الغزل، ويختم بملحق في المقطعات "
              "القصيرة والألغاز الشعرية، مع فهرس للأعلام والقبائل المذكورة في القصائد."),
        ("c", "موسوعة طبية تتناول الأمراض وأعراضها وطرق علاجها، مرتبة على أعضاء الجسم، وتضم وصفات مركبة "
              "من مفردات العقاقير المعروفة، مع إشارات إلى أقوال الأطباء القدماء. مرجع للطلاب والأطباء "
              "في الطب التقليدي."),
    ]
    broken = good + [("x", good[0][1])]           # exact copy of "a"
    print("— self-test: catalogue with a deliberate duplicate —")
    _, _, failed, _rp = check(broken, label="selftest")
    if not failed:
        print("SELFTEST FAILED: the checker did not notice an exact duplicate.")
        return 1
    near = good + [("y", good[1][1].replace("قصائد", "أشعار", 1))]
    print("— self-test: near duplicate (one word changed) —")
    _, w, failed_near, rp2 = check(near, label="selftest-near")
    if not (failed_near or rp2):
        print("SELFTEST FAILED: the checker did not flag a near duplicate (%.2f)." % w)
        return 1
    # A page that only changes one word in five must be a hard failure.
    heavy = good + [("z", good[2][1].replace("موسوعة", "موسوعه", 1))]
    _, wz, failed_heavy, _ = check(heavy, label="selftest-heavy")
    if not failed_heavy:
        print("SELFTEST FAILED: a near-copy (%.2f) was not rejected." % wz)
        return 1
    print("SELFTEST PASSED: the check fails on duplicates, so a PASS on the catalogue means something.")
    return 0




EXEMPT_LOG = os.path.join(ROOT, "data", "similarity_exemptions.log")
QUARANTINE = os.path.join(ROOT, "data", "quarantine.json")
EXEMPT_CEILING = 0.90     # even siblings may not be the same text underneath


def _log_exemption(a, b, va, vb, bare):
    """Every exemption is written down: who, which volume, how close."""
    line = "%s\t%s\t%s\t%s\t%s\t%.3f\n" % (
        datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"), a, b, va, vb, bare)
    try:
        new = not os.path.exists(EXEMPT_LOG)
        with open(EXEMPT_LOG, "a", encoding="utf-8") as fh:
            if new:
                fh.write("date\ta\tb\tmarker_a\tmarker_b\tscore_without_marker\n")
            fh.write(line)
    except Exception:
        pass


def first50_check(n=200, threshold=0.80, strict=False):
    """The opening 50 words of two pages must not read the same.

    Two volumes of one work are exempt when, and only when, each page names its
    own volume or issue, the markers differ, and the text underneath is not
    itself identical (the score without the marker line stays under 0.90).
    Every exemption is logged. A pair that still fails is quarantined, not
    turned into a lost publishing day.
    """
    import random
    content = os.path.join(ROOT, "data", "content.json")
    if not os.path.exists(content):
        print("first-50-words: no content.json")
        return True
    c = json.load(open(content, encoding="utf-8"))
    import content as _content
    books_by_id = {b["id"]: b for b in json.load(open(BOOKS, encoding="utf-8"))}
    vol, bare_text = {}, {}
    for bid in c:
        b = books_by_id.get(bid)
        v = _content._volume_marker(b) if b else ""
        vol[bid] = v
        about = c[bid].get("about") or ""
        bare_text[bid] = about[len(v):].lstrip(" -\u2014") if v and about.startswith(v) else about

    def exempt(a, b):
        va, vb = vol.get(a), vol.get(b)
        if not va or not vb or va == vb:
            return False
        A = set(norm(bare_text[a]).split()[:50])
        B = set(norm(bare_text[b]).split()[:50])
        if not A or not B:
            return False
        bare = len(A & B) / len(A | B)
        if bare > EXEMPT_CEILING:
            return False
        _log_exemption(a, b, va, vb, bare)
        return True

    # `about` must be text. A non-string here used to crash the run with an
    # AttributeError instead of saying what was wrong, so it is coerced and the
    # bad value is named.
    _bad_about = [k for k, v in c.items() if v.get("about") and not isinstance(v.get("about"), str)]
    if _bad_about:
        print("FAIL: %d record(s) carry a non-string `about`: %s"
              % (len(_bad_about), ", ".join(_bad_about[:5])))
        return False
    ids = [k for k, v in c.items() if str(v.get("about") or "").strip()]
    random.seed(23)
    sample = random.sample(ids, min(n, len(ids)))
    heads = {i: set(norm(c[i]["about"]).split()[:50]) for i in sample}
    worst, pair, over = 0.0, None, 0
    offenders = []
    for a in range(len(sample)):
        for b in range(a + 1, len(sample)):
            A, B = heads[sample[a]], heads[sample[b]]
            if not A or not B:
                continue
            j = len(A & B) / len(A | B)
            if j < threshold:
                continue
            if exempt(sample[a], sample[b]):
                continue
            offenders.append((sample[a], sample[b], round(j, 3)))
            if j > worst:
                worst, pair = j, (sample[a], sample[b])
            over += 1
    band = []
    for a in range(len(sample)):
        for b in range(a + 1, len(sample)):
            A, B = heads[sample[a]], heads[sample[b]]
            if not A or not B:
                continue
            j = len(A & B) / len(A | B)
            if 0.65 <= j < threshold:
                band.append({"a": sample[a], "b": sample[b], "score": round(j, 3)})
    band.sort(key=lambda r: -r["score"])
    try:
        # No "generated" timestamp: it made a committed file differ between two
        # builds of the same tree for no change in what it says.
        json.dump({"count": len(band), "pairs": band[:200]},
                  open(os.path.join(ROOT, "data", "first50_review.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
    except Exception:
        pass
    # Each held page carries why it is held, who it matched, and since when:
    # a page nobody can review is a page lost from the site.
    now = datetime.datetime.utcnow()
    try:
        prev = json.load(open(QUARANTINE, encoding="utf-8"))
        first_seen = {r["id"]: r.get("since") for r in prev.get("records") or []}
    except Exception:
        first_seen = {}
    records = []
    for a, b, sc in offenders[:200]:
        for me, other in ((a, b), (b, a)):
            records.append({
                "id": me, "matched": other, "score": sc,
                "title": (books_by_id.get(me) or {}).get("title", "")[:80],
                "matched_title": (books_by_id.get(other) or {}).get("title", "")[:80],
                "volume": vol.get(me, ""), "matched_volume": vol.get(other, ""),
                "volume_differs": bool(vol.get(me)) and bool(vol.get(other)) and vol.get(me) != vol.get(other),
                "since": first_seen.get(me) or now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            })
    stale = [r for r in records
             if r.get("since") and
             (now - datetime.datetime.strptime(r["since"], "%Y-%m-%dT%H:%M:%SZ")).days >= 2]
    q = {"generated": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
         "ids": sorted({r["id"] for r in records}),
         "pairs": [{"a": a, "b": b, "score": s} for a, b, s in offenders[:200]],
         "records": records,
         "stale": [r["id"] for r in stale]}
    try:
        json.dump(q, open(QUARANTINE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    except Exception:
        pass
    ok = over == 0
    print("first-50-words: %d pages | worst pair %.2f%s | pairs over %.2f: %d -> %s"
          % (len(sample), worst, (" (%s ~ %s)" % pair) if pair else "", threshold, over,
             "PASS" if ok else "QUARANTINED"))
    print("   review band 0.65-%.2f: %d pairs logged" % (threshold, len(band)))
    if not ok:
        print("   held back (noindex, out of the sitemap): %d pages" % len(q["ids"]))
        for r in records[:10]:
            print("     %s (%s) ~ %s (%s) score %.2f volume_differs=%s since %s"
                  % (r["id"], r["volume"] or "-", r["matched"], r["matched_volume"] or "-",
                     r["score"], r["volume_differs"], r["since"]))
        if stale:
            print("   ALERT: held for 48h without review: %s" % ", ".join(q["stale"][:10]))
    return ok or not strict


if __name__ == "__main__":
    if "--first50" in sys.argv:
        sys.exit(0 if first50_check(strict="--strict" in sys.argv) else 1)
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    items = load_items()
    exact, worst, failed, review_pairs = check(items)
    books = {b["id"]: b for b in json.load(open(BOOKS, encoding="utf-8"))}
    # A page that is an exact copy of another keeps its own URL and points its
    # rel=canonical at the record it copies: the duplicate is consolidated, not
    # hidden. Hiding an indexed URL is not ours to do.
    try:
        cm = {}

        def _vnum(i):
            m = re.search(r"_v(\d+)-", i or "")
            return int(m.group(1)) if m else None

        for a, b_ in exact:
            da = (books.get(a) or {}).get("downloads") or 0
            db = (books.get(b_) or {}).get("downloads") or 0
            va, vb = _vnum(a), _vnum(b_)
            if va is not None and vb is not None and va != vb:
                # a later volume points at the first one
                orig, other = (a, b_) if va < vb else (b_, a)
            elif da != db:
                orig, other = (a, b_) if da > db else (b_, a)
            else:
                orig, other = (a, b_) if a < b_ else (b_, a)
            cm[other] = orig
        json.dump(cm, open(os.path.join(ROOT, "data", "canonical_map.json"), "w",
                           encoding="utf-8"), ensure_ascii=False, indent=1)
        if cm:
            print("   canonical: %d page(s) point at the record they copy" % len(cm))
    except Exception as _e:
        print("   canonical map not written: %s" % _e)
    rows = []
    for a, b_, sc in review_pairs:
        ta = (books.get(a) or {}).get("title", "")
        tb = (books.get(b_) or {}).get("title", "")
        rows.append({"a": a, "b": b_, "score": sc, "title_a": ta, "title_b": tb,
                     "reason": "different records (titles differ)" if ta.strip() != tb.strip()
                               else "SAME TITLE - needs a rewrite"})
    json.dump({"generated": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
               "count": len(rows), "pairs": rows},
              open(REVIEW, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    same = sum(1 for r in rows if "SAME TITLE" in r["reason"])
    print("   review log: data/similarity_review.json (%d pairs, %d of them share a title)" % (len(rows), same))
    if failed:
        print("Fix: the two pages above say the same thing. Rewrite one of them.")
    sys.exit(1 if failed else 0)

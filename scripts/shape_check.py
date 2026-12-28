#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Catch a generator that fell back to one template.

Takes a sample of generated descriptions and looks at their opening structure
(the first two words after any quoted title). Fails when:
  * any single opening covers more than 20% of the sample, or
  * three descriptions in a row share the same opening.

`--selftest` feeds it a deliberately templated list; the check must fail there,
otherwise a PASS on the catalogue means nothing.
"""
import json
import os
import random
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DESCS = os.path.join(ROOT, "data", "descriptions.json")
MAX_SHARE = 0.20
MAX_RUN = 3
MIN_DISTINCT = 8


def shape(text):
    t = re.sub(r"«[^»]*»", "", text or "")
    t = re.sub(r"\"[^\"]*\"", "", t)
    return " ".join(re.findall(r"[\u0600-\u06FF]+", t)[:2])


def evaluate(texts, label=""):
    sh = [shape(t) for t in texts]
    if not sh:
        print("%s no texts" % label)
        return True
    counts = {}
    for s in sh:
        counts[s] = counts.get(s, 0) + 1
    top_shape, top_n = max(counts.items(), key=lambda x: x[1])
    share = top_n / len(sh)
    run = best = 1
    for i in range(1, len(sh)):
        run = run + 1 if sh[i] == sh[i - 1] else 1
        best = max(best, run)
    ok = share <= MAX_SHARE and best < MAX_RUN and len(counts) >= MIN_DISTINCT
    # A sample of one or two cannot show a template: with n=1 the only opening is
    # 100% of the sample. The check says so instead of failing on arithmetic
    # (28 Dec: a single generated description reported FAIL, "biggest=100%").
    verdict = ("PASS" if ok else "FAIL") if len(sh) >= 5 else "TOO-SMALL"
    print("%s n=%d | distinct openings=%d | biggest=%.0f%% (%s) | longest run=%d -> %s"
          % (label, len(sh), len(counts), share * 100, top_shape, best, verdict))
    return ok or len(sh) < 5


def selftest():
    templated = ["طبع سنة ١٨٩٠، عن لندن، في ٣٠٠ صفحة." for _ in range(40)]
    print("— self-test: 40 identical openings —")
    if evaluate(templated, "selftest-template"):
        print("SELFTEST FAILED: a single template was accepted.")
        return 1
    varied = []
    words = ["قاموس", "ديوان", "رواية", "تفسير", "مجموعة", "رسالة", "أطلس", "موسوعة",
             "مخطوط", "دورية", "بحث", "متن"]
    for i, w in enumerate(words * 4):
        varied.append("%s رقم %d: مادة في موضوع %d، سنة ١٩%02d." % (w, i, i, 10 + i))
    print("— self-test: varied openings —")
    if not evaluate(varied, "selftest-varied"):
        print("SELFTEST FAILED: varied text was rejected.")
        return 1
    print("SELFTEST PASSED: the check rejects a template and accepts variety.")
    return 0


def main():
    if "--selftest" in sys.argv:
        return selftest()
    if not os.path.exists(DESCS):
        print("no descriptions file")
        return 0
    d = json.load(open(DESCS, encoding="utf-8"))
    # A description may be the text itself or an object that also names its
    # source. Assuming the object crashed two readers on 28 Dec; this one asks.
    def _text_source(v):
        if isinstance(v, dict):
            return (v.get("text") or ""), (v.get("source") or "")
        return (v or ""), ""

    gen = [t for t, src in (_text_source(v) for v in d.values()) if src != "curated" and t]
    if not gen:
        print("no generated descriptions yet")
        return 0
    random.seed(17)
    sample = gen if len(gen) <= 200 else random.sample(gen, 200)
    return 0 if evaluate(sample, "generated") else 1


if __name__ == "__main__":
    sys.exit(main())

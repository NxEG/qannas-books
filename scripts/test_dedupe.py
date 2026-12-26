import importlib.util, sys, os
def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m
def rec(i, title, author, year="1900"):
    return {"id": i, "title": title, "author": author, "year": year,
            "rights": {"key": "undocumented"}, "cover": None, "downloads": 0}
MARK = "— بلا بيانات عنوان في السجل"
PH1 = "كتاب في الدراسات الإسلامية " + MARK
PH2 = "مخطوط أو مطبوع عربي قديم " + MARK
cases = {
 "عنوانان بديلان، مؤلفان مختلفان": [rec("a1", PH1, "ابن الجزري"), rec("a2", PH2, "حسرو")],
 "عنوانان بديلان، بلا مؤلف": [rec("b1", PH1, ""), rec("b2", PH1, "")],
 "نفس العمل (عنوان+مؤلف+سنة)": [rec("c1", "الكافي في علم الدين", "الكليني"), rec("c2", "الكافي في علم الدين", "الكليني")],
 "نفس العنوان، مؤلفان مختلفان": [rec("d1", "تهذيب الأحكام", "الشهيد الأول"), rec("d2", "تهذيب الأحكام", "الطوسي")],
}
def run(mod):
    out = {}
    for name, recs in cases.items():
        out[name] = len(mod.dedupe([dict(r) for r in recs]))
    return out
import os as _os
_here = _os.path.dirname(_os.path.abspath(__file__))
mod = load(_os.path.join(_here, "collect.py"), "collect_x")
res = run(mod)
expect = {"عنوانان بديلان، مؤلفان مختلفان": 2, "عنوانان بديلان، بلا مؤلف": 2,
          "نفس العمل (عنوان+مؤلف+سنة)": 1, "نفس العنوان، مؤلفان مختلفان": 2}
bad = 0
for k, v in res.items():
    ok = (v == expect[k])
    bad += (not ok)
    print(("PASS" if ok else "FAIL"), k, "->", v, "(متوقع", str(expect[k]) + ")")
print("النتيجة:", "PASS" if not bad else "FAIL")
sys.exit(1 if bad else 0)

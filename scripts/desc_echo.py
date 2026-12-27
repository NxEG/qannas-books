# -*- coding: utf-8 -*-
"""A description may not be an echo of the record it sits on.

Two failures are the same failure. 27 Dec: 38 pages still carried
"<العنوان>، من مطبوعات القرن التاسع عشر. ومن موضوعاته الا، وان، عله، ورا، الام."
That sentence says nothing a reader did not already see: it repeats the title,
adds the century, and then lists OCR debris as "topics". It survived every
guard because it was a real string in descriptions.json with source
"book text" - the label guard only asked whether a description exists, not
whether it describes anything.

So this module owns the meaning test, and both the build and the guard call it:

  1. era boilerplate ("من مطبوعات ..." / "من إصدارات ما بعد سنة ...") is a
     fact about the printing year, not about the book's contents;
  2. a description whose Arabic letters are almost all already in the title is
     an echo, however long it is.

Exit 1 with the count when any record breaks the rule. --selftest builds four
deliberately broken cases and one clean case and proves each verdict.
"""
import re
import sys

ERA = ("من مطبوعات", "من إصدارات ما بعد سنة", "من مطبوعات ما قبل القرن")

# Glue the generator and the old template wrap around a title. It carries no
# content of its own, so it does not count as describing anything.
GLUE = (
    "هذا كتاب", "وهذا كتاب", "الكتاب", "ومن موضوعاته", "ومن موضوعات", "من موضوعاته",
    "ومن موضوعات الكتاب", "وموضوعاته", "الكتاب عبارة عن", "يقع الكتاب في", "عنوان السجل",
)

# The generator's own scaffold. If it is still in the sentence, the sentence was
# assembled from the title, a year and a frequency list - not from the book.
SCAFFOLD = ("ومن موضوعاته", "ومن موضوعات", "ومن عناوينه", "ويكثر في نصّه",
            "الناشر كما في السجل",
            # An older generator's record-field paragraph. It reads like a
            # description and says nothing: the subject, the material, the
            # author, the year, and "the file is available for download".
            "كتاب في الدراسات الإسلامية؛", "مخطوط أو مطبوع عربي قديم؛",
            "كتاب علمي؛", "كتاب في الأدب؛", "كتاب في التاريخ والجغرافيا؛",
            "الملف كامل ومتاح للتحميل بصيغة PDF",
            # Notices, not descriptions: the first says there is nothing to
            # describe, the second names a folder and repeats its own title.
            "لا يقدّم سجل المصدر عن هذا الكتاب أكثر من عنوانه",
            "ملف يجمع عددًا من الكتب والرسائل تحت عنوان")

AR = re.compile(r"[\u0621-\u064A]+")
LAT = re.compile(r"[A-Za-z]+")


def _script(text):
    """Which script the text is written in: 'ar', 'latin', 'mixed' or ''."""
    ar = len(AR.findall(text or ""))
    lat = len(LAT.findall(text or ""))
    if ar and lat:
        return "mixed"
    if ar:
        return "ar"
    if lat:
        return "latin"
    return ""


def _letters(text):
    """Letters only, unified alef/ya forms, no diacritics."""
    t = re.sub(r"[\u064B-\u0652\u0670\u0640]", "", text or "")
    t = re.sub(r"[أإآٱ]", "ا", t)
    t = t.replace("ى", "ي").replace("ة", "ه")
    # Keep Latin letters too: an English description of an English-titled book
    # has zero Arabic letters, and counting only Arabic called every one of them
    # an echo - the same defect as a byte-vs-character count.
    return re.sub(r"[^\u0621-\u064Aa-z]", "", t).lower()


def _words(text):
    t = re.sub(r"[\u064B-\u0652\u0670\u0640]", "", text or "")
    t = re.sub(r"[أإآٱ]", "ا", t).replace("ى", "ي").replace("ة", "ه")
    return AR.findall(t)


def leftover(title, desc):
    """How many Arabic letters the description adds that the title does not have."""
    from collections import Counter
    pool = Counter(_letters(title))
    n = 0
    for ch in _letters(desc):
        if pool[ch] > 0:
            pool[ch] -= 1
        else:
            n += 1
    return n


def is_template(title, desc):
    """True when the description is era boilerplate, a title echo, or glue only."""
    d = (desc or "").strip()
    if not d:
        return False
    if any(e in d for e in ERA):
        return True
    if any(s in d for s in SCAFFOLD):
        return True
    # An English description of a book with an Arabic title is the source's own
    # text, not an echo. Only compare letters when both are in the same script:
    # a Latin description has zero Arabic letters by definition, and judging it
    # that way is how a working guard turns into a broken one.
    if _script(d) != _script(title or "") and _script(d) in ("latin", "ar"):
        return len(re.sub(r"\s+", " ", d).strip()) < 40
    words = [w for w in _words(d) if len(w) > 1]
    glue = {_letters(g) for g in GLUE}
    content = [w for w in words if w not in glue]
    if not content and _script(d) == "ar":
        return True
    # An echo: the description repeats the title's letters and adds under ~60
    # letters of its own. A sentence quoted from the book adds hundreds.
    return leftover(title, d) < 60


def bad_records(books):
    out = []
    for b in books:
        if is_template(b.get("title") or b.get("original_title") or "", b.get("desc") or ""):
            out.append(b)
    return out


def scan(root):
    """Every description that is a title echo, in both stores the pages read.

    books.json's `desc` comes from descriptions.json; the page's lede comes from
    content.json's `about`. A guard that watches only one of them leaves the
    other on the live page.
    """
    import json
    import os

    def load(name, default):
        try:
            return json.load(open(os.path.join(root, "data", name), encoding="utf-8"))
        except Exception:  # noqa: BLE001
            return default

    books = load("books.json", [])
    titles = {b["id"]: (b.get("title") or b.get("original_title") or "") for b in books}
    bad_desc, bad_about = [], []
    for b in books:
        if is_template(titles.get(b["id"], ""), b.get("desc") or ""):
            bad_desc.append((b["id"], (b.get("desc") or "")[:100]))
    for name, field, sink in (("descriptions.json", "text", None), ("content.json", "about", bad_about)):
        store = load(name, {})
        for rid, rec in (store or {}).items():
            text = (rec.get(field) if isinstance(rec, dict) else rec) or ""
            if is_template(titles.get(rid, ""), text):
                sink_ = bad_desc if sink is None else sink
                sink_.append((rid, text[:100]))
    return bad_desc, bad_about


def main(argv):
    import os
    import sys

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if "--selftest" in argv:
        cases = [
            ("هذا كتاب شموس الأنوار وكنوز الأسرار",
             "هذا كتاب شموس الأنوار وكنوز الأسرار، من مطبوعات القرن التاسع عشر. "
             "ومن موضوعاته الا، وان، عله، ورا، الام.", True),
            ("مختصر سيرة الرسول", "مختصر سيرة الرسول، من مطبوعات القرن التاسع عشر.", True),
            ("مختصر سيرة الرسول", "مختصر سيرة الرسول.", True),
            ("كتاب الأغاني", "يبدأ الكتاب بـ: الحمد لله الذي جعل الحمد أول ما يفتتح به "
             "الكلام، ثم ينتقل إلى ذكر من روى عنه الشعر، ويعرض بعد ذلك أخبار القبائل "
             "وأيامها في الجاهلية والإسلام، والكتاب مرتب في عشرين بابًا ظاهرة في نصه.", False),
            ("عنوان السجل مكتوب بالتركية العثمانية", "عنوان السجل مكتوب بالتركية العثمانية", True),
            # A Latin description under an Arabic title is the source's own text.
            ("متن شذور الذهب", "A classical Arabic grammar primer by Ibn Hisham, "
             "printed with an interlinear commentary and used in madrasa teaching.", False),
            ("متن شذور الذهب", "Precalculus 2e provides a comprehensive exploration of "
             "mathematical principles and meets scope and sequence requirements.", False),
            ("كتاب في التاريخ", "كتاب في التاريخ. ويكثر في نصّه ذكر وكان، فيها، تلك.", True),
        ]
        bad = 0
        for title, desc, want in cases:
            got = is_template(title, desc)
            print("  %s want=%s got=%s  %s" % ("OK " if got == want else "BAD", want, got, title[:40]))
            bad += got != want
        print("selftest failures: %d" % bad)
        return 1 if bad else 0

    bad_desc, bad_about = scan(root)
    print("descriptions that are era boilerplate, template scaffold or a title echo:")
    print("  books.json / descriptions.json: %d" % len(bad_desc))
    print("  content.json about (what the page shows): %d" % len(bad_about))
    for rid, text in bad_desc[:5]:
        print("  - desc  %s | %r" % (rid, text))
    for rid, text in bad_about[:5]:
        print("  - about %s | %r" % (rid, text))
    if bad_desc or bad_about:
        print("FAIL: a description must describe the book, not repeat its title")
        return 1
    print("ok: no description is a title echo")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

# A cataloguer's physical note is not a description of a book: "1 sheet : ill. ;
# 18 x 14 cm ... Manuscript, title devised by cataloger". It is honest metadata,
# and it belongs in the record's fields, not in the sentence that tells a reader
# what the book is about. Two or more of these markers and it is a physical note.
PHYS = re.compile(
    r"\b\d+\s*(?:x\s*\d+\s*)?cm\b|unnumbered|\bfolio\b|\bp\.\s*;|\bv\.\s*:|"
    r"\bmanuscript\b|title devised|in printed|\bill\.\b|\bplates?\b|\bex libris\b|"
    r"\bcloth\b|\bleaves\b|\bcataloger\b", re.I)


def is_physical(text):
    """True when the text is a cataloguer's description of the object."""
    hits = len(set(m.group(0).lower() for m in PHYS.finditer(text or "")))
    return hits >= 2


import json, os, sys, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import collect as C
books = C.load(C.BOOKS, [])
keep = [b for b in books if b['source'] in ('openstax', 'arxiv')]
docs = C.load(C.DOCS, {})
cache = {k: C.prune_meta(v) for k, v in C.load(C.CACHE, {}).items()}
by_id = {b['id']: b for b in keep}
def relaxed(doc, meta):
    m = meta.get('metadata', {})
    colls = [str(c).lower() for c in (doc.get('collection') or m.get('collection') or [])]
    if str(m.get('access-restricted-item', '')).lower() == 'true':
        return None
    if str(m.get('possible-copyright-status', '')).upper() == 'IN_COPYRIGHT':
        return None
    st = str(m.get('possible-copyright-status', '')).upper()
    lic = str(m.get('licenseurl', '')).lower()
    y = C.ce_year(m.get('date') or m.get('year') or doc.get('year') or doc.get('date'))
    if st == 'NOT_IN_COPYRIGHT' or 'publicdomain' in lic:
        return {"key": "public_domain", "label": "ملكية عامة",
                "evidence": "سجل أرشيف الإنترنت: ملكية عامة", "url": m.get('licenseurl') or ''}
    if 'creativecommons.org/licenses' in lic:
        return {"key": "open_license", "label": "رخصة مفتوحة",
                "evidence": "رخصة مشاع إبداعي معلنة على السجل", "url": m.get('licenseurl') or ''}
    institutional = bool(set(colls) & C.INSTITUTIONAL)
    if institutional and y and y <= 1928:
        return {"key": "public_domain", "label": "ملكية عامة",
                "evidence": "نسخة مؤسسية لطبعة صدرت عام %d قبل 1929" % y, "url": m.get('licenseurl') or ''}
    if institutional and not y and any(k in ' '.join(colls) for k in ('manuscript', 'lithograph', 'calligraphy', 'codex')):
        return {"key": "public_domain", "label": "ملكية عامة",
                "evidence": "نسخة مؤسسية لمخطوط/مطبوع حجري قديم بلا تاريخ نشر حديث", "url": m.get('licenseurl') or ''}
    return None
added = 0
for ident, doc in docs.items():
    bid = 'ia-' + ident
    if bid in by_id:
        continue
    meta = cache.get(ident)
    if not meta:
        continue
    rec = C.build_ia_record(doc, meta)
    if not rec:
        r = relaxed(doc, meta)
        if not r:
            continue
        doc2 = dict(doc)
        doc2.setdefault('title', meta.get('metadata', {}).get('title'))
        # build with a permissive rights stub
        m = meta.get('metadata', {})
        pdf = C.ia_pdf(meta)
        if not pdf:
            continue
        code, lbl = C.lang_of(m.get('language') or doc.get('language'))
        title = C.clean(m.get('title') or doc.get('title'), 220)
        import re as _re
        if not title or _re.search(r'catalog of copyright|annual report|session laws|telephone directory', title, _re.I):
            continue
        if code == 'und' and _re.search(r'[\u0600-\u06FF]', title):
            code, lbl = 'ar', 'العربية'
        if code == 'und' and any('islamic' in c or 'arabic' in c for c in colls):
            code, lbl = 'ar', 'العربية'
        colls = doc.get('collection') or m.get('collection') or []
        if isinstance(colls, str):
            colls = [colls]
        subj = m.get('subject') or doc.get('subject') or []
        if isinstance(subj, str):
            subj = _re.split(r'[;,]', subj)
        subj = [C.clean(s, 60) for s in subj if C.clean(s)][:6]
        rec = {"id": bid, "source": "archive", "src_id": ident, "title": title,
               "author": C.clean(m.get('creator') or doc.get('creator'), 120),
               "year": C.ce_year(m.get('date') or m.get('year') or doc.get('year')),
               "language": code, "language_label": lbl,
               "category": C.pick_category(subj, colls, code, 'archive'),
               "subjects": subj, "pages": int(m.get('imagecount') or 0) or None,
               "downloads": int(doc.get('downloads') or 0),
               "publisher": C.clean(m.get('publisher'), 120),
               "cover": "https://archive.org/services/img/" + ident,
               "file_url": "https://archive.org/download/%s/%s" % (ident, pdf[1]),
               "format": "PDF", "source_url": "https://archive.org/details/" + ident,
               "source_label": "أرشيف الإنترنت", "rights": r,
               "desc": C.clean(m.get('description'), 900), "added": C.TODAY}
    if rec['id'] not in by_id:
        by_id[rec['id']] = rec
        added += 1
import re as _re2
for r in by_id.values():
    if r.get('language') in (None, '', 'und'):
        blob = ' '.join([r.get('title', ''), r.get('publisher', ''), ' '.join(r.get('subjects') or [])])
        if _re2.search(r'[\u0600-\u06FF]', blob):
            r['language'], r['language_label'] = 'ar', 'العربية'
        else:
            r['language'], r['language_label'] = 'en', 'الإنجليزية'
allrecs = list(by_id.values())
quotas = {"heritage": 420, "literature": 110, "history": 90, "religion": 160,
          "philosophy": 60, "science": 90, "language": 60, "children": 60,
          "reference": 50, "textbooks": 160, "research": 60, "forms": 30}
allrecs = C.quota_trim(allrecs, quotas)
allrecs.sort(key=lambda r: (-int(r.get('downloads') or 0), r['title']))
json.dump(allrecs, open(C.BOOKS, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
# The day ledger is NOT written here. A tool that keeps its own count of what
# the catalogue holds is how updates.json drifted from the records (31 Dec: 65
# claimed against 279 records, and an added_arabic larger than its own added).
# The ledger is derived from the records by build.py, so this calls the build.
import subprocess
subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "build.py")],
               check=True)
import collections
print('total', len(allrecs), 'added', added)
print(collections.Counter(r['language'] for r in allrecs).most_common(5))
print(collections.Counter(r['category'] for r in allrecs).most_common())

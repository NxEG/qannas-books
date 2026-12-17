import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import collect as C
books = C.load(C.BOOKS, [])
fixed = 0
for b in books:
    if b.get('language') in (None, '', 'und'):
        blob = ' '.join([b.get('title', ''), b.get('publisher', ''), ' '.join(b.get('subjects') or [])])
        if re.search(r'[\u0600-\u06FF]', blob):
            b['language'], b['language_label'] = 'ar', 'العربية'
        else:
            b['language'], b['language_label'] = 'en', 'الإنجليزية'
        fixed += 1
json.dump(books, open(C.BOOKS, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('normalized', fixed, 'records; total', len(books))

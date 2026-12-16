import json, os, sys, time, concurrent.futures as cf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import collect as C

QUERIES = [
 ('mediatype:texts AND language:(Arabic) AND collection:(mcgilluniversityislamicstudies)', 600, 'downloads desc'),
 ('mediatype:texts AND language:(Arabic) AND collection:(mcgilluniversityislamiclithographs)', 400, 'downloads desc'),
 ('mediatype:texts AND language:(Arabic) AND collection:(mcgilluniversity)', 400, 'downloads desc'),
 ('mediatype:texts AND language:(Arabic) AND collection:(toronto)', 400, 'downloads desc'),
 ('mediatype:texts AND language:(Arabic) AND collection:(americana)', 150, 'downloads desc'),
 ('mediatype:texts AND language:(Arabic) AND possible-copyright-status:(NOT_IN_COPYRIGHT)', 200, 'downloads desc'),
 ('mediatype:texts AND language:(Persian) AND collection:(mcgilluniversityislamicstudies)', 120, 'downloads desc'),
 ('mediatype:texts AND language:(Arabic) AND collection:(universallibrary OR cdl OR library_of_congress OR getty)', 200, 'downloads desc'),
]
docs = {}
for q, rows, sort in QUERIES:
    try:
        for d in C.ia_search(q, rows, sort):
            docs.setdefault(d['identifier'], d)
    except Exception as e:
        print('!', q[:50], e)
    time.sleep(0.6)
print('arabic candidates', len(docs), flush=True)
cache = {k: C.prune_meta(v) for k, v in C.load(C.CACHE, {}).items()}
todo = [d for i, d in docs.items() if i not in cache]
todo.sort(key=lambda d: -int(d.get('downloads') or 0))
todo = todo[:520]
print('to fetch', len(todo), flush=True)

def work(d):
    try:
        return d['identifier'], C.prune_meta(C.ia_meta(d['identifier']))
    except Exception:
        return d['identifier'], None

with cf.ThreadPoolExecutor(max_workers=12) as ex:
    for n, (ident, meta) in enumerate(ex.map(work, todo), 1):
        if meta:
            cache[ident] = meta
        if n % 60 == 0:
            print(' …', n, flush=True)
            json.dump(cache, open(C.CACHE, 'w', encoding='utf-8'), ensure_ascii=False)
json.dump(cache, open(C.CACHE, 'w', encoding='utf-8'), ensure_ascii=False)
print('cache now', len(cache))

import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import collect as C
Q = [('mediatype:texts AND language:(Arabic) AND collection:(mcgilluniversityislamicstudies)', 800, 'downloads desc'),
     ('mediatype:texts AND language:(Arabic) AND collection:(mcgilluniversityislamiclithographs)', 500, 'downloads desc'),
     ('mediatype:texts AND language:(Arabic) AND collection:(mcgilluniversity)', 500, 'downloads desc'),
     ('mediatype:texts AND language:(Arabic) AND collection:(toronto)', 500, 'downloads desc'),
     ('mediatype:texts AND language:(Arabic) AND collection:(americana)', 200, 'downloads desc'),
     ('mediatype:texts AND language:(Arabic) AND possible-copyright-status:(NOT_IN_COPYRIGHT)', 300, 'downloads desc'),
     ('mediatype:texts AND language:(Persian) AND collection:(mcgilluniversityislamicstudies)', 150, 'downloads desc'),
     ('mediatype:texts AND language:(Arabic) AND collection:(universallibrary OR cdl OR library_of_congress OR getty)', 250, 'downloads desc')]
docs = C.load(C.DOCS, {})
n0 = len(docs)
for q, rows, sort in Q:
    try:
        for d in C.ia_search(q, rows, sort):
            docs.setdefault(d['identifier'], d)
    except Exception as e:
        print('!', e)
    time.sleep(0.4)
json.dump(docs, open(C.DOCS, 'w', encoding='utf-8'), ensure_ascii=False)
print('docs', n0, '->', len(docs))

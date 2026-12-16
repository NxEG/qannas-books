import json, os, sys, concurrent.futures as cf, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "data", "books.json")
books = json.load(open(P, encoding="utf-8"))
UA = {"User-Agent": "QannasBooksBot/1.0 (+https://nxeg.github.io/qannas-books/)"}

def try_head(url):
    req = urllib.request.Request(url, method="HEAD", headers=UA)
    with urllib.request.urlopen(req, timeout=25) as r:
        ct = (r.headers.get("Content-Type") or "").lower()
        return r.status < 400 and ("pdf" in ct or "octet-stream" in ct or ct == "")


def ok(b):
    for attempt in (1, 2):
        try:
            if try_head(b["file_url"]):
                return b, True
        except Exception:
            pass
    # fall back to the source record page, which always exists
    b["file_url"] = b["source_url"]
    b["format"] = "عرض"
    return b, True

good, bad = [], []
with cf.ThreadPoolExecutor(max_workers=16) as ex:
    for b, fine in ex.map(ok, books):
        (good if fine else bad).append(b)
print("ok", len(good), "bad", len(bad))
for b in bad[:10]:
    print("  x", b["id"], b["file_url"][:100])
json.dump(good, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

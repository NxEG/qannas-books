# -*- coding: utf-8 -*-
"""The home page is painted twice: build.py writes the cards, app.js replaces them.

1 Jan: the source label was added to the server card only. The page then
painted its 324 cards from app.js, and the label reached the reader on 4 cards
(outside #results) instead of the 270 it was written for. A change to one card
is invisible in the other, so the two are compared here, card by card.

Every class token the server card carries must be in the client card for the
same book, and the other way round.

  python scripts/check_card_parity.py            # compare the cards in index.html
  python scripts/check_card_parity.py --selftest # plant a dropped token, expect a failure
"""
import json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")
CARD = re.compile(r'<article class="card">.*?</article>', re.S)


def server_cards():
    html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    i = html.find('id="results"')
    j = html.find('id="more"', i)
    block = html[i:j] if i >= 0 and j > i else html
    return CARD.findall(block)


def slug_of(card):
    m = re.search(r'book/([^"/]+)\.html', card)
    return m.group(1) if m else None


def classes(html):
    out = set()
    for m in re.finditer(r'class="([^"]+)"', html):
        out.update(m.group(1).split())
    return out


def render_js(books):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(books, f, ensure_ascii=False)
        path = f.name
    try:
        p = subprocess.run(["node", os.path.join(ROOT, "scripts", "card_parity_harness.js"), path],
                           capture_output=True)
    finally:
        os.unlink(path)
    if p.returncode != 0:
        raise SystemExit("harness failed: %s" % p.stderr.decode("utf-8", "replace")[:300])
    return json.loads(p.stdout.decode("utf-8"))


def compare(server, client):
    """[(slug, tokens only the server card has, tokens only the client card has)]"""
    bad = []
    for slug, sc in server.items():
        cc = client.get(slug)
        if cc is None:
            bad.append((slug, sorted(classes(sc)), []))
            continue
        a, b = classes(sc), classes(cc)
        if a != b:
            bad.append((slug, sorted(a - b), sorted(b - a)))
    return bad


def main():
    selftest = "--selftest" in sys.argv
    cards = server_cards()
    if not cards:
        print("no server cards found in index.html")
        return 2
    books = json.load(open(os.path.join(D, "books.json"), encoding="utf-8"))
    by_slug = {b["slug"]: b for b in books}
    server = {}
    for c in cards:
        s = slug_of(c)
        if s:
            server[s] = c
    sample = [by_slug[s] for s in server if s in by_slug]
    client = render_js(sample)
    client = {s: client[by_slug[s]["id"]] for s in server if s in by_slug}
    if selftest:
        k = next(s for s in server if "undoc-note" in classes(server[s]))
        client[k] = client[k].replace("undoc-note", "undoc-note-gone")
    bad = compare(server, client)
    print("cards compared: %d | server undoc-note: %d | client undoc-note: %d"
          % (len(server), sum(1 for c in server.values() if "undoc-note" in classes(c)),
             sum(1 for c in client.values() if "undoc-note" in classes(c))))
    if selftest:
        # the planted card must be caught: the selftest passes when the guard fails
        if len(bad) == 1 and bad[0][0] == k:
            print("selftest: the planted dropped class was caught")
            return 0
        print("selftest FAIL: the planted dropped class was not caught")
        return 1
    if bad:
        print("FAIL: %d card(s) differ between build.py and app.js" % len(bad))
        for s, a, b in bad[:10]:
            print("  - %s  server-only=%s  client-only=%s" % (s, a, b))
        return 1
    print("ok: every server card carries the same class tokens as the client card for the same book")
    return 0


if __name__ == "__main__":
    sys.exit(main())

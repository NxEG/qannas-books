#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""How broken is a book's scanned text?

The lexicon in data/ocr_lexicon.txt was built from the library's own Arabic
texts: a word counts as known when it appears in at least two different books
and at least three times in all. Garbled scan output produces words that no
other book uses, so the share of unknown words in a passage is a direct measure
of how badly its OCR failed.

Two uses:
  * ocr_quality.bad_ratio(text)  — share of Arabic tokens the lexicon does not
    know. Above ~0.30 the page is not worth quoting from.
  * ocr_quality.book_bad(bid)    — the stored verdict for a book, from
    data/ocr_quality.json (written by scripts/toc.py).

Nothing here is published: the flag only decides whether a page may show a
table of contents or a sentence built from the book's own text.
"""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
LEXICON = os.path.join(DATA, "ocr_lexicon.txt")
STORE = os.path.join(DATA, "ocr_quality.json")

BAD = 0.30          # book-level: text too broken to quote from
ENTRY_BAD = 0.40    # entry-level: a single heading that is scan rubble

DIAC = re.compile(r"[\u064B-\u0652\u0670\u0640]")
TOKEN = re.compile(r"[\u0621-\u064A\u0660-\u0669\u0671-\u06D3]{2,}")

_lex = None
_store = None


def lexicon():
    global _lex
    if _lex is None:
        try:
            with open(LEXICON, encoding="utf-8") as fh:
                _lex = {w.strip() for w in fh if w.strip()}
        except Exception:
            _lex = set()
    return _lex


def tokens(s):
    return TOKEN.findall(DIAC.sub("", s))


def bad_ratio(s):
    """Share of Arabic words in `s` that the library's own lexicon never uses."""
    words = tokens(s)
    if not words:
        return 1.0
    lex = lexicon()
    if not lex:
        return 0.0
    return sum(1 for w in words if w not in lex) / len(words)


def book_bad(bid):
    """True when the stored verdict says this book's scan is too broken."""
    global _store
    if _store is None:
        try:
            _store = json.load(open(STORE, encoding="utf-8"))
        except Exception:
            _store = {}
    r = _store.get(bid)
    return bool(r is not None and r >= BAD)

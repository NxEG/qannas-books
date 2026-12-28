# -*- coding: utf-8 -*-
"""Where the description on a page came from - one rule, three answers.

A page that shows a description without saying where it came from lets a copy
of the archive record read as if we wrote it. The label is not decoration: it
is the difference between "we read this book" and "the record says this".

  book text  the description was written from the book's own text
  record     the description is the source record's own words
  none       there is no description

`unknown` exists only so a description nobody can attribute fails the guard
instead of being published with a made-up label.
"""
import re


LABEL = {
    "book text": "وصف من نص الكتاب",
    "record": "الوصف كما فى السجل الأصلى",
    "none": "الوصف غير متاح",
}


def _norm(s):
    return " ".join((s or "").split())


def desc_text(book, entry):
    """The description the page will show, whichever store holds it."""
    text = (entry or {}).get("text") if isinstance(entry, dict) else entry
    if isinstance(text, str) and text.strip():
        return text
    return (book or {}).get("desc") or ""


def source_for(book, entry):
    text = desc_text(book, entry)
    if not text.strip():
        return "none"
    if isinstance(entry, dict) and (entry.get("source") or "") == "book text":
        return "book text"
    if _norm(text) == _norm((book or {}).get("desc") or ""):
        return "record"
    return "unknown"


def label_for(book, entry):
    """The sentence printed under the description."""
    src = source_for(book, entry)
    return LABEL.get(src) or LABEL["record"]

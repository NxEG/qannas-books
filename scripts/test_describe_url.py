# -*- coding: utf-8 -*-
"""The text-file name must be URL-encoded before it goes into a URL.

Archive text files are named after the book: spaces, Arabic letters, commas,
brackets. A name pasted into a URL as-is raises "URL can't contain control
characters" or an ASCII encode error, and the record looks like it has no text
when it has plenty. describe.py encodes both the identifier and the name; this
test fails the moment either quote() is removed.

  python scripts/test_describe_url.py
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import describe

NAME = "من مسامراتنا _djvu.txt"          # a real archive file name: space + Arabic
SRC = "mn.musamratina"


def main():
    seen = {}

    def fake_text_file(src):
        return NAME

    def fake_fetch(url, limit=None, timeout=None):
        seen["url"] = url
        return "نص " * 2000

    describe.text_file = fake_text_file
    describe.fetch = fake_fetch
    book = {"id": "ia-mn.musamratina", "src_id": SRC, "source": "archive"}
    describe.signals_for(book)

    url = seen.get("url") or ""
    problems = []
    if not url:
        problems.append("no fetch happened at all")
    if " " in url:
        problems.append("the URL still holds a raw space")
    if "%20" not in url:
        problems.append("the space in the file name was not encoded (%20 missing)")
    if "%D9" not in url.upper():
        # The Arabic in the name has to survive as percent-encoded bytes; a URL
        # with none of them means the name never went through quote().
        problems.append("the Arabic part of the name is not percent-encoded")

    if problems:
        print("FAIL: " + "; ".join(problems))
        print("url was: " + url[:200])
        return 1
    print("ok: the file name is URL-encoded (%s)" % url.split("/")[-1][:60])
    return 0


if __name__ == "__main__":
    sys.exit(main())

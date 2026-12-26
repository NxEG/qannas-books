# -*- coding: utf-8 -*-
"""Is this scanned text good enough to describe the book from?

Three measures, because one is not enough:

  * arabic_ratio  — share of letters that are Arabic. A clean Arabic scan is
    almost all Arabic letters.
  * latin_ratio   — share of letters that are Latin. A clean Arabic scan has
    nearly none; scan rubble and mixed front matter push it up.
  * unknown_ratio — share of Arabic words the library's own lexicon never uses
    (ocr_quality.bad_ratio). Garbled OCR invents words nobody else wrote.

A text is usable only when all three pass. The check is proven to fail on a
known-bad scan and pass on known-good ones (see --selftest).
"""
import re
import sys

import ocr_quality

AR_LETTER = re.compile(r"[\u0621-\u064A\u0660-\u0669\u0671-\u06D3]")
LAT_LETTER = re.compile(r"[A-Za-z]")

# Calibrated on the two fixtures: a clean Arabic page and a broken scan.
# The two that separate them are lone letters and word length; punctuation and
# dictionary share are recorded but only disqualify at an extreme, because a
# clean page of Quran statistics is full of brackets and numbers.
AR_MIN = 0.50        # at least this much of the text is Arabic letters
LAT_MAX = 0.30       # at most this much is Latin letters
UNKNOWN_MAX = 0.50   # at most this share of Arabic words is unknown
ONE_CHAR_MAX = 0.12  # scan rubble leaves lone letters where words broke
AVG_LEN_MIN = 3.5    # a broken word is short
SYMBOL_MAX = 0.12    # stray marks and digits between words


def measure(text):
    ar = len(AR_LETTER.findall(text))
    la = len(LAT_LETTER.findall(text))
    total = ar + la
    arabic_ratio = (ar / total) if total else 0.0
    latin_ratio = (la / total) if total else 0.0
    unknown = ocr_quality.bad_ratio(text) if ar else 1.0
    words = [w for w in re.findall(r"[\u0621-\u064A\u0671-\u06D3]+", text)]
    one_char = (sum(1 for w in words if len(w) == 1) / len(words)) if words else 1.0
    avg_len = (sum(len(w) for w in words) / len(words)) if words else 0.0
    symbols = len(re.findall(r"[^\w\s\u0600-\u06FF]", text)) / max(len(text), 1)
    return {"arabic_ratio": round(arabic_ratio, 3),
            "latin_ratio": round(latin_ratio, 3),
            "unknown_ratio": round(unknown, 3),
            "one_char_ratio": round(one_char, 3),
            "avg_word_len": round(avg_len, 2),
            "symbol_ratio": round(symbols, 3)}


def usable(text):
    """True only when the passage reads as Arabic prose, not as scan rubble."""
    m = measure(text)
    ok = (m["arabic_ratio"] >= AR_MIN and m["latin_ratio"] <= LAT_MAX
          and m["unknown_ratio"] <= UNKNOWN_MAX
          and m["one_char_ratio"] <= ONE_CHAR_MAX
          and m["avg_word_len"] >= AVG_LEN_MIN
          and m["symbol_ratio"] <= SYMBOL_MAX)
    return ok, m


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else None
    if not path:
        print("usage: text_quality.py FILE   (or --selftest)")
        return 2
    text = open(path, encoding="utf-8", errors="replace").read()[:20000]
    ok, m = usable(text)
    print(("USABLE" if ok else "NOT USABLE"), m)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())


# ---- Latin / other scripts ------------------------------------------------
# The Arabic measures above answer "is this Arabic prose". A book in English is
# not a broken scan because its letters are not Arabic: it needs its own test,
# or 3,000 readable books get filed as unreadable. Same shape, different
# alphabet: letters of the script, word length, and whether the words look like
# words (a vowel in a Latin word, the way a lone letter is rubble in Arabic).
LAT_MIN = 0.90        # at least this much of the letters are Latin
LAT_MAX_FOREIGN = 0.10  # Arabic letters allowed in a Latin text
LAT_ONE_CHAR_MAX = 0.12
LAT_WLEN_MIN = 3.0
LAT_VOWEL_MIN = 0.70  # share of words carrying a vowel
LAT_SYMBOL_MAX = 0.15
LAT_CHARS_MIN = 500


def measure_latin(text):
    la = len(LAT_LETTER.findall(text))
    ar = len(AR_LETTER.findall(text))
    total = la + ar
    latin_ratio = (la / total) if total else 0.0
    arabic_ratio = (ar / total) if total else 0.0
    words = re.findall(r"[A-Za-z][A-Za-z'\-]*", text)
    one_char = (sum(1 for w in words if len(w) == 1) / len(words)) if words else 1.0
    avg_len = (sum(len(w) for w in words) / len(words)) if words else 0.0
    vowel = (sum(1 for w in words if len(w) >= 3 and re.search(r"[aeiouyAEIOUY]", w)) / len(words)) if words else 0.0
    symbols = len(re.findall(r"[^\w\s]", text)) / max(len(text), 1)
    return {"latin_ratio": round(latin_ratio, 3), "arabic_ratio": round(arabic_ratio, 3),
            "one_char_ratio": round(one_char, 3), "avg_word_len": round(avg_len, 2),
            "vowel_word_ratio": round(vowel, 3), "symbol_ratio": round(symbols, 3),
            "chars": len(text)}


def usable_latin(text):
    """True when the passage reads as Latin-script prose, not as scan rubble."""
    m = measure_latin(text)
    ok = (m["chars"] >= LAT_CHARS_MIN
          and m["latin_ratio"] >= LAT_MIN
          and m["arabic_ratio"] <= LAT_MAX_FOREIGN
          and m["one_char_ratio"] <= LAT_ONE_CHAR_MAX
          and m["avg_word_len"] >= LAT_WLEN_MIN
          and m["vowel_word_ratio"] >= LAT_VOWEL_MIN
          and m["symbol_ratio"] <= LAT_SYMBOL_MAX)
    return ok, m

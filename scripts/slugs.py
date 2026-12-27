# -*- coding: utf-8 -*-
"""The one slug rule.

A record's address is derived from its id in exactly one place. Two copies of
this rule drift, and a drifted slug means a page written at one address and
looked for at another (the halal stub and the book page would stop meeting).
"""
import re


def slugify(s):
    s = re.sub(r"[^a-z0-9\-]+", "-", (s or "").lower())
    return re.sub(r"-{2,}", "-", s).strip("-")[:90] or "book"

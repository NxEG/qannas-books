# -*- coding: utf-8 -*-
"""One rule for what a merge record means, used by collect and by the guard.

A merge is a decision: this record is that record. It stays true until someone
undoes it. So the same pair is written once, and a record already merged away
does not come back on the next collect and get merged again (28 Dec: 13 lines
for 6 records, and the same six merged again four hours later).
"""


def pairs(entries):
    """Every (loser_id, winner_id) a merges file holds."""
    out = set()
    for m in entries or []:
        if isinstance(m, dict) and m.get("loser_id") and m.get("winner_id"):
            out.add((m["loser_id"], m["winner_id"]))
    return out


def duplicate_pairs(entries):
    """Pairs written more than once, in the order they appear."""
    seen, dups = set(), []
    for m in entries or []:
        if not isinstance(m, dict):
            continue
        p = (m.get("loser_id"), m.get("winner_id"))
        if not all(p):
            continue
        if p in seen:
            dups.append(p)
        seen.add(p)
    return dups


def winners_of(entries):
    out = {}
    for loser, winner in pairs(entries):
        out.setdefault(loser, set()).add(winner)
    return out


def drop_known_losers(records, entries):
    """Records that are already merged into one that is still here.

    A loser whose winner is no longer in this run is kept: dropping it then
    would lose the book entirely.
    """
    have = {r.get("id") for r in records}
    wmap = winners_of(entries)
    keep = []
    for r in records:
        rid = r.get("id")
        wins = wmap.get(rid)
        if wins and any(w in have for w in wins):
            continue
        keep.append(r)
    return keep

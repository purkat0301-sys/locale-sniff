"""Column-level decisions: combine the readings of every cell."""

from __future__ import annotations

from dataclasses import dataclass, field

from . import dates as D
from . import numbers as N

THRESHOLD = 0.9  # share of non-empty cells that must parse for a column to count as numbers or dates


@dataclass
class Column:
    name: str
    index: int
    kind: str = "text"  # number | date | text | empty
    status: str = "n/a"  # certain | ambiguous | mixed | no-evidence | unsupported | n/a
    decimal: str = ""  # "." or "," for numbers
    groups: list[str] = field(default_factory=list)  # thousands separators seen
    order: str = ""  # DMY | MDY | YMD for dates, or NAMED when every date has a month name
    n_cells: int = 0
    n_filled: int = 0
    n_parsed: int = 0
    decisive: int = 0  # cells that settle the question on their own
    votes: dict[str, int] = field(default_factory=dict)
    ambiguous_examples: list[str] = field(default_factory=list)
    decisive_examples: list[str] = field(default_factory=list)
    exceptions: list[str] = field(default_factory=list)  # cells that did not parse
    notes: list[str] = field(default_factory=list)


def _examples(lst: list[str], v: str, k: int = 3) -> None:
    if v not in lst and len(lst) < k:
        lst.append(v)


def analyse(name: str, index: int, cells: list[str], threshold: float = THRESHOLD) -> Column:
    col = Column(name, index, n_cells=len(cells))
    filled = [c.strip() for c in cells if c.strip().lower() not in N.NULLS]
    col.n_filled = len(filled)
    if not filled:
        col.kind = "empty"
        return col
    nums = [(c, N.parse(c)) for c in filled]
    dts = [(c, D.parse(c)) for c in filled]
    n_num = sum(1 for _, p in nums if p.readings)
    n_dat = sum(1 for _, p in dts if p is not None)
    if n_num >= n_dat and n_num / len(filled) >= threshold:
        _number(col, nums)
    elif n_dat / len(filled) >= threshold:
        _date(col, dts)
    else:
        col.kind = "text"
        for c, p in nums:
            if not p.readings and D.parse(c) is None:
                _examples(col.exceptions, c, 3)
        if n_num / len(filled) >= 0.5:
            col.notes.append(f"{n_num} of {len(filled)} values look like numbers but fewer than {int(threshold * 100)}%, so the column is left as text")
        elif n_dat / len(filled) >= 0.5:
            col.notes.append(f"{n_dat} of {len(filled)} values look like dates but fewer than {int(threshold * 100)}%, so the column is left as text")
    return col


def _number(col: Column, nums: list[tuple[str, N.Parsed]]) -> None:
    col.kind = "number"
    votes = {",": 0, ".": 0}
    seps = False
    groups: set[str] = set()
    pct = aff = 0
    for c, p in nums:
        if not p.readings:
            _examples(col.exceptions, c)
            continue
        col.n_parsed += 1
        groups |= set(p.group_chars)
        pct += p.percent
        aff += p.has_affix and not p.percent
        if p.decisive:
            votes[p.readings[0].decimal] += 1
            _examples(col.decisive_examples, c)
        elif len(p.readings) == 2 and any(ch in c for ch in ",."):
            seps = True
            _examples(col.ambiguous_examples, c)
    col.votes = {k: v for k, v in votes.items() if v}
    col.decisive = sum(votes.values())
    col.groups = sorted(groups)
    if pct:
        col.notes.append(f"{pct} value(s) carry a % sign; it is dropped when normalising (12% becomes 12)")
    if aff:
        col.notes.append(f"{aff} value(s) carry a currency symbol or code; it is dropped when normalising")
    if votes[","] and votes["."]:
        col.status = "mixed"
        col.notes.append(f"{votes[',']} value(s) can only use a decimal comma and {votes['.']} only a decimal point")
    elif votes[","] or votes["."]:
        col.status = "certain"
        col.decimal = "," if votes[","] else "."
    elif seps:
        col.status = "ambiguous"
    else:
        col.status = "no-evidence"


def _date(col: Column, dts: list[tuple[str, D.ParsedDate | None]]) -> None:
    col.kind = "date"
    cand = set(D.ORDERS)
    votes: dict[str, int] = {}
    two = 0
    times = 0
    named = 0
    for c, p in dts:
        if p is None:
            _examples(col.exceptions, c)
            continue
        col.n_parsed += 1
        times += bool(p.time)
        if p.two_digit_year:
            two += 1
            continue
        if p.named:
            named += 1  # a month name fits every field order: it neither settles nor blocks the numeric cells
            _examples(col.decisive_examples, c)
            continue
        cand &= set(p.orders)
        if p.decisive:
            o = next(iter(p.orders))
            votes[o] = votes.get(o, 0) + 1
            _examples(col.decisive_examples, c)
        else:
            _examples(col.ambiguous_examples, c)
    if named:
        votes["NAMED"] = named
    col.votes = votes
    col.decisive = sum(votes.values())
    numeric = col.n_parsed - two - named
    if named:
        col.notes.append(f"{named} value(s) have a month name, so their month is not in doubt")
    if times:
        col.notes.append(f"{times} value(s) have a time of day; it is kept (as THH:MM:SS) when normalising")
    if two:
        col.status = "unsupported"
        col.notes.append(f"{two} value(s) have a two-digit year; the century cannot be guessed, so this column is never converted")
    elif numeric == 0:
        col.status = "certain"
        col.order = "NAMED"
    elif not cand:
        col.status = "mixed"
        col.notes.append("the values disagree about the field order: " + ", ".join(f"{n} only fit {o}" for o, n in sorted(votes.items()) if o != "NAMED"))
    elif len(cand) == 1:
        col.status = "certain"
        col.order = next(iter(cand))
    else:
        col.status = "ambiguous"
        col.notes.append("no value has a day above 12, so day-first and month-first both fit every value"
                         + (" written with numbers" if named else ""))


@dataclass
class Conversion:
    values: list[str]
    changed: int = 0
    failed: list[str] = field(default_factory=list)
    skipped_reason: str = ""
    used: str = ""  # what was applied: "decimal ','" or "order DMY"
    overridden: str = ""  # an assumption that the evidence contradicted


def convert(col: Column, cells: list[str], assume_decimal: str = "", assume_order: str = "") -> Conversion:
    out = list(cells)
    conv = Conversion(out)
    if col.kind == "number":
        dec = col.decimal
        if col.status in ("ambiguous", "no-evidence") and assume_decimal:
            dec = assume_decimal
        elif col.status == "certain" and assume_decimal and assume_decimal != col.decimal:
            conv.overridden = f"assumed decimal {assume_decimal!r} ignored: the values show {col.decimal!r}"
        if col.status == "mixed" or not dec:
            conv.skipped_reason = {"mixed": "mixed conventions", "ambiguous": "ambiguous (pass --decimal to choose)"}.get(col.status, "no decimal separator evidence")
            if col.status == "no-evidence" and not assume_decimal:
                dec = "."  # whole numbers: the choice cannot change any value, so just strip grouping
                conv.skipped_reason = ""
            else:
                return conv
        conv.used = "whole numbers" if col.status == "no-evidence" and not assume_decimal else f"decimal {dec!r}"
        for i, c in enumerate(cells):
            s = c.strip()
            if s.lower() in N.NULLS:
                continue
            p = N.parse(s)
            r = next((r for r in p.readings if r.decimal == dec), None)
            if r is None:
                conv.failed.append(c)
                continue
            new = N.plain(r.value)
            if new != c:
                out[i] = new
                conv.changed += 1
    elif col.kind == "date":
        order = col.order
        if col.status == "ambiguous" and assume_order:
            order = assume_order
            if order not in ("DMY", "MDY"):
                conv.skipped_reason = f"assumed order {order} does not fit (the values are not year-first)"
                return conv
        elif col.status == "certain" and assume_order and assume_order != col.order and col.order != "NAMED":
            conv.overridden = f"assumed order {assume_order} ignored: the values show {col.order}"
        if col.status in ("mixed", "unsupported") or not order:
            conv.skipped_reason = {"mixed": "mixed field orders", "unsupported": "two-digit years", "ambiguous": "ambiguous (pass --date-order to choose)"}[col.status]
            return conv
        conv.used = "month names" if order == "NAMED" else f"order {order}"
        for i, c in enumerate(cells):
            s = c.strip()
            if s.lower() in N.NULLS:
                continue
            p = D.parse(s)
            d = (next(iter(p.orders.values()), None) if p.named else p.orders.get(order)) if p else None
            if d is None:
                conv.failed.append(c)
                continue
            new = d.isoformat() + (f"T{p.time}" if p.time else "")
            if new != c:
                out[i] = new
                conv.changed += 1
    else:
        conv.skipped_reason = "not a number or date column"
    return conv

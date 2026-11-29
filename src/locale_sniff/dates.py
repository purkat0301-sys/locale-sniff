"""Parse one numeric date written in an unknown field order.

A date such as ``03/04/2026`` can be 3 April or 4 March; ``parse`` returns every field order
under which the text is a real calendar date, so a column can be resolved from the cells
that are not ambiguous (``29/11/2026`` is day-first for sure).
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass

ORDERS = ("DMY", "MDY", "YMD")

_RX = re.compile(
    r"^\s*(?P<a>\d{1,4})(?P<sep>[./\-]\s?| )(?P<b>\d{1,2})(?P=sep)(?P<c>\d{1,4})\.?"
    r"(?:(?:\s+|T)(?P<h>\d{1,2}):(?P<mi>\d{2})(?::(?P<s>\d{2}))?(?:\s*(?P<ap>[AaPp][Mm]))?)?\s*$"
)


@dataclass
class ParsedDate:
    orders: dict[str, dt.date]  # field order -> the date it gives
    time: str = ""  # "HH:MM:SS" when the cell had a time of day
    sep: str = ""
    two_digit_year: bool = False

    @property
    def decisive(self) -> bool:
        return len(self.orders) == 1


def _mk(y: int, m: int, d: int) -> dt.date | None:
    try:
        return dt.date(y, m, d)
    except ValueError:
        return None


def _time(m: re.Match) -> str | None:
    if m.group("h") is None:
        return ""
    h, mi, s = int(m.group("h")), int(m.group("mi")), int(m.group("s") or 0)
    ap = m.group("ap")
    if ap:
        if not 1 <= h <= 12:
            return None
        h = h % 12 + (12 if ap.lower() == "pm" else 0)
    if h > 23 or mi > 59 or s > 59:
        return None
    return f"{h:02d}:{mi:02d}:{s:02d}"


def parse(text: str) -> ParsedDate | None:
    m = _RX.match(text)
    if not m:
        return None
    a, b, c = m.group("a"), m.group("b"), m.group("c")
    tm = _time(m)
    if tm is None:
        return None
    out: dict[str, dt.date] = {}
    if len(a) == 4 and len(c) <= 2:  # year first: YMD (YDM is not used anywhere in practice)
        d = _mk(int(a), int(b), int(c))
        if d:
            out["YMD"] = d
        return ParsedDate(out, tm, m.group("sep").strip()) if out else None
    if len(c) == 4 and len(a) <= 2:
        for order, (mo, da) in (("DMY", (int(b), int(a))), ("MDY", (int(a), int(b)))):
            d = _mk(int(c), mo, da)
            if d:
                out[order] = d
        return ParsedDate(out, tm, m.group("sep").strip()) if out else None
    if len(a) <= 2 and len(c) == 2:
        return ParsedDate({}, tm, m.group("sep").strip(), two_digit_year=True)
    return None

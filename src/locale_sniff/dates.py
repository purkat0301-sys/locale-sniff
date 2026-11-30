"""Parse one numeric date written in an unknown field order.

A date such as ``03/04/2026`` can be 3 April or 4 March; ``parse`` returns every field order
under which the text is a real calendar date, so a column can be resolved from the cells
that are not ambiguous (``29/11/2026`` is day-first for sure).

Dates with a month name (``29 Nov 2026``, ``29. November 2026``, ``Nov 29, 2026``,
``29 de noviembre de 2026``, ``29 ноября 2026 г.``) are read by ``parse_named``: the name
fixes the month, so such a cell fits every field order and never needs a guess.
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass

from .months import month as _month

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
    named: bool = False  # the month was written as a word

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
        return parse_named(text)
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


_TIME = re.compile(r"(?:\s+|,\s*|T)(?P<h>\d{1,2}):(?P<mi>\d{2})(?::(?P<s>\d{2}))?(?:\s*(?P<ap>[AaPp][Mm]))?\s*$")
_TOKEN = re.compile(r"\d+|[^\W\d_]+\.?|[,./\-\s]+|.", re.UNICODE)
# words that sit between the parts of a written date: Spanish and Portuguese "de", Russian "г." (year),
# Ukrainian "р." (year), Kazakh "ж." (year)
_FILLERS = {"de", "del", "г", "р", "ж"}
_ORDINAL = {"st", "nd", "rd", "th"}


def parse_named(text: str) -> ParsedDate | None:
    """Read a date whose month is a word; None when the text is not exactly day, month name and year."""
    s = text.strip()
    if not s or not any(ch.isalpha() for ch in s):
        return None
    tm = ""
    t = _TIME.search(s)
    if t:
        tm = _time(t)
        if tm is None:
            return None
        s = s[: t.start()]
    parts: list[tuple[str, str]] = []  # ("num" | "mon", text)
    for tok in _TOKEN.findall(s):
        if tok.isdigit():
            parts.append(("num", tok))
        elif tok[0].isalpha():
            w = tok.rstrip(".").casefold()
            if w in _FILLERS:
                continue
            if w in _ORDINAL and parts and parts[-1][0] == "num" and len(parts[-1][1]) <= 2 and tok == w:
                continue  # 29th
            if _month(tok) is None:
                return None
            parts.append(("mon", tok))
        elif tok.strip(",./- \t\u00a0\u202f"):
            return None  # any other character
    kinds = "".join("M" if k == "mon" else "n" for k, _ in parts)
    if kinds not in ("nMn", "Mnn", "nnM"):
        return None
    mo = _month(next(v for k, v in parts if k == "mon"))
    nums = [v for k, v in parts if k == "num"]
    if kinds == "nMn":
        a, b = nums
        if len(a) == 4 and len(b) <= 2:
            y, d = a, b  # 2026 Nov 29
        elif len(b) == 4 and len(a) <= 2:
            d, y = a, b  # 29 Nov 2026
        elif len(a) <= 2 and len(b) == 2:
            return ParsedDate({}, tm, "", two_digit_year=True, named=True)  # 29-Nov-26
        else:
            return None
    elif kinds == "nnM":
        a, b = nums
        if len(a) == 4 and len(b) <= 2:
            y, d = a, b  # 2026 ж. 29 қараша
        else:
            return None
    else:
        a, b = nums
        if len(a) <= 2 and len(b) == 4:
            d, y = a, b  # Nov 29, 2026
        elif len(a) <= 2 and len(b) == 2:
            return ParsedDate({}, tm, "", two_digit_year=True, named=True)
        else:
            return None
    date = _mk(int(y), mo, int(d))
    if date is None:
        return None
    return ParsedDate({o: date for o in ORDERS}, tm, "", named=True)

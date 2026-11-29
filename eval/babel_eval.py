"""Measure locale-sniff against CLDR (through Babel) on every locale Babel knows.

Ground truth: the strings are *produced* by Babel for a known locale and value, so the true
decimal symbol and the true value of every cell are known by construction (labels are CLDR's,
not mine).  Babel's strict parser is a second, independent judge for the question "could this
column also be read the other way?".  The tool is scored per column:

  right       decided, and the decision and every converted value are the true ones
  wrong       decided, and a decision or a value is wrong            <- must be 0
  fair        declined to decide, and Babel agrees both readings fit every cell
  missed      declined to decide although Babel accepts only one reading   (lost evidence)
"""

from __future__ import annotations

import datetime as dt
import random
import re
import sys
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from babel import Locale  # noqa: E402
from babel.core import UnknownLocaleError  # noqa: E402
from babel.dates import format_date, get_date_format, parse_date  # noqa: E402
from babel.localedata import locale_identifiers  # noqa: E402
from babel.numbers import NumberFormatError, format_currency, format_decimal, parse_decimal  # noqa: E402

from locale_sniff.columns import analyse, convert  # noqa: E402

rng = random.Random(2026)


def values(kind: str, n: int = 24) -> list[Decimal]:
    out = []
    for _ in range(n):
        if kind == "price":  # always two decimals
            out.append(Decimal(rng.randint(1, 20_000_000)) / 100)
        elif kind == "mixed":  # 0 to 3 decimals, small and large
            p = rng.choice([0, 1, 2, 3])
            out.append(Decimal(rng.randint(1, 10 ** rng.choice([2, 4, 6, 8]))) / (10 ** p))
        elif kind == "whole":  # integers, many of them grouped
            out.append(Decimal(rng.randint(1, 10 ** rng.choice([2, 4, 6, 8]))))
        elif kind == "milli":  # exactly three decimals: the classic trap ("1,234")
            out.append(Decimal(rng.randint(1, 9999)) / 1000)
    return out


def ref_accepts(strings: list[str], dec: str, expected: list[Decimal] | None) -> bool:
    """Does Babel's strict parser accept every cell under the 'en' (decimal point) or 'de' (comma) reading?"""
    loc = "en" if dec == "." else "de"
    try:
        for s in strings:
            parse_decimal(s, locale=loc, strict=True)
    except NumberFormatError:
        return False
    return True


def score_numbers() -> dict:
    res: dict[str, Counter] = defaultdict(Counter)
    bad: list[str] = []
    for ident in sorted(locale_identifiers()):
        try:
            loc = Locale.parse(ident)
            sym = loc.number_symbols["latn"]
        except (UnknownLocaleError, KeyError, ValueError):
            res["all"]["locale skipped (no latn symbols)"] += 1
            continue
        if sym["decimal"] not in ".,":
            res["all"]["locale skipped (decimal symbol not . or ,)"] += 1
            continue
        for kind in ("price", "mixed", "whole", "milli"):
            vals = values(kind)
            pattern = "#,##0.00" if kind == "price" else "#,##0.###"
            cells = [format_decimal(v, format=pattern, locale=loc, numbering_system="latn") for v in vals]
            col = analyse("c", 0, cells)
            tag = res[kind]
            tag["columns"] += 1
            if col.kind != "number":
                tag["not recognised as numbers"] += 1
                bad.append(f"{ident} {kind}: not numbers: {cells[:3]}")
                continue
            if col.status == "certain":
                cv = convert(col, cells)
                got = [Decimal(x) for x in cv.values]
                if col.decimal == sym["decimal"] and got == vals and not cv.failed:
                    tag["right"] += 1
                else:
                    tag["WRONG"] += 1
                    bad.append(f"{ident} {kind}: decided {col.decimal!r}, truth {sym['decimal']!r}: {cells[:3]}")
            elif col.status in ("ambiguous", "no-evidence"):
                other = "." if sym["decimal"] == "," else ","
                # honest abstention: the opposite reading must also parse every cell (Babel strict), or the cells carry no separators
                has_seps = any(ch in c for c in cells for ch in ",.")
                if not has_seps or ref_accepts(cells, other, None) and ref_accepts(cells, sym["decimal"], None):
                    tag["fair (declined; Babel accepts both readings)" if has_seps else "fair (no separators at all)"] += 1
                else:
                    tag["missed (declined; Babel accepts one reading)"] += 1
                    bad.append(f"{ident} {kind}: declined: {cells[:4]}")
            else:
                tag[f"other status {col.status}"] += 1
                bad.append(f"{ident} {kind}: {col.status}: {cells[:4]}")
    return {"res": res, "bad": bad}


def score_currency() -> dict:
    """Currency-formatted cells: the tool must read them to the right value or not recognise them (never a wrong value)."""
    by: dict[str, Counter] = defaultdict(Counter)
    bad = []
    for ident in sorted(locale_identifiers()):
        try:
            loc = Locale.parse(ident)
            sym = loc.number_symbols["latn"]
        except (UnknownLocaleError, KeyError, ValueError):
            continue
        if sym["decimal"] not in ".,":
            continue
        for cur in ("EUR", "USD", "GBP", "JPY", "CHF", "SEK", "PLN", "INR", "BRL"):
            vals = [Decimal(rng.randint(100, 9_000_000)) / 100 for _ in range(12)]
            try:
                cells = [format_currency(v, cur, locale=loc, numbering_system="latn") for v in vals]
            except Exception:
                continue
            if cur == "JPY":
                vals = [v.quantize(Decimal(1)) for v in vals]
                cells = [format_currency(v, cur, locale=loc, numbering_system="latn") for v in vals]
            col = analyse("c", 0, cells)
            grp = "whole-unit currency (JPY)" if cur == "JPY" else "2-decimal currencies"
            c = by[grp]
            c["columns"] += 1
            if col.kind != "number":
                c["not recognised"] += 1
                bad.append(f"{ident} {cur}: not numbers {cells[:2]}")
                continue
            if col.status == "certain":
                cv = convert(col, cells)
                if [Decimal(x) for x in cv.values] == vals and not cv.failed:
                    c["right"] += 1
                else:
                    c["WRONG"] += 1
                    bad.append(f"{ident} {cur}: {cells[:3]} -> {cv.values[:3]}")
            else:
                c[f"declined ({col.status})"] += 1
                if cur != "JPY":
                    bad.append(f"{ident} {cur}: declined {cells[:3]}")
    return {"res": by, "bad": bad}


def _order(pattern: str) -> str:
    pos = {ch: pattern.index(ch) for ch in "dMy" if ch in pattern}
    return "".join({"d": "D", "M": "M", "y": "Y"}[ch] for ch in sorted(pos, key=pos.get))


_SIMPLE = re.compile(r"^[dMy]+([./\- ]+[dMy]+){2}$")


def score_dates() -> dict:
    res: dict[str, Counter] = defaultdict(Counter)
    bad: list[str] = []
    for ident in sorted(locale_identifiers()):
        try:
            loc = Locale.parse(ident)
            pat = get_date_format("short", loc).pattern
        except (UnknownLocaleError, ValueError, KeyError):
            continue
        pat = pat.replace("yyyy", "y").replace("yy", "yyyy") if "yyyy" not in pat else pat
        pat = re.sub(r"(?<!y)y(?!y)", "yyyy", pat)
        if not _SIMPLE.match(pat.replace(" ", " ")):
            res["all"]["locale skipped (short pattern has literals or month names)"] += 1
            continue
        truth = _order(pat)
        for scen in ("any day", "days up to 12"):
            ds = []
            for _ in range(30):
                y, m = rng.randint(1990, 2035), rng.randint(1, 12)
                d = rng.randint(1, 28 if scen == "any day" else 12)
                ds.append(dt.date(y, m, d))
            cells = [format_date(d, format=pat, locale=loc) for d in ds]
            col = analyse("c", 0, cells)
            tag = res[scen]
            tag["columns"] += 1
            if col.kind != "date":
                tag["not recognised as dates"] += 1
                bad.append(f"{ident} {scen}: not dates {cells[:3]} pat {pat}")
                continue
            if col.status == "certain":
                cv = convert(col, cells)
                if col.order == truth and [x[:10] for x in cv.values] == [d.isoformat() for d in ds] and not cv.failed:
                    tag["right"] += 1
                else:
                    tag["WRONG"] += 1
                    bad.append(f"{ident} {scen}: decided {col.order}, truth {truth}: {cells[:3]}")
            elif col.status == "ambiguous":
                # Babel as the second judge: the day-first and month-first reference locales must both accept every cell
                ok = {}
                for refname, ref in (("DMY", "en_GB"), ("MDY", "en_US")):
                    try:
                        for s in cells:
                            parse_date(s.replace("-", "/").replace(".", "/").replace(" ", "/"), locale=ref)
                        ok[refname] = True
                    except Exception:
                        ok[refname] = False
                if all(ok.values()) and truth in ("DMY", "MDY"):
                    tag["fair (declined; Babel accepts both orders)"] += 1
                else:
                    tag["missed (declined; Babel accepts one order)"] += 1
                    bad.append(f"{ident} {scen}: declined {cells[:3]} truth {truth} babel {ok}")
            else:
                tag[f"other status {col.status}"] += 1
                bad.append(f"{ident} {scen}: {col.status} {cells[:3]}")
    return {"res": res, "bad": bad}


def score_sizes() -> dict:
    """How many rows does a column need?  Same locales, columns of 1..24 numbers (mixed precision) or dates."""
    res: dict[str, Counter] = defaultdict(Counter)
    for ident in sorted(locale_identifiers()):
        try:
            loc = Locale.parse(ident)
            sym = loc.number_symbols["latn"]
            pat = get_date_format("short", loc).pattern
        except (UnknownLocaleError, KeyError, ValueError):
            continue
        if sym["decimal"] not in ".,":
            continue
        for n in (1, 2, 3, 5, 10, 24):
            vals = values("mixed", n)
            cells = [format_decimal(v, format="#,##0.###", locale=loc, numbering_system="latn") for v in vals]
            col = analyse("c", 0, cells)
            tag = res[f"numbers, {n:>2} rows"]
            tag["columns"] += 1
            if col.kind != "number":
                tag["not recognised"] += 1
            elif col.status == "certain":
                cv = convert(col, cells)
                tag["right" if col.decimal == sym["decimal"] and [Decimal(x) for x in cv.values] == vals else "WRONG"] += 1
            else:
                tag["declined"] += 1
        pat = re.sub(r"(?<!y)y+(?!y)", "yyyy", pat)
        if not _SIMPLE.match(pat):
            continue
        truth = _order(pat)
        for n in (1, 2, 3, 5, 10, 24):
            ds = [dt.date(rng.randint(1990, 2035), rng.randint(1, 12), rng.randint(1, 28)) for _ in range(n)]
            cells = [format_date(d, format=pat, locale=loc) for d in ds]
            col = analyse("c", 0, cells)
            tag = res[f"dates,   {n:>2} rows"]
            tag["columns"] += 1
            if col.kind != "date":
                tag["not recognised"] += 1
            elif col.status == "certain":
                cv = convert(col, cells)
                tag["right" if col.order == truth and [x[:10] for x in cv.values] == [d.isoformat() for d in ds] else "WRONG"] += 1
            else:
                tag["declined"] += 1
    return {"res": res, "bad": []}


def show(title: str, d: dict, key: str = "res") -> int:
    print(f"## {title}")
    wrong = 0
    items = d[key].items() if isinstance(d[key], dict) else [("all", d[key])]
    if isinstance(d[key], Counter):
        items = [("all", d[key])]
    for name, c in items:
        print(f"  {name}: " + ", ".join(f"{k}={v}" for k, v in sorted(c.items(), key=lambda kv: (kv[0] != 'columns', kv[0]))))
        wrong += c.get("WRONG", 0)
    return wrong


if __name__ == "__main__":
    n = score_numbers()
    cur = score_currency()
    dts = score_dates()
    sz = score_sizes()
    w = show("numbers (CLDR locales x 4 column kinds)", n) + show("currency amounts", cur) + show("dates (CLDR short patterns)", dts) + show("column length (random values, any day 1-28)", sz)
    for tag in ("bad",):
        for name, d in (("numbers", n), ("currency", cur), ("dates", dts)):
            for line in d[tag][:12]:
                print("  ", name, line)
    sys.exit(1 if w else 0)

"""Measure month-name dates against CLDR (through Babel).

Ground truth: for every Babel locale, 30 random dates are formatted with the locale's own
CLDR "medium" or "long" date pattern, so the true date of every cell is known by
construction and the month names are CLDR's, not this repository's.

The split was fixed before the first run:
  dev      the "medium" patterns, used while writing the month tables
  holdout  the "long" patterns, run once after the tables were final   (--split holdout)

A column is "right" when it is read as dates and every converted cell equals the true ISO
date, "WRONG" when any converted cell differs, and "not recognised" when it is not read as a
date column (nothing is converted). Locales of languages the tool has no month names for are
counted separately: they should be "not recognised", never WRONG.
"""

from __future__ import annotations

import argparse
import datetime as dt
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from babel import Locale  # noqa: E402
from babel.core import UnknownLocaleError  # noqa: E402
from babel.dates import format_date, get_date_format  # noqa: E402
from babel.localedata import locale_identifiers  # noqa: E402

from locale_sniff.columns import analyse, convert  # noqa: E402
from locale_sniff.months import LANGUAGES  # noqa: E402


def run(split: str, show: int) -> int:
    width = {"dev": "medium", "holdout": "long"}[split]
    rng = random.Random(2026 if split == "dev" else 2027)
    res = {"supported": Counter(), "other": Counter()}
    bad: list[str] = []
    for ident in sorted(locale_identifiers()):
        try:
            loc = Locale.parse(ident)
            pat = get_date_format(width, loc).pattern
        except (UnknownLocaleError, ValueError, KeyError):
            continue
        if "MMM" not in pat and "LLL" not in pat:
            continue  # this pattern writes the month as a number
        if loc.number_symbols.get("latn") is None:
            continue
        group = "supported" if loc.language in LANGUAGES else "other"
        ds = [dt.date(rng.randint(1990, 2035), rng.randint(1, 12), rng.randint(1, 28)) for _ in range(30)]
        try:
            cells = [format_date(d, format=pat, locale=loc) for d in ds]
        except Exception:
            continue
        if not all(c.isascii() or not any(ch.isdigit() and not ch.isascii() for ch in c) for c in cells):
            continue  # non-Latin digits are out of scope
        tag = res[group]
        tag["columns"] += 1
        col = analyse("c", 0, cells)
        if col.kind != "date" or col.status != "certain":
            tag["not recognised"] += 1
            if group == "supported":
                bad.append(f"{ident} {pat!r}: {col.kind}/{col.status} {cells[:2]}")
            continue
        cv = convert(col, cells)
        wrong = [(c, v) for c, v, d in zip(cells, cv.values, ds) if v != c and v[:10] != d.isoformat()]
        if wrong:
            tag["WRONG"] += 1
            bad.append(f"WRONG {ident} {pat!r}: {wrong[:2]}")
        elif cv.failed:
            tag["partly (cells left as they were and reported)"] += 1
            if group == "supported":
                bad.append(f"partly {ident} {pat!r}: {cv.failed[:3]}")
        else:
            tag["right"] += 1
    print(f"split: {split} (CLDR {width} patterns with a month name); languages with month names here: {' '.join(LANGUAGES)}")
    for g, c in res.items():
        print(f"  {g:9} locales: " + ", ".join(f"{k}={c[k]}" for k in ("columns", "right", "partly (cells left as they were and reported)", "not recognised", "WRONG")))
    for line in bad[:show]:
        print("   ", line)
    return 1 if any(c["WRONG"] for c in res.values()) else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["dev", "holdout"], default="dev")
    ap.add_argument("--show", type=int, default=40)
    a = ap.parse_args()
    sys.exit(run(a.split, a.show))

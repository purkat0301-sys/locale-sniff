"""Delimiter sniffing on synthetic CSVs (labels by construction, i.e. OWN labels), against Python's csv.Sniffer.

Tables are written with csv.writer using a known delimiter.  Cells are numbers in the style
that clashes with delimiters (decimal commas, thousands points, ISO dates), short text, and
text that contains the *other* candidate delimiters (quoted by the writer).
"""

from __future__ import annotations

import csv
import io
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from locale_sniff.csvio import sniff_delimiter  # noqa: E402

rng = random.Random(11)
DELIMS = [",", ";", "\t", "|"]
WORDS = ["alpha", "beta, gamma", "x;y", "tab\there", "pipe|here", "plain", "O'Neil", 'say "hi"', "a b c"]


def cell(kind: str) -> str:
    if kind == "dec_comma":
        return f"{rng.randint(1, 99999) / 100:.2f}".replace(".", ",")
    if kind == "thousands":
        return f"{rng.randint(1000, 9_999_999):,}".replace(",", ".")
    if kind == "date":
        return f"2026-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}"
    if kind == "int":
        return str(rng.randint(0, 999))
    return rng.choice(WORDS)


def table(delim: str, kinds: list[str], rows: int) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=delim, lineterminator=rng.choice(["\n", "\r\n"]))
    w.writerow([f"col{i}" for i in range(len(kinds))])
    for _ in range(rows):
        w.writerow([cell(k) for k in kinds])
    return buf.getvalue()


def main() -> int:
    ours = base = 0
    n = 4000
    miss: list[str] = []
    for t in range(n):
        d = rng.choice(DELIMS)
        width = rng.randint(2, 8)
        kinds = [rng.choice(["dec_comma", "thousands", "date", "int", "text"]) for _ in range(width)]
        text = table(d, kinds, rng.randint(3, 40))
        got = sniff_delimiter(text)
        ours += got == d
        try:
            b = csv.Sniffer().sniff(text[:20000], delimiters=",;\t|").delimiter
        except csv.Error:
            b = ""
        base += b == d
        if got != d and len(miss) < 5:
            miss.append(f"truth {d!r} got {got!r}: {text[:80]!r}")
    print(f"locale-sniff: {ours}/{n} right; csv.Sniffer (restricted to the same four delimiters): {base}/{n}")
    for m in miss:
        print("  miss", m)
    return 0


if __name__ == "__main__":
    sys.exit(main())

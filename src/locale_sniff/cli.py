"""Command line: ``locale-sniff detect`` and ``locale-sniff normalize``."""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path

from . import __version__
from .columns import THRESHOLD, analyse, convert
from .csvio import Table, read
from .report import json_report, text_report


def _load(path: str, args) -> Table:
    delim = args.delimiter
    if delim == "tab":
        delim = "\t"
    try:
        raw = Path(path).read_bytes() if path != "-" else sys.stdin.buffer.read()
    except OSError as exc:
        raise SystemExit(f"locale-sniff: {path}: {exc.strerror or exc}") from None
    try:
        return read(raw, args.encoding, delim)
    except (UnicodeDecodeError, LookupError) as exc:
        raise SystemExit(f"locale-sniff: {path}: cannot decode with {args.encoding!r}: {exc}") from None


def _cols(t: Table, threshold: float):
    return [analyse(h, i, [r[i] for r in t.rows], threshold) for i, h in enumerate(t.header)]


def _common(p: argparse.ArgumentParser) -> None:
    p.add_argument("--encoding", help="text encoding (default: UTF-8 with BOM handling, else cp1252)")
    p.add_argument("--delimiter", choices=[",", ";", "tab", "|"], help="field delimiter (default: sniffed)")
    p.add_argument("--threshold", type=float, default=THRESHOLD, help=f"share of non-empty cells that must parse for a column to count as numbers or dates (default {THRESHOLD})")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="locale-sniff", description="Detect and normalise the number and date conventions of CSV columns.")
    ap.add_argument("--version", action="version", version=f"locale-sniff {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("detect", help="report the convention of every column")
    d.add_argument("files", nargs="+")
    d.add_argument("--json", action="store_true")
    d.add_argument("--strict", action="store_true", help="exit 1 if any column is ambiguous, mixed or unsupported")
    _common(d)
    n = sub.add_parser("normalize", help="write a copy with plain numbers (1234.56) and ISO dates (2026-11-29)")
    n.add_argument("file")
    n.add_argument("-o", "--out", required=True)
    n.add_argument("--decimal", choices=[".", ","], help="decimal symbol to assume for columns whose values do not settle it")
    n.add_argument("--date-order", choices=["DMY", "MDY"], help="field order to assume for date columns whose values do not settle it")
    n.add_argument("--column", action="append", help="only convert this column (repeatable)")
    n.add_argument("--out-delimiter", choices=[",", ";", "tab", "|"], help="delimiter for the output (default: same as input)")
    n.add_argument("--bom", action="store_true", help="write a UTF-8 BOM (so Excel opens the file as UTF-8)")
    n.add_argument("--allow-skips", action="store_true", help="exit 0 even if a column was skipped or a cell could not be converted (the default is exit 1, the file is written either way)")
    _common(n)
    args = ap.parse_args(argv)

    if args.cmd == "detect":
        bad = 0
        out = []
        for f in args.files:
            t = _load(f, args)
            cols = _cols(t, args.threshold)
            bad += sum(c.status in ("ambiguous", "mixed", "unsupported") for c in cols)
            out.append(json_report(f, t, cols) if args.json else text_report(f, t, cols))
        print(json.dumps(out if len(out) > 1 else out[0], indent=2, ensure_ascii=False) if args.json else "\n\n".join(out))
        return 1 if args.strict and bad else 0

    t = _load(args.file, args)
    cols = _cols(t, args.threshold)
    wanted = set(args.column or [])
    unknown = wanted - set(t.header)
    if unknown:
        print(f"locale-sniff: no such column: {', '.join(sorted(unknown))}", file=sys.stderr)
        return 2
    new_rows = [list(r) for r in t.rows]
    problems = 0
    for c in cols:
        if c.kind not in ("number", "date") or (wanted and c.name not in wanted):
            continue
        cells = [r[c.index] for r in t.rows]
        cv = convert(c, cells, args.decimal or "", args.date_order or "")
        if cv.overridden:
            print(f"warning: {c.name}: {cv.overridden}", file=sys.stderr)
        if cv.skipped_reason:
            problems += 1
            print(f"skipped {c.name}: {cv.skipped_reason}", file=sys.stderr)
            continue
        for i, v in enumerate(cv.values):
            new_rows[i][c.index] = v
        if cv.failed:
            problems += 1
            print(f"warning: {c.name}: {len(cv.failed)} cell(s) do not fit {cv.used} and were left as written, e.g. {cv.failed[0]!r}", file=sys.stderr)
        print(f"{c.name}: {c.kind}, {cv.used}, {cv.changed} cell(s) rewritten", file=sys.stderr)
    delim = args.out_delimiter or t.delimiter
    if delim == "tab":
        delim = "\t"
    buf = io.StringIO(newline="")
    w = csv.writer(buf, delimiter=delim, lineterminator="\n")
    w.writerow(t.header)
    w.writerows(new_rows)
    data = buf.getvalue().encode("utf-8")
    if args.bom:
        data = b"\xef\xbb\xbf" + data
    Path(args.out).write_bytes(data)
    print(f"wrote {args.out}" + (f" ({problems} problem(s) above; those columns or cells are unchanged)" if problems else ""), file=sys.stderr)
    return 1 if problems and not args.allow_skips else 0

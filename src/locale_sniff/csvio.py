"""Read a CSV of unknown encoding and delimiter."""

from __future__ import annotations

import codecs
import csv
import io
from dataclasses import dataclass

CANDIDATES = (",", ";", "\t", "|")


@dataclass
class Table:
    header: list[str]
    rows: list[list[str]]
    encoding: str
    delimiter: str
    notes: list[str]


def decode(raw: bytes, encoding: str | None) -> tuple[str, str, list[str]]:
    notes: list[str] = []
    if encoding:
        return raw.decode(encoding), encoding, notes
    if raw.startswith(codecs.BOM_UTF8):
        return raw[3:].decode("utf-8"), "utf-8-sig", notes
    if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return raw.decode("utf-16"), "utf-16", notes
    try:
        return raw.decode("utf-8"), "utf-8", notes
    except UnicodeDecodeError:
        notes.append("not valid UTF-8; read as cp1252 (the usual Excel export). Pass --encoding to override")
        return raw.decode("cp1252", errors="replace"), "cp1252", notes


def sniff_delimiter(text: str) -> str:
    """The delimiter under which the first rows have the most consistent field count above one."""
    sample = text[:200_000]
    best, best_score = ",", -1.0
    for d in CANDIDATES:
        try:
            rows = [r for r in csv.reader(io.StringIO(sample), delimiter=d) if r][:60]
        except csv.Error:
            continue
        if not rows:
            continue
        counts: dict[int, int] = {}
        for r in rows:
            counts[len(r)] = counts.get(len(r), 0) + 1
        n, freq = max(counts.items(), key=lambda kv: (kv[1], kv[0]))
        score = 0.0 if n < 2 else (freq / len(rows)) * (1 + min(n, 10) / 100)
        if score > best_score + 1e-9:
            best, best_score = d, score
    return best


def read(raw: bytes, encoding: str | None = None, delimiter: str | None = None) -> Table:
    text, enc, notes = decode(raw, encoding)
    delim = delimiter or sniff_delimiter(text)
    rows = [r for r in csv.reader(io.StringIO(text, newline=""), delimiter=delim) if r]
    if not rows:
        return Table([], [], enc, delim, notes + ["the file is empty"])
    header, body = rows[0], rows[1:]
    width = len(header)
    ragged = sum(1 for r in body if len(r) != width)
    if ragged:
        notes.append(f"{ragged} row(s) have a different number of fields than the header; they are padded or cut when read")
    body = [(r + [""] * width)[:width] for r in body]
    return Table(header, body, enc, delim, notes)

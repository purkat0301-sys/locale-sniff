"""Plain-text and JSON reports."""

from __future__ import annotations

from .columns import Column
from .csvio import Table

_DELIM = {",": "comma", ";": "semicolon", "\t": "tab", "|": "pipe"}
_ORDER = {"DMY": "day/month/year", "MDY": "month/day/year", "YMD": "year-month-day", "NAMED": "month names"}


def convention(c: Column) -> str:
    if c.kind == "number":
        if c.status == "certain":
            g = f", thousands {' '.join(repr(x) for x in c.groups)}" if c.groups else ""
            return f"decimal {c.decimal!r}{g}"
        if c.status == "ambiguous":
            return "decimal '.' or ','"
        if c.status == "mixed":
            return "mixed"
        return "whole numbers"
    if c.kind == "date":
        if c.status == "certain":
            return _ORDER[c.order]
        if c.status == "ambiguous":
            return "day/month or month/day"
        return {"mixed": "mixed", "unsupported": "two-digit year"}.get(c.status, "")
    return ""


def evidence(c: Column) -> str:
    if c.kind in ("text", "empty"):
        return ""
    if c.status == "certain":
        ex = ", ".join(c.decisive_examples)
        return f"{c.decisive} decisive value(s), e.g. {ex}"
    if c.status == "ambiguous":
        ex = ", ".join(c.ambiguous_examples)
        return f"nothing settles it; e.g. {ex}"
    if c.status == "mixed":
        return "; ".join(c.notes[:1])
    return ""


def text_report(name: str, t: Table, cols: list[Column]) -> str:
    out = [f"{name}: {len(t.rows)} rows, {len(t.header)} columns, {t.encoding}, {_DELIM.get(t.delimiter, repr(t.delimiter))}-separated"]
    for n in t.notes:
        out.append(f"  note: {n}")
    rows = [("column", "kind", "convention", "status", "evidence")]
    for c in cols:
        rows.append((c.name or f"#{c.index + 1}", c.kind, convention(c), c.status.upper() if c.status in ("ambiguous", "mixed", "unsupported") else c.status, evidence(c)))
    w = [max(len(r[i]) for r in rows) for i in range(4)]
    for i, r in enumerate(rows):
        out.append("  " + "  ".join(r[j].ljust(w[j]) for j in range(4)) + "  " + r[4])
        if i == 0:
            out.append("  " + "  ".join("-" * w[j] for j in range(4)))
    for c in cols:
        for n in c.notes:
            out.append(f"  {c.name}: {n}")
        if c.kind in ("number", "date") and c.exceptions:
            out.append(f"  {c.name}: {len(c.exceptions)}+ cell(s) are not {c.kind}s, e.g. " + ", ".join(repr(x) for x in c.exceptions))
    return "\n".join(out)


def json_report(name: str, t: Table, cols: list[Column]) -> dict:
    return {
        "file": name, "rows": len(t.rows), "encoding": t.encoding, "delimiter": t.delimiter, "notes": t.notes,
        "columns": [
            {"name": c.name, "kind": c.kind, "status": c.status, "decimal": c.decimal or None, "thousands": c.groups, "date_order": c.order or None,
             "filled": c.n_filled, "parsed": c.n_parsed, "decisive": c.decisive, "notes": c.notes, "exceptions": c.exceptions}
            for c in cols
        ],
    }

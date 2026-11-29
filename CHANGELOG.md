# Changelog

Dates are Asia/Shanghai.

## [0.1.0] - 2026-11-29
- `detect` reports, per column, whether numbers use a decimal point or comma (and which thousands separator) and whether dates are day-first, month-first or year-first, with `certain` / `ambiguous` / `mixed` / `unsupported` status.
- `normalize` writes plain numbers and ISO dates, leaves unresolved columns alone and exits 1 unless `--allow-skips`.
- Delimiter and encoding sniffing.
- Measured against every Babel (CLDR) locale and 4000 synthetic delimiter cases (docs/EVAL.md).

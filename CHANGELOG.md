# Changelog

Dates are Asia/Shanghai.

## [0.2.0] - 2026-11-30
- Dates with month names (`29 Nov 2026`, `Nov 29, 2026`, `29. November 2026`, `29 de noviembre de 2026`, `29 ноября 2026 г.`), full or abbreviated, in 15 languages. A column of them is reported as `month names`, `certain`, and normalised to ISO; mixed with numeric dates, the name cells neither settle nor block the numeric order. Two-digit years with a name (`29-Nov-26`) stay unsupported.
- Measured on CLDR medium (dev) and long (held-out) patterns: held-out first run 260 of 270 locale columns right, 0 wrong (docs/EVAL.md section 6). `Jänner` and `setiembre` added after that run.
- New example `examples/month-names.csv`, checked in CI; 66 new tests (207 in total).

## [0.1.0] - 2026-11-29
- `detect` reports, per column, whether numbers use a decimal point or comma (and which thousands separator) and whether dates are day-first, month-first or year-first, with `certain` / `ambiguous` / `mixed` / `unsupported` status.
- `normalize` writes plain numbers and ISO dates, leaves unresolved columns alone and exits 1 unless `--allow-skips`.
- Delimiter and encoding sniffing.
- Measured against every Babel (CLDR) locale and 4000 synthetic delimiter cases (docs/EVAL.md).

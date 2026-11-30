> **Is `1,234` one thousand two hundred thirty-four, or one point two three four? Is `03/04/2026` the 3rd of April or the 4th of March?**
> locale-sniff reads a CSV column, tells you which convention it uses, and says "cannot tell" when the values really do not settle it, instead of guessing. Then it rewrites numbers as `1234.56` and dates as ISO. Zero dependencies.

<div align="center">

# locale-sniff

**Detect, don't guess: decimal separators and date orders in CSV files.**

[![CI](https://github.com/purkat0301-sys/locale-sniff/actions/workflows/ci.yml/badge.svg)](https://github.com/purkat0301-sys/locale-sniff/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB.svg)](pyproject.toml)
[![Dependencies: 0](https://img.shields.io/badge/dependencies-0-brightgreen.svg)](pyproject.toml)

<img src="docs/detect.svg" alt="locale-sniff detect on a German export (certain) and on a file where nothing settles the convention (ambiguous)" width="900">

<sub>Real output on the made-up files in <a href="examples">examples/</a>, made with <a href="https://github.com/purkat0301-sys/readme-shots">readme-shots</a>.</sub>

</div>

---

## Why

A CSV that comes out of a German, French or Brazilian Excel writes `1.234,56` and `29.11.2026`; one from a US system writes `1,234.56` and `11/29/2026`. Loading both with the wrong setting does not fail, it silently produces 1.23456 instead of 1234.56, or swaps March and April. Pandas and spreadsheets need you to *know* the convention in advance. This tool works it out from the values themselves: a `1.234,56` or a `29.11.2026` in the column proves it. When nothing proves it (a column of `1,234`, or dates that all have a day of 12 or less), it says so and asks you to choose, rather than picking a side.

## Quick start

```bash
pip install git+https://github.com/purkat0301-sys/locale-sniff

locale-sniff detect export.csv                  # what does every column use?
locale-sniff detect export.csv --json --strict  # for scripts; exit 1 if any column is unclear
locale-sniff normalize export.csv -o clean.csv  # numbers as 1234.56, dates as 2026-11-29
locale-sniff normalize export.csv -o clean.csv --decimal , --date-order DMY   # choose for the unclear columns
```

<div align="center">
<img src="docs/normalize.svg" alt="normalize rewrites the German export with plain numbers and ISO dates" width="760">
</div>

Month names settle the month on their own (0.2.0):

<div align="center">
<img src="docs/months.svg" alt="detect on a file with month-name dates in two styles next to a numeric date column" width="760">
</div>

When a column cannot be resolved, `normalize` leaves it as it was, says why, still writes the file, and exits 1 (`--allow-skips` changes the exit code to 0):

<div align="center">
<img src="docs/refuse.svg" alt="normalize skipping two ambiguous columns and exiting 1" width="760">
</div>

## What it handles

- **Numbers:** decimal point or comma; thousands separators `,` `.` space, no-break and narrow spaces, apostrophes; Indian grouping (`12,34,567.89`); negatives as `-5`, `5-`, `(5)`; currency signs and ISO codes (`€`, `US$`, `CHF`, `kr`); a `%` sign (dropped when normalising, so `12%` becomes `12`).
- **Dates:** day-month-year, month-day-year and year-month-day with `/ . - ` or space separators (`29. 11. 2026.` too), with an optional time of day, 12 or 24 hour.
- **Month names (new in 0.2.0):** `29 Nov 2026`, `29. November 2026`, `Nov 29, 2026`, `29-Nov-2026`, `29 de noviembre de 2026`, `29 ноября 2026 г.`, full or abbreviated, in Danish, Dutch, English, French, German, Italian, Kazakh, Norwegian, Polish, Portuguese, Russian, Spanish, Swedish, Turkish and Ukrainian. The name settles the month, so these cells never need a guess; they do not settle the numeric dates in the same column. An abbreviation that could mean two months (French `jui.`) is left alone.
- **Files:** UTF-8 (with or without a BOM), UTF-16, and a fall-back to cp1252 that it tells you about; the delimiter (`,` `;` tab `|`) is sniffed unless you give one.
- **Honesty about doubt:** a column is `certain` only if at least one value rules out the other reading; otherwise it is `AMBIGUOUS`. `mixed` means some values need a decimal comma and others a point. Evidence always beats an assumption you pass in (with a warning).
- Ids like `R-1001` and values with units (`12 kg`) are text, not numbers, and are never touched.

## What was measured

[docs/EVAL.md](docs/EVAL.md) has the method, the numbers and what was fixed after the first run. The test strings are produced by [Babel](https://babel.pocoo.org/) (CLDR) for every locale it knows, so the true answer is known, and Babel's strict parser is a second judge of whether declining was fair.

- **Numbers:** 1141 locales x 4 kinds of column: every decided column is right (0 wrong); the only declines are 261 of 4564: whole-number columns without any separator (256), and 5 columns where Babel agrees that both readings fit every value.
- **Currency amounts** (9 currencies x every locale): 9103 right, 0 wrong, 25 not recognised (currency names it does not know).
- **Dates** (every CLDR short pattern with a year, 1087 locales): 1085 right when the days vary; when every day is 12 or less it declined in 799 locales, and Babel agrees both orders fit in all of them.
- The first run was not clean: 18 locales with unusual thousands separators and 8 date patterns were not recognised (never misread); they were fixed and the run repeated. A column of one value is decided about two times in three; ten values settle every locale tested.
- **Delimiters:** 4000 of 4000 synthetic tables (my own labels, built to be hard; Python's `csv.Sniffer` gets 3898 of them).
- **Month names:** CLDR's own medium and long date patterns, 30 dates per locale. Held-out long patterns, first run: 260 of 270 locale columns right, 2 partly converted (Peruvian and Uruguayan `setiembre`, left as written and reported), 8 not recognised (Austrian `Jänner`, and English in Deseret and Shavian script and Kazakh in Arabic script), 0 wrong. `Jänner` and `setiembre` were added afterwards. In the 856 locale columns of other languages, 0 wrong.
- 207 unit tests on Python 3.10 to 3.13. The Babel evals are not run in CI.

## Limits

- The eval strings come from CLDR formatters, not from real exports. Typos, manual edits and half-converted files are covered only by unit tests.
- Latin digits only; no Arabic-Indic or other digit systems.
- Two-digit years (`29/11/26`, `29-Nov-26`) are not converted; such a column is reported as unsupported.
- Month names only in the 15 languages listed above, in Latin or Cyrillic script. Weekday names (`Sunday, 29 November 2026`) are not read.
- A percent sign is dropped, not divided by 100. Values with units (`12 kg`) are left as text.
- A column of whole numbers has no decimal separator to find; it is reported as such.
- It trusts what the cells say. If someone exported `1,5` for a US report, it will read a decimal comma.

## Compared with other options

- pandas `read_csv` takes `decimal=`, `thousands=` and `dayfirst=` from the caller, and spreadsheets apply the machine's regional settings. Not run here.
- A GitHub search on 2026-11-29 for the obvious keywords found localisation-file tools and UI input helpers rather than a CSV column detector in Python; I did not run any of them and make no claim about them.

## Develop

```bash
python -m pip install -r requirements-dev.txt -e .
python -m pytest
```

Dependencies are pinned in `requirements-dev.txt`, and the workflow actions are pinned to commit SHAs. Plan: [ROADMAP.md](ROADMAP.md). Changes: [CHANGELOG.md](CHANGELOG.md).

## License

MIT, see [LICENSE](LICENSE). The example files were written for this repository.

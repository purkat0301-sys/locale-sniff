# What was measured

Run on 2026-11-29 (Asia/Shanghai) with the scripts in `eval/`. Raw output: [eval-output.txt](eval-output.txt).

The question: **when locale-sniff decides how a column writes numbers or dates, is it right, and when it declines, was declining fair?**

## Where the labels come from

The strings are *produced* by [Babel](https://babel.pocoo.org/) (the Python port of the Unicode CLDR locale data) for a known locale and a known value, so the true decimal symbol, the true field order and the true value of every cell are known by construction, and they are CLDR's, not mine. Babel's strict parser is then used as a second judge of "could this column also be read the other way?". Babel is used only at eval time; none of its data is copied into this repository.

Each column is scored:

| result | meaning |
|---|---|
| right | decided, and the decision and **every converted value** equal the truth |
| WRONG | decided, and the decision or a value differs from the truth (must be 0) |
| fair | declined to decide, and Babel agrees that both readings fit every cell (or the cells have no separators at all) |
| not recognised | not read as numbers or dates, so nothing was converted |

## 1. Numbers, all CLDR locales

1141 locales whose Latin-digit decimal symbol is `.` or `,` (6 locales with other symbols are skipped), 24 values per column, four kinds of column:

```
price  (always 2 decimals)       right=1141
mixed  (0 to 3 decimals)         right=1141
whole  (integers, grouped)       right=885   fair (no separators at all)=256
milli  (exactly 3 decimals)      right=1136  fair (declined; Babel accepts both readings)=5
WRONG: 0 in every row
```

The 5 fair declines in `milli` are columns where every value looked like `1,234` and nothing said whether it is 1.234 or 1234.

**Not a first-try result.** The first run recognised 1123 of 1141 locales: 18 locales write the thousands separator with a character I had not handled (the Arabic comma U+060C in Kashmiri and N'Ko, and the reversed comma U+2E41 in the Adlam-script Fulah locales). Those columns were reported as "not recognised" (never as a wrong number); I then mapped the three look-alike characters and re-ran. Before the fix there were also no wrong answers.

## 2. Currency amounts

Nine currencies (EUR, USD, GBP, JPY, CHF, SEK, PLN, INR, BRL) formatted by every locale, 12 amounts per column:

```
2-decimal currencies   9128 columns: right=9103, not recognised=25, WRONG=0
whole-unit (JPY)       1141 columns: declined (ambiguous)=866, declined (no-evidence)=273, not recognised=2, WRONG=0
```

The 25 not recognised are currency names the tool does not know (for example Bulgarian "щ.д.", Breton "$ SU", Serbian Cyrillic "зл"). Yen amounts have no decimals, so `JP¥ 1,234` really can be read two ways; declining is the honest result. (For JPY the fairness was not checked with Babel, because Babel cannot parse currency strings; the claim rests on the cells having no decimal part.) The first run was 8588 right of 10269 columns; the rest were currency signs like `JP¥` and `$US`, right-to-left marks and the Adlam comma, fixed afterwards.

## 3. Dates, all CLDR short patterns

The locale's short date pattern with a four-digit year, kept when it is only day, month, year and separators (60 locales use month names or literals and are skipped): 1087 locales, 30 dates per column.

```
any day (1 to 28)      right=1085   not recognised=2
days up to 12 only     right=286 (year-first locales)   fair=799 (Babel accepts day-first and month-first)   not recognised=2
WRONG: 0
```

The first run left 8 locale columns unrecognised because patterns like Slovak `d. M. yyyy` (a dot followed by a space) were not handled; fixed afterwards. The 2 remaining not recognised are the Kako (kkj) pattern `dd/MM yyyy`, which mixes a slash and a space. When every day is 12 or less the tool says so instead of guessing, and in all 799 of those cases Babel agrees that both orders parse.

## 4. How many rows does a column need?

Same locales, columns of 1 to 24 random values (mixed precision numbers, dates on any day 1 to 28):

```
rows    numbers: right / declined          dates: right / declined / not recognised
  1            763 / 378                          722 / 357 / 2
  2           1024 / 117                          927 / 152 / 2
  3           1104 /  37                         1025 /  54 / 2
  5           1138 /   3                         1071 /   8 / 2
 10           1141 /   0                         1079 /   0 / 2
WRONG: 0 at every size
```

A single row is enough about two times in three; ten rows settle every locale tested. The declined columns at small sizes are the ones where the few values do not settle the question.

## 5. Delimiter sniffing (own labels, synthetic)

`eval/delimiter_eval.py` writes 4000 random tables with `csv.writer` (delimiter known by construction; decimal commas, thousands points, ISO dates, and text that contains the other candidate delimiters). These labels are mine, constructed to be hard for a naive sniffer, not independent.

```
locale-sniff: 4000/4000 right; Python csv.Sniffer (restricted to the same four delimiters): 3898/4000
```

## 6. Month names (added 2026-11-30, version 0.2.0)

`eval/months_eval.py --split dev|holdout`. Raw output: [months-eval-output.txt](months-eval-output.txt). For every Babel locale whose CLDR medium or long date pattern writes the month as a word, 30 random dates (days 1 to 28, years 1990 to 2035) are formatted with that pattern. The month names in the cells are CLDR's; the tables in `src/locale_sniff/months.py` were written for this repository, not copied from CLDR. Scored per column: **right** (every cell converted to the true ISO date), **partly** (some cells did not fit and were left as written and reported), **not recognised** (not read as a date column), **WRONG** (any cell converted to a different date).

The split was fixed before the first run: medium patterns (`29 Nov 2026`) are the dev set, used while writing the tables; long patterns (`29 November 2026`) are the holdout, run once afterwards.

```
                          columns  right  partly  not recognised  WRONG
dev, 15 languages             244    237       1               6      0
holdout, 15 languages         270    260       2               8      0   <- first run
holdout, other languages      856     16       8             832      0
```

- The 6 dev misses are English in the Deseret and Shavian scripts and Kazakh in Arabic script (out of scope). The 1 partly is Moroccan French, where CLDR abbreviates both June and July as `jui.`: those cells really cannot be read, and they are left as written.
- The holdout found two real gaps: Austrian and South Tyrolean German `Jänner` (2 locales, not recognised) and `setiembre` in Peruvian and Uruguayan Spanish (2 locales, partly). Both words were added after the run, so the holdout figure above is the one before the fix. Re-run after it (no longer held out): 264 right, 6 not recognised (the scripts above), 0 wrong.
- In languages without tables (Indonesian, Swahili, Slovenian, ...) a column is usually not recognised; when most of its abbreviations happen to match, the cells that do not match are left as written and reported. No cell was ever converted to a wrong date.

## What this does not show

- **Synthetic cells.** The cells come from Babel's formatter, not from real exports. Real files add typos, mixed conventions, stray text and manual edits. The mixed-convention and "not a number" paths are covered by unit tests, not by this eval.
- **Latin digits only.** Arabic-Indic and other digit systems are not read.
- **A column can be wrong in one way this eval cannot see:** a human exporting numbers in a convention that differs from the locale pattern. The tool reports what the cells say.
- **Dates with two-digit years are not converted.** Month names are measured in section 6, for the 15 languages the tool knows; the short patterns that use them (60 locales) are still outside sections 3 and 4.
- **Eval size.** 24 cells per column is more than many real columns have; section 4 shows what fewer rows do.
- **"fair" is judged by Babel's strict parser**, which is itself a parser with its own limits; it is an independent judge, not a perfect one.
- The ISO 4217 code list embedded in the tool comes from CLDR's list of currencies (current and historic) and is a factual list, not a measured one.

## Reproduce

```bash
python -m venv evalvenv && evalvenv/bin/pip install babel && evalvenv/bin/pip install -e .
evalvenv/bin/python eval/babel_eval.py
evalvenv/bin/python eval/delimiter_eval.py
evalvenv/bin/python eval/months_eval.py --split dev
evalvenv/bin/python eval/months_eval.py --split holdout
```

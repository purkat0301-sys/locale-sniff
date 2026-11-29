from decimal import Decimal

import pytest

from locale_sniff.numbers import parse, plain


def reads(s):
    return {r.decimal: r.value for r in parse(s).readings}


@pytest.mark.parametrize("s,dec,val", [
    ("1.234,56", ",", "1234.56"),
    ("1,234.56", ".", "1234.56"),
    ("12,5", ",", "12.5"),
    ("12.5", ".", "12.5"),
    ("0,123", ",", "0.123"),
    ("0.123", ".", "0.123"),
    ("1234,56", ",", "1234.56"),
    ("1 234,56", ",", "1234.56"),
    ("1\u00a0234,56", ",", "1234.56"),
    ("1\u202f234,56", ",", "1234.56"),
    ("1'234.56", ".", "1234.56"),
    ("1\u2019234.56", ".", "1234.56"),
    ("1.234.567,89", ",", "1234567.89"),
    ("12,34,567.89", ".", "1234567.89"),
    ("1,234,567.89", ".", "1234567.89"),
])
def test_decisive(s, dec, val):
    r = reads(s)
    assert list(r) == [dec] and r[dec] == Decimal(val)


@pytest.mark.parametrize("s,a,b", [("1,234", "1.234", "1234"), ("1.234", "1.234", "1234"), ("999,999", "999.999", "999999")])
def test_three_digit_group_is_ambiguous(s, a, b):
    r = reads(s)
    sym = s[1] if s[1] in ",." else s[3]
    other = "." if sym == "," else ","
    assert r[sym] == Decimal(a) and r[other] == Decimal(b)


def test_repeated_symbol_is_a_thousands_separator():
    assert reads("1.234.567") == {",": Decimal("1234567")}
    assert reads("1,234,567") == {".": Decimal("1234567")}


def test_integers_say_nothing():
    assert reads("1234") == {".": Decimal(1234), ",": Decimal(1234)}
    assert reads("1 234") == {".": Decimal(1234), ",": Decimal(1234)}


@pytest.mark.parametrize("s", ["", "abc", "1.2.3", "1,2,3", "12,34.5,6", "1 23", "1,23,4", "1..2", "1,", "5 5", "1.234,56,7", "12 34,5", "1,234 567", "0,000,1", "00,123,456"])
def test_not_a_number(s):
    assert parse(s).readings == []


@pytest.mark.parametrize("s", ["-5", "5-", "(5)", "\u22125", "- 5", "-5,0"])
def test_negative_forms(s):
    p = parse(s)
    assert p.negative and all(r.value < 0 for r in p.readings)


def test_double_negative_rejected():
    assert parse("-5-").readings == []


@pytest.mark.parametrize("s", ["\u20ac1.234,56", "1.234,56 \u20ac", "EUR 1.234,56", "1.234,56 EUR", "US$ 1.234,56", "R$ 1.234,56", "kr 1 234,56", "1.234,56 z\u0142", "CHF 1\u2019234.50"])
def test_currency_affixes_are_stripped(s):
    p = parse(s)
    assert len(p.readings) == 1 and p.has_affix and not p.percent


@pytest.mark.parametrize("s", ["R-1001", "ABC-12", "xyz1", "12 kg", "A1", "12abc", "N/A"])
def test_ids_and_units_are_not_numbers(s):
    assert parse(s).readings == []


def test_percent():
    p = parse("12,5 %")
    assert p.percent and reads("12,5 %") == {",": Decimal("12.5")}


def test_bidi_marks_are_ignored():
    assert reads("\u200f1,234.50\u00a0\u20ac") == {".": Decimal("1234.50")}


def test_group_chars_reported():
    assert parse("1 234,5").group_chars == {" "}
    assert parse("1.234,5").group_chars == {"."}


def test_plain_keeps_places_and_avoids_exponent():
    assert plain(Decimal("1234.50")) == "1234.50"
    assert plain(Decimal("1E+3")) == "1000"
    assert plain(Decimal("-0")) == "0"


def test_leading_zero_cannot_be_a_group():
    assert list(reads("0,500")) == [","]
    assert list(reads("012,345")) == [","]


@pytest.mark.parametrize("s", ["12\u060c423.74", "12\u066c423.74", "12\u2e41423.74"])
def test_comma_lookalikes_used_as_thousands_separators(s):
    assert reads(s) == {".": Decimal("12423.74")}

import datetime as dt

import pytest

from locale_sniff.dates import parse


def orders(s):
    p = parse(s)
    return None if p is None else {k: v.isoformat() for k, v in p.orders.items()}


def test_iso_is_year_first_only():
    assert orders("2026-11-29") == {"YMD": "2026-11-29"}
    assert orders("2026/1/2") == {"YMD": "2026-01-02"}


def test_day_above_twelve_settles_it():
    assert orders("29/11/2026") == {"DMY": "2026-11-29"}
    assert orders("11/29/2026") == {"MDY": "2026-11-29"}


def test_small_numbers_are_ambiguous():
    assert orders("03/04/2026") == {"DMY": "2026-04-03", "MDY": "2026-03-04"}


def test_same_day_both_ways_is_still_two_orders():
    p = parse("05/05/2026")
    assert set(p.orders) == {"DMY", "MDY"} and not p.decisive


@pytest.mark.parametrize("s", ["31/02/2026", "13/13/2026", "2026-13-01", "0/1/2026", "2026-02-30"])
def test_impossible_dates(s):
    assert parse(s) is None


def test_leap_day():
    assert orders("29.02.2028") == {"DMY": "2028-02-29"}
    assert parse("29.02.2027") is None or "DMY" not in parse("29.02.2027").orders


@pytest.mark.parametrize("s", ["29.11.2026", "29/11/2026", "29-11-2026", "29 11 2026", "29. 11. 2026", "29.11.2026."])
def test_separators(s):
    assert orders(s) == {"DMY": "2026-11-29"}


def test_mixed_separators_rejected():
    assert parse("29/11-2026") is None


def test_time_of_day():
    assert parse("2026-11-29 14:30").time == "14:30:00"
    assert parse("2026-11-29T14:30:15").time == "14:30:15"
    assert parse("11/29/2026 2:05 PM").time == "14:05:00"
    assert parse("11/29/2026 12:00 AM").time == "00:00:00"
    assert parse("11/29/2026 12:00 PM").time == "12:00:00"
    assert parse("2026-11-29 25:00") is None
    assert parse("2026-11-29 13:00 PM") is None


def test_two_digit_year_is_flagged_not_guessed():
    p = parse("29/11/26")
    assert p.two_digit_year and p.orders == {}


@pytest.mark.parametrize("s", ["", "2026", "11/2026", "a/b/c", "1/2/3/4", "20261129", "2026-11-29 extra"])
def test_not_a_date(s):
    assert parse(s) is None


def test_values_are_dates():
    assert parse("1/2/2026").orders["DMY"] == dt.date(2026, 2, 1)

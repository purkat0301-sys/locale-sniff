import pytest

from locale_sniff.columns import analyse, convert
from locale_sniff.dates import parse
from locale_sniff.months import CONFLICTS, month


def iso(s):
    p = parse(s)
    return None if p is None or not p.orders else {d.isoformat() for d in p.orders.values()}


@pytest.mark.parametrize("s", [
    "29 Nov 2026", "29 November 2026", "29-Nov-2026", "29. November 2026", "Nov 29, 2026", "November 29th, 2026",
    "2026 Nov 29", "29 nov. 2026", "29 novembre 2026", "29 de noviembre de 2026", "29 de novembro de 2026",
    "29 ноября 2026 г.", "29 нояб. 2026 г.", "29 листопада 2026 р.", "2026 ж. 29 қараша", "29 Kasım 2026",
    "29 KASIM 2026", "29 listopada 2026", "29 nov 2026", "29. november 2026", "NOV 29 2026",
])
def test_many_ways_to_write_one_day(s):
    assert iso(s) == {"2026-11-29"}


@pytest.mark.parametrize("word,n", [
    ("Mär", 3), ("März", 3), ("mars", 3), ("marts", 3), ("mrt", 3), ("Mai", 5), ("mayo", 5), ("maj", 5), ("мая", 5),
    ("juil.", 7), ("févr.", 2), ("sept", 9), ("Sept.", 9), ("ago", 8), ("Jänner", 1), ("setiembre", 9), ("dic", 12), ("des", 12), ("czerwca", 6), ("paź", 10),
])
def test_month_words(word, n):
    assert month(word) == n


@pytest.mark.parametrize("word", ["jui", "ju", "ma", "foo", "", "monday", "kg"])
def test_unknown_or_ambiguous_words(word):
    assert month(word) is None


def test_no_word_means_two_months():
    assert CONFLICTS == set()


@pytest.mark.parametrize("s", ["31 Feb 2026", "29 Foo 2026", "Nov 2026", "29 Nov", "Nov 29 2026 extra", "12 kg", "29 Nov 2026 25:00", "1 2 Nov 2026", "Mayday 5 2026"])
def test_not_dates(s):
    assert iso(s) is None


def test_two_digit_year_with_name_is_flagged():
    p = parse("29-Nov-26")
    assert p.two_digit_year and p.named and p.orders == {}


def test_time_after_a_named_date():
    assert parse("Nov 29, 2026, 2:05 PM").time == "14:05:00"
    assert parse("29 Nov 2026 14:30").time == "14:30:00"


def test_column_of_names_is_certain_and_converts():
    cells = ["29 Nov 2026", "3 Dec 2026", "5 Jan 2027"]
    c = analyse("d", 0, cells)
    assert (c.kind, c.status, c.order) == ("date", "certain", "NAMED")
    cv = convert(c, cells)
    assert cv.values == ["2026-11-29", "2026-12-03", "2027-01-05"] and cv.used == "month names"


def test_names_do_not_settle_numeric_cells():
    c = analyse("d", 0, ["03/04/2026", "29 Nov 2026"])
    assert c.status == "ambiguous"
    cv = convert(c, ["03/04/2026", "29 Nov 2026"], assume_order="DMY")
    assert cv.values == ["2026-04-03", "2026-11-29"]


def test_names_with_decisive_numeric_cells():
    c = analyse("d", 0, ["29/11/2026", "3 Dec 2026"])
    assert (c.status, c.order) == ("certain", "DMY")
    assert convert(c, ["29/11/2026", "3 Dec 2026"]).values == ["2026-11-29", "2026-12-03"]


def test_named_two_digit_year_column_is_unsupported():
    assert analyse("d", 0, ["29-Nov-26", "3-Dec-26"]).status == "unsupported"


def test_assumed_order_is_not_reported_as_overridden_for_names():
    c = analyse("d", 0, ["29 Nov 2026"])
    assert convert(c, ["29 Nov 2026"], assume_order="MDY").overridden == ""

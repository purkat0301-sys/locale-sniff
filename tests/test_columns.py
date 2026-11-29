from locale_sniff.columns import analyse, convert


def a(cells, **kw):
    return analyse("c", 0, cells, **kw)


def test_decimal_comma_column():
    c = a(["1.234,56", "12,5", "1.000"])
    assert (c.kind, c.status, c.decimal) == ("number", "certain", ",")
    assert convert(c, ["1.234,56", "12,5", "1.000"]).values == ["1234.56", "12.5", "1000"]


def test_decimal_point_column():
    c = a(["1,234.56", "7.5"])
    assert (c.status, c.decimal) == ("certain", ".")


def test_ambiguous_column_is_not_guessed():
    cells = ["1,234", "2,500", "1,000"]
    c = a(cells)
    assert c.status == "ambiguous" and c.decimal == ""
    assert convert(c, cells).values == cells
    assert convert(c, cells).skipped_reason.startswith("ambiguous")


def test_assumption_resolves_ambiguity_both_ways():
    cells = ["1,234", "2,500"]
    assert convert(a(cells), cells, assume_decimal=",").values == ["1.234", "2.500"]
    assert convert(a(cells), cells, assume_decimal=".").values == ["1234", "2500"]


def test_evidence_beats_assumption():
    cells = ["1,5", "2,25"]
    cv = convert(a(cells), cells, assume_decimal=".")
    assert cv.values == ["1.5", "2.25"] and "ignored" in cv.overridden


def test_mixed_conventions_are_reported_and_left_alone():
    cells = ["1.5", "2,5", "3,25"]
    c = a(cells)
    assert c.status == "mixed" and c.votes == {".": 1, ",": 2}
    assert convert(c, cells, assume_decimal=".").values == cells


def test_whole_numbers_have_no_evidence_but_are_cleaned():
    cells = ["1 234", "5", "60 000"]
    c = a(cells)
    assert c.status == "no-evidence"
    assert convert(c, cells).values == ["1234", "5", "60000"]


def test_nulls_do_not_count_and_are_kept():
    cells = ["1,5", "", "n/a", "2,5", "-"]
    c = a(cells)
    assert c.n_filled == 2 and c.status == "certain"
    assert convert(c, cells).values == ["1.5", "", "n/a", "2.5", "-"]


def test_threshold_decides_number_or_text():
    cells = ["1,5"] * 8 + ["x", "y"]
    assert a(cells).kind == "text"
    assert a(cells, threshold=0.8).kind == "number"


def test_cells_that_do_not_fit_are_reported():
    cells = ["1,5"] * 19 + ["TBD"]
    c = a(cells)
    assert c.kind == "number" and c.exceptions == ["TBD"]
    cv = convert(c, cells)
    assert cv.failed == ["TBD"] and cv.values[-1] == "TBD"


def test_assumed_symbol_that_fits_nothing_leaves_cells():
    cells = ["12", "3,5"]
    cv = convert(a(cells), cells, assume_decimal=".")
    assert cv.overridden and cv.values == ["12", "3.5"]


def test_id_column_stays_text():
    c = a(["R-1001", "R-1002", "R-1003"])
    assert c.kind == "text"
    assert convert(c, ["R-1001"]).skipped_reason


def test_empty_column():
    assert a(["", "  ", "n/a"]).kind == "empty"


def test_date_day_first():
    cells = ["29/11/2026", "03/04/2026"]
    c = a(cells)
    assert (c.kind, c.status, c.order) == ("date", "certain", "DMY")
    assert convert(c, cells).values == ["2026-11-29", "2026-04-03"]


def test_date_month_first():
    c = a(["11/29/2026", "03/04/2026"])
    assert c.order == "MDY"


def test_date_ambiguous_not_guessed():
    cells = ["03/04/2026", "05/06/2026"]
    c = a(cells)
    assert c.status == "ambiguous"
    assert convert(c, cells).values == cells
    assert convert(c, cells, assume_order="DMY").values == ["2026-04-03", "2026-06-05"]
    assert convert(c, cells, assume_order="MDY").values == ["2026-03-04", "2026-05-06"]


def test_date_year_first_is_never_ambiguous():
    c = a(["2026-03-04", "2026-05-06"])
    assert (c.status, c.order) == ("certain", "YMD")


def test_assumed_order_cannot_override_year_first():
    cells = ["2026-03-04"]
    cv = convert(a(cells), cells, assume_order="MDY")
    assert cv.values == cells and "ignored" in cv.overridden


def test_date_mixed_orders():
    c = a(["29/11/2026", "11/29/2026"])
    assert c.status == "mixed"


def test_two_digit_years_unsupported():
    cells = ["29/11/26", "01/02/26"]
    c = a(cells)
    assert c.status == "unsupported"
    assert convert(c, cells, assume_order="DMY").values == cells


def test_datetime_kept():
    cells = ["29.11.2026 14:30", "03.12.2026 09:05"]
    assert convert(a(cells), cells).values == ["2026-11-29T14:30:00", "2026-12-03T09:05:00"]


def test_percent_is_noted():
    c = a(["5,5%", "10%"])
    assert any("% sign" in n for n in c.notes)


def test_conversion_is_idempotent():
    cells = ["1.234,56", "12,5", "0,5"]
    once = convert(a(cells), cells).values
    twice = convert(a(once), once).values
    assert once == twice

import json
from pathlib import Path

import pytest

from locale_sniff.cli import main

EX = Path(__file__).resolve().parents[1] / "examples"


def test_detect_text(capsys):
    assert main(["detect", str(EX / "de-export.csv")]) == 0
    out = capsys.readouterr().out
    assert "semicolon-separated" in out and "decimal ',', thousands '.'" in out and "day/month/year" in out


def test_detect_json(capsys):
    assert main(["detect", str(EX / "us-export.csv"), "--json"]) == 0
    d = json.loads(capsys.readouterr().out)
    cols = {c["name"]: c for c in d["columns"]}
    assert cols["total"]["decimal"] == "." and cols["date"]["date_order"] == "MDY" and cols["order"]["status"] == "no-evidence"


def test_detect_strict_exit_code(capsys):
    assert main(["detect", str(EX / "ambiguous.csv"), "--strict"]) == 1
    assert "AMBIGUOUS" in capsys.readouterr().out
    assert main(["detect", str(EX / "de-export.csv"), "--strict"]) == 0


def test_normalize_matches_committed_examples(tmp_path):
    for name in ("de-export", "us-export"):
        out = tmp_path / f"{name}.csv"
        assert main(["normalize", str(EX / f"{name}.csv"), "-o", str(out)]) == 0
        assert out.read_text() == (EX / f"{name}.normalized.csv").read_text()


def test_normalize_ambiguous_fails_but_still_writes(tmp_path, capsys):
    out = tmp_path / "o.csv"
    assert main(["normalize", str(EX / "ambiguous.csv"), "-o", str(out)]) == 1
    err = capsys.readouterr().err
    assert "skipped date: ambiguous" in err and "skipped amount: ambiguous" in err
    assert out.read_text() == (EX / "ambiguous.csv").read_text().replace("\r\n", "\n")
    assert main(["normalize", str(EX / "ambiguous.csv"), "-o", str(out), "--allow-skips"]) == 0


def test_normalize_with_assumptions(tmp_path):
    out = tmp_path / "o.csv"
    assert main(["normalize", str(EX / "ambiguous.csv"), "-o", str(out), "--decimal", ",", "--date-order", "DMY"]) == 0
    assert out.read_text() == (EX / "ambiguous.normalized.csv").read_text()


def test_column_filter_and_unknown_column(tmp_path, capsys):
    out = tmp_path / "o.csv"
    assert main(["normalize", str(EX / "de-export.csv"), "-o", str(out), "--column", "Betrag"]) == 0
    lines = out.read_text().splitlines()
    assert lines[1] == "R-1001;29.11.2026;1234.56;5,5%;3"
    assert main(["normalize", str(EX / "de-export.csv"), "-o", str(out), "--column", "Nope"]) == 2
    assert "no such column: Nope" in capsys.readouterr().err


def test_out_delimiter_and_bom(tmp_path):
    out = tmp_path / "o.csv"
    assert main(["normalize", str(EX / "de-export.csv"), "-o", str(out), "--out-delimiter", ",", "--bom"]) == 0
    raw = out.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbfRechnung,Datum") and b"R-1001,2026-11-29,1234.56,5.5,3" in raw


def test_cp1252_input(tmp_path, capsys):
    f = tmp_path / "x.csv"
    f.write_bytes("Stra\u00dfe;Preis\nAlt;1.234,50\nNeu;2,5\n".encode("cp1252"))
    assert main(["detect", str(f)]) == 0
    out = capsys.readouterr().out
    assert "cp1252" in out and "decimal ','" in out


def test_missing_file_message():
    with pytest.raises(SystemExit) as e:
        main(["detect", "/no/such/file.csv"])
    assert "/no/such/file.csv" in str(e.value)


def test_bad_explicit_encoding(tmp_path):
    f = tmp_path / "x.csv"
    f.write_bytes(b"a;b\n\xff;1\n")
    with pytest.raises(SystemExit) as e:
        main(["detect", str(f), "--encoding", "utf-8"])
    assert "cannot decode" in str(e.value)


def test_formula_like_cells_are_not_touched(tmp_path):
    f = tmp_path / "x.csv"
    f.write_text("a;b\n=1+1;1,5\n+SUM(A1);2,5\n")
    out = tmp_path / "o.csv"
    assert main(["normalize", str(f), "-o", str(out)]) == 0
    assert "=1+1" in out.read_text()


def test_version(capsys):
    with pytest.raises(SystemExit):
        main(["--version"])
    assert "locale-sniff 0.2.0" in capsys.readouterr().out


def test_month_names_example(tmp_path, capsys):
    assert main(["detect", str(EX / "month-names.csv")]) == 0
    out = capsys.readouterr().out
    assert "month names" in out and "day/month/year" in out
    o = tmp_path / "o.csv"
    assert main(["normalize", str(EX / "month-names.csv"), "-o", str(o)]) == 0
    assert o.read_text() == (EX / "month-names.normalized.csv").read_text()

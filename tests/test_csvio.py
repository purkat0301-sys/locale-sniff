import codecs

from locale_sniff.csvio import decode, read, sniff_delimiter


def test_semicolon_with_decimal_commas():
    assert sniff_delimiter("a;b;c\n1,5;2,5;3\n4,5;5,5;6\n") == ";"


def test_comma_with_quoted_decimal_commas():
    assert sniff_delimiter('a,b\n"1,5",2\n"3,5",4\n') == ","


def test_tab_and_pipe():
    assert sniff_delimiter("a\tb\n1\t2\n") == "\t"
    assert sniff_delimiter("a|b\n1|2\n") == "|"


def test_quoted_delimiters_inside_cells():
    assert sniff_delimiter('x;y\n"a,b,c";1\n"d,e,f";2\n') == ";"


def test_single_column_defaults_to_comma():
    assert sniff_delimiter("a\n1\n2\n") == ","


def test_utf8_bom():
    text, enc, _ = decode(codecs.BOM_UTF8 + "a;b\n1;2\n".encode(), None)
    assert enc == "utf-8-sig" and text.startswith("a;b")


def test_utf16():
    text, enc, _ = decode("a;b\n1;2\n".encode("utf-16"), None)
    assert enc == "utf-16" and text.startswith("a;b")


def test_cp1252_fallback_is_announced():
    text, enc, notes = decode("Stra\u00dfe;Preis\n".encode("cp1252"), None)
    assert enc == "cp1252" and "Stra\u00dfe" in text and notes


def test_explicit_encoding_wins():
    text, enc, notes = decode("\u00e9".encode("latin-1"), "latin-1")
    assert text == "\u00e9" and not notes


def test_read_pads_ragged_rows_and_says_so():
    t = read(b"a;b;c\n1;2\n3;4;5;6\n")
    assert t.rows == [["1", "2", ""], ["3", "4", "5"]] and any("different number" in n for n in t.notes)


def test_read_skips_blank_lines_and_handles_crlf():
    t = read(b"a,b\r\n1,2\r\n\r\n3,4\r\n")
    assert t.rows == [["1", "2"], ["3", "4"]]


def test_empty_file():
    t = read(b"")
    assert t.header == [] and t.notes

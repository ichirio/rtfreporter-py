"""Port of R tests/testthat/test-cell-format.R: fmt_right_align(),
fmt_count_paren(), fmt_value_paren() and the as_rtftables(cell_format=,
align_count_pct=) wiring.  Only the R cases Python did not test yet are here
(the rest are in test_format_count_pct.py / test_format_extra.py).  Inputs
and expected values are R's."""

import pytest

import rtfreporter as rr
from rtfreporter.format_count_pct import (
    _call_cell_format,
    _realign_count_pct,
    builtin_cell_format,
)

NBSP = "\u00a0"


def unbsp(x):
    return [v.replace(NBSP, " ") for v in x]


def _col(pages, j):
    return [r[j] for r in pages[0].rows]


# R: "fmt_count_paren copes with mixed tfrmt notations"
def test_count_paren_mixed_tfrmt_notations():
    out = unbsp(rr.fmt_count_paren(["2 ( 2.8%)", "70 (100%)", "3 (<1%)"]))
    assert len({len(v) for v in out}) == 1


# R: "fmt_count_paren reads a non-breaking space as a space (tfrmt zero cells)"
def test_count_paren_reads_nbsp_as_space():
    x = ["1 (1.2%)", "0" + NBSP, "11" + NBSP + "(3.6%)", "108 (35.3%)"]
    out = unbsp(rr.fmt_count_paren(x, bare=True))
    assert out == ["  1 ( 1.2%)", "  0        ", " 11 ( 3.6%)", "108 (35.3%)"]
    assert rr.fmt_count_paren(x)[1] == "0" + NBSP


# R: "fmt_count_paren reads padding of non-breaking and zero-width spaces"
def test_count_paren_reads_nbsp_and_zero_width_padding():
    zw = "\u200b"
    x = [NBSP + NBSP + "5" + NBSP + "(" + NBSP + "2.0%)", NBSP + "0" + zw, "12 (10.0%)"]
    out = unbsp(rr.fmt_count_paren(x, bare=True))
    assert out == [" 5 ( 2.0%)", " 0        ", "12 (10.0%)"]
    assert rr.fmt_count_paren([NBSP, "1 (1.0%)"], bare=True)[0] == NBSP


# R: "fmt_count_paren leaves non-count and bare-count cells unchanged"
def test_count_paren_leaves_non_count_cells():
    x = ["Mean (SD)", "n/a", "", "0", "75.2 (8.6)"]
    assert rr.fmt_count_paren(x) == x


# R: "as_rtftables(cell_format = fn) applies to data columns only"
def test_cell_format_fn_skips_first_column():
    df = {"lab": ["A", "B"], "x": ["1 (1.2%)", "3 (9.9%)"]}
    p = rr.as_rtftables(df, cell_format=rr.fmt_count_paren)
    assert _col(p, 0) == ["A", "B"]
    assert len({len(v) for v in _col(p, 1)}) == 1


# -- na = (#350) ---------------------------------------------------------------

# R: "na = '' keeps the previous behaviour: missing cells are empty"
def test_na_default_missing_cells_empty():
    assert unbsp(rr.fmt_count_paren(["1 (1.2%)", None, "108 (35.3%)"])) == \
        ["  1 ( 1.2%)", "", "108 (35.3%)"]
    assert unbsp(rr.fmt_right_align(["5", "120", None])) == ["  5", "120", ""]


# R: "fmt_count_paren right-justifies the na token in the count field"
def test_count_paren_na_token_in_count_field():
    out = unbsp(rr.fmt_count_paren(["1 (1.2%)", None, "108 (35.3%)"], na="-"))
    assert out == ["  1 ( 1.2%)", "  -        ", "108 (35.3%)"]
    assert out[1][2] == "-"


# R: "a two-character na token still ends on the ones digit"
def test_count_paren_two_char_na_token():
    out = unbsp(rr.fmt_count_paren(["1 (1.2%)", None, "108 (35.3%)"], na="NE"))
    assert out[1][1:3] == "NE"
    assert len({len(v) for v in out}) == 1


# R: "a na token wider than every count widens the count field"
def test_count_paren_wide_na_token_widens_field():
    out = unbsp(rr.fmt_count_paren(["1 (1.2%)", None, "9 (3.6%)"], na="N/A"))
    assert out == ["  1 (1.2%)", "N/A       ", "  9 (3.6%)"]


# R: "a cell that already holds the token is aligned like a missing one"
def test_count_paren_cell_holding_token():
    out = unbsp(rr.fmt_count_paren(["1 (1.2%)", "-", "108 (35.3%)"], na="-"))
    assert out[1] == "  -        "


# R: "text that is not missing is still returned unchanged and unpadded"
def test_count_paren_other_text_unchanged_with_na():
    out = rr.fmt_count_paren(["1 (1.2%)", "NE", "n/a", "75.2 (8.6)"], na="-")
    assert out[1:4] == ["NE", "n/a", "75.2 (8.6)"]


# R: "fmt_right_align right-justifies the na token with the rest"
def test_right_align_na_token():
    assert unbsp(rr.fmt_right_align(["5", "120", None], na="-")) == ["  5", "120", "  -"]


# R: "fmt_count_paren(bare = TRUE) takes na too"
def test_count_paren_bare_takes_na():
    out = unbsp(rr.fmt_count_paren(["1 (1.2%)", "0", None], na="-", bare=True))
    assert out == ["1 (1.2%)", "0       ", "-       "]


# R: "na must be a single string"
def test_na_must_be_single_string():
    with pytest.raises((TypeError, ValueError), match="single string"):
        rr.fmt_count_paren("1 (1.2%)", na=float("nan"))  # R NA
    with pytest.raises((TypeError, ValueError), match="single string"):
        rr.fmt_count_paren("1 (1.2%)", na=["-", "x"])
    with pytest.raises((TypeError, ValueError), match="single string"):
        rr.fmt_right_align("5", na=1)


# R: ".call_cell_format only passes na to functions that declare it"
def test_call_cell_format_passes_na_only_when_declared():
    seen = []

    def f_no(x):
        seen.append("no")
        return x

    def f_yes(x, na=""):
        seen.append(na)
        return x

    _call_cell_format(f_no, ["a"], "-")
    _call_cell_format(f_yes, ["a"], "-")
    assert seen == ["no", "-"]


# -- fmt_value_paren() -----------------------------------------------------------

# R: "fmt_value_paren aligns text values and pads bare cells"
def test_value_paren_aligns_and_pads_bare():
    out = unbsp(rr.fmt_value_paren(["86", "12 (14.0)", "1 (<1)", "n=3 (3.5)"]))
    assert out == [" 86       ", " 12 (14.0)", "  1   (<1)", "n=3  (3.5)"]


# R: "fmt_value_paren follows the original parenthesis spec" (#421)
def test_value_paren_original_spec():
    out = unbsp(rr.fmt_value_paren(["12 (100)", "6 (50.0)", "1 (8.3)", "0 (0.0)"]))
    assert out == ["12  (100)", " 6 (50.0)", " 1  (8.3)", " 0       "]
    assert {v.index(")") for v in out[:3]} == {8}
    assert not any("( " in v or " )" in v for v in out)
    assert {v.index(".") for v in out[1:3]} == {6}


# R: "fmt_value_paren keeps a parenthetical that is not all zeros"
def test_value_paren_keeps_non_zero_parenthetical():
    assert unbsp(rr.fmt_value_paren(["5 (12.5)", "0 (BLQ)", "0 (0.0)"])) == \
        ["5 (12.5)", "0  (BLQ)", "0       "]


# R: "fmt_value_paren right-justifies a parenthetical with no digits"
def test_value_paren_no_digit_parenthetical():
    assert unbsp(rr.fmt_value_paren(["5 (n/a)", "120 (ND)"])) == ["  5 (n/a)", "120  (ND)"]


# R: "fmt_value_paren leaves cells it cannot parse unchanged"
def test_value_paren_unparsed_cells_unchanged():
    x = ["12 (14.0)", "", "Mean (SD) by visit", "(100%)", "  "]
    assert unbsp(rr.fmt_value_paren(x))[1:] == x[1:]


# R: "fmt_value_paren lines the na token up with the values"
def test_value_paren_na_token():
    out = unbsp(rr.fmt_value_paren(["1 (1.2%)", None, "108 (35.3%)"], na="-"))
    assert out == ["  1  (1.2%)", "  -        ", "108 (35.3%)"]


# R: "fmt_value_paren copes with a column of bare values only"
def test_value_paren_bare_values_only():
    assert unbsp(rr.fmt_value_paren(["5", "120", "7", ""])) == ["  5", "120", "  7", ""]


# R: "fmt_value_paren prints 100% without decimals" (#447)
def test_value_paren_100_without_decimals():
    assert unbsp(rr.fmt_value_paren(["12 (100.0)", "6 (50.0)", "1 (8.3)"])) == \
        ["12  (100)", " 6 (50.0)", " 1  (8.3)"]
    assert unbsp(rr.fmt_value_paren(["12 (100.0%)", "6 (50.0%)"])) == \
        ["12  (100%)", " 6 (50.0%)"]
    assert unbsp(rr.fmt_value_paren(["12 (100)", "13 (105.0)"])) == ["12 (100)", "13 (105)"]


# R: "fmt_value_paren leaves a non-numeric parenthetical alone"
def test_value_paren_non_numeric_parenthetical():
    assert unbsp(rr.fmt_value_paren(["12 (<100.0)", "6 (50.0)", "5 (BLQ)"])) == \
        ["12 (<100.0)", " 6   (50.0)", " 5    (BLQ)"]


# R: "fmt_value_paren agrees with realign_count_pct on the 100 branch"
def test_value_paren_agrees_with_realign_on_100():
    x = ["12 (100.0)", "6 (50.0)"]
    assert [v.strip() for v in unbsp(rr.fmt_value_paren(x))] == \
        [v.strip() for v in unbsp(_realign_count_pct(x))]


# R: "fmt_value_paren() rounds a parenthetical of 100 or more by the package's
# rule (#765)"
def test_value_paren_rounds_by_package_rule():
    old = rr.rtfreporter_options(rounding="sas")
    try:
        assert rr.fmt_value_paren(["1.5 (100.5)", "2 (102.5)"], nbsp=" ") == \
            ["1.5 (101)", "  2 (103)"]
        assert rr.fmt_value_paren(["1.5 (100.5)", "2 (102.5)"], nbsp=" ", rounding="r") == \
            ["1.5 (100)", "  2 (102)"]
        rr.rtfreporter_options(rounding="r")
        assert rr.fmt_value_paren("3 (100.5%)", nbsp=" ") == ["3 (100%)"]
        assert rr.fmt_value_paren("3 (100.5%)", nbsp=" ", rounding="sas") == ["3 (101%)"]
    finally:
        rr.rtfreporter_options(**old)
    with pytest.raises(ValueError, match="`rounding` must be"):
        rr.fmt_value_paren("3 (100.5)", rounding="x")


# -- naming a built-in -------------------------------------------------------------

# R: "cell_format accepts a built-in's name, with or without the prefix"
def test_cell_format_builtin_name():
    assert builtin_cell_format("value_paren") is rr.fmt_value_paren
    assert builtin_cell_format("fmt_value_paren") is rr.fmt_value_paren
    assert builtin_cell_format("count_pct") is _realign_count_pct
    df = {"lab": ["A", "B"], "x": ["86", "12 (14.0)"]}
    assert _col(rr.as_rtftables(df, cell_format="value_paren"), 1) == \
        _col(rr.as_rtftables(df, cell_format=rr.fmt_value_paren), 1)


# R: "a list of cell formats may name built-ins"
def test_cell_format_list_names_builtins():
    df = {"a": ["1 (1.2%)", "0"], "b": ["5", "120"]}
    p = rr.as_rtftables(df, cell_format=[None, "right_align"])
    assert _col(p, 0) == ["1 (1.2%)", "0"]
    assert unbsp(_col(p, 1)) == ["  5", "120"]


# R: "an unknown built-in name errors and lists the built-ins"
def test_cell_format_unknown_name_errors():
    df = {"lab": ["A"], "x": ["1 (1.2%)"]}
    with pytest.raises(ValueError, match="not a built-in cell format"):
        rr.as_rtftables(df, cell_format="nope")
    with pytest.raises(ValueError, match="value_paren"):
        rr.as_rtftables(df, cell_format="nope")
    with pytest.raises(ValueError, match="not a built-in cell format"):
        rr.as_rtftables(df, cell_format=[None, "nope"])
    with pytest.raises(TypeError, match="must be a function"):
        rr.as_rtftables(df, cell_format=True)


# R: "align_count_pct takes a name or a function as well as TRUE"
def test_align_count_pct_name_or_function():
    df = {"lab": ["A", "B"], "x": ["86", "12 (14.0)"]}
    assert _col(rr.as_rtftables(df, align_count_pct="value_paren"), 1) == \
        _col(rr.as_rtftables(df, cell_format=rr.fmt_value_paren), 1)
    assert _col(rr.as_rtftables(df, align_count_pct=rr.fmt_right_align), 1) == \
        _col(rr.as_rtftables(df, cell_format=rr.fmt_right_align), 1)


# R: "align_count_pct = TRUE / FALSE keep their old meaning"
def test_align_count_pct_true_false():
    df = {"lab": ["A", "B"], "x": ["5 (5.0)", "12 (100.0)"]}
    assert _col(rr.as_rtftables(df, align_count_pct=True), 1) == _realign_count_pct(df["x"])
    assert _col(rr.as_rtftables(df, align_count_pct=False), 1) == df["x"]


# R: "align_count_pct rejects what is neither a switch nor a format"
def test_align_count_pct_rejects_other():
    df = {"lab": ["A"], "x": ["1 (1.2%)"]}
    with pytest.raises(TypeError, match="align_count_pct"):
        rr.as_rtftables(df, align_count_pct=3)
    with pytest.raises(ValueError, match="not a built-in cell format"):
        rr.as_rtftables(df, align_count_pct="nope")

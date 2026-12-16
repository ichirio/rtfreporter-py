"""R tests/testthat/test-tm-gaps-g1.R, the number-format blocks (FT-FM3000 ..
FT-FM3018), ported (P5d batch a).  The ARD blocks of the file are out of
scope for 0.8.x.  Messages are R's in Python's terms: ``round_num(digits=)``
for R's ``round_num(digits = )``, a Python type name (``str``, ``bool``) for
R's class (``character``, ``logical``); R's NA is ``nan`` / ``None`` here.
"""

import math

import pandas as pd
import pytest

import rtfreporter as rr
from rtfreporter.format_count_pct import _realign_count_pct

NB = " "


def _unbsp(x):
    if isinstance(x, str):
        return x.replace(NB, " ")
    return [v.replace(NB, " ") for v in x]


def _col(page, name):
    j = page.column_names.index(name)
    return [r[j] for r in page.rows]


NA_MSG = ('`na` must be a single string -- the text printed for a missing value '
          '(e.g. "-" or "NA").  "" (the default) leaves the cell empty.')


# FT-FM3000 [FR-FM105]
def test_ft_fm3000_round_num_takes_integers_and_keeps_the_length():
    assert rr.round_num([1, 2, 3], 1) == [1, 2, 3]
    assert len(rr.round_num([1, 2, 3], 1)) == 3
    out = rr.round_num([1.5, None, math.inf], 1)
    assert out[0] == 1.5 and out[1] is None and out[2] == math.inf
    assert rr.round_num([None, math.inf], 1, rounding="sas") == [None, math.inf]
    assert rr.round_num([None, math.inf], 1, rounding="r") == [None, math.inf]
    assert rr.round_num([None, -math.inf], 0, rounding="sas") == [None, -math.inf]
    assert rr.round_num([], 1) == []


# FT-FM3001 [FR-FM111] (covered row: tests/test_num_format_rules.py; the
# missing, length-2 and empty digits added here)
@pytest.mark.parametrize("digits", [float("nan"), [1, 2], "1", -1, True, None, []])
def test_ft_fm3001_round_num_digits_not_one_non_negative_integer(digits):
    with pytest.raises(ValueError) as e:
        rr.round_num(1, digits=digits)
    assert str(e.value) == "`round_num(digits=)` must be a single non-negative integer."


# FT-FM3002 [FR-FM112] (factor / POSIXct are R classes)
def test_ft_fm3002_round_num_non_numeric_names_the_class():
    with pytest.raises(TypeError) as e:
        rr.round_num("1")
    assert str(e.value) == "`round_num()` rounds numeric input; got str."
    with pytest.raises(TypeError) as e:
        rr.round_num(True)
    assert str(e.value) == "`round_num()` rounds numeric input; got bool."


# FT-FM3003 [FR-FM180]
def test_ft_fm3003_a_length_1_count_is_recycled():
    out = rr.fmt_count_pct(2, [0.10, 0.50, 0.95])
    assert len(out) == 3
    assert _unbsp(out) == ["  2 (10.0)", "  2 (50.0)", "  2 (95.0)"]
    assert _unbsp(rr.fmt_count_pct([1, 22, 333], 0.5)) == [
        "  1 (50.0)", " 22 (50.0)", "333 (50.0)"]


# FT-FM3004 [FR-FM181] (covered row: R's own cases added here)
def test_ft_fm3004_pct_is_a_fraction_and_a_length_1_pct_is_recycled():
    assert _unbsp(rr.fmt_count_pct([1, 2, 3], 0.5)) == [
        "  1 (50.0)", "  2 (50.0)", "  3 (50.0)"]
    assert _unbsp(rr.fmt_count_pct([5, 14], [0.053, 0.5])) == ["  5  (5.3)", " 14 (50.0)"]
    assert _unbsp(rr.fmt_count_pct([30, 1], [1, 0])) == [" 30  (100)", "  1  (0.0)"]


# FT-FM3005 [FR-FM182] (covered row: the explicit units added here)
def test_ft_fm3005_default_pct_unit_is_fraction():
    assert _unbsp(rr.fmt_count_pct(1, 0.5)) == ["  1 (50.0)"]
    assert _unbsp(rr.fmt_count_pct(1, 0.5, pct_unit="fraction")) == ["  1 (50.0)"]
    assert _unbsp(rr.fmt_count_pct(1, 50, pct_unit="percent")) == ["  1 (50.0)"]


# FT-FM3006 [FR-FM185] (covered row: a custom nbsp added here)
def test_ft_fm3006_nbsp_replaces_the_padding():
    assert rr.fmt_count_pct(5, 0.5) == [f"{NB}{NB}5{NB}(50.0)"]
    assert " " not in rr.fmt_count_pct(5, 0.5)[0]
    assert rr.fmt_count_pct(5, 0.5, nbsp=" ") == ["  5 (50.0)"]
    assert rr.fmt_count_pct(5, 0.5, nbsp=".") == ["..5.(50.0)"]


# FT-FM3007 [FR-FM189]
def test_ft_fm3007_an_infinite_count_prints_as_such():
    assert _unbsp(rr.fmt_count_pct(-math.inf, 0.5, na="-")) == ["-Inf      "]
    assert _unbsp(rr.fmt_count_pct(math.inf, 0.5, na="-")) == ["Inf       "]
    assert _unbsp(rr.fmt_count_pct([-math.inf, None], 0.5, na="-")) == [
        "-Inf      ", "  -       "]


# FT-FM3008 [FR-FM200] (covered row: R's own data added here)
def test_ft_fm3008_count_pct_alignment_gives_one_width():
    df = pd.DataFrame({"lab": ["a", "b", "c"], "a": ["5 (5.0)", "14 (50.0)", "30 (100.0)"]})
    page = rr.as_rtftables(df, align_count_pct=True)[0]
    a = _col(page, "a")
    assert _unbsp(a) == ["  5  (5.0)", " 14 (50.0)", " 30  (100)"]
    assert [len(v) for v in a] == [10, 10, 10]
    # the row-label column is not touched
    assert _col(page, "lab") == ["a", "b", "c"]


# FT-FM3009 [FR-FM202]
def test_ft_fm3009_cell_forms_and_surrounding_whitespace():
    df = pd.DataFrame({"lab": ["a", "b", "c", "d"],
                       "a": [" 12 (100.0) ", "12 (100.0)", "0 (0.0)", "  7 ( 5.5)  "]})
    out = _unbsp(_col(rr.as_rtftables(df, align_count_pct=True)[0], "a"))
    assert out[:3] == [" 12  (100)", " 12  (100)", "  0       "]
    assert out[0] == out[1]
    # a cell with white space inside the parentheses is not of the form: left as is
    assert out[3] == "  7 ( 5.5)  "


# FT-FM3010 [FR-FM205] (covered row: R's own data added here)
def test_ft_fm3010_count_pct_alignment_pads_with_nbsp():
    df = pd.DataFrame({"lab": ["a", "b"], "a": ["5 (5.0)", "14 (50.0)"]})
    out = _col(rr.as_rtftables(df, align_count_pct=True)[0], "a")
    assert out == [f"{NB}{NB}5{NB}{NB}(5.0)", f"{NB}14{NB}(50.0)"]
    assert not any(" " in v for v in out)


# FT-FM3011 [FR-FM207]
def test_ft_fm3011_count_pct_alignment_right_justifies_the_na_token():
    x = ["5 (33.3)", "-", "12 (100.0)", None]
    out = _unbsp(_realign_count_pct(x, na="-"))
    assert out == ["  5 (33.3)", "  -       ", " 12  (100)", "  -       "]
    df = pd.DataFrame({"lab": ["a", "b", "c", "d"], "a": x})
    got = _col(rr.as_rtftables(df, align_count_pct=True, na="-")[0], "a")
    assert _unbsp(got) == out


# FT-FM3012 [FR-FM218] (covered row: the custom nbsp added here)
def test_ft_fm3012_fmt_count_paren_nbsp():
    x = ["1 (1.2%)", "11 (3.6%)"]
    plain = rr.fmt_count_paren(x, nbsp=" ")
    assert plain == [" 1 (1.2%)", "11 (3.6%)"]
    d = rr.fmt_count_paren(x)
    assert NB in d[0] and " " not in d[0]
    assert d == [v.replace(" ", NB) for v in plain]
    assert rr.fmt_count_paren(x, nbsp=".") == [".1.(1.2%)", "11.(3.6%)"]


# FT-FM3013 [FR-FM241]
def test_ft_fm3013_an_empty_or_whitespace_only_cell_is_left_as_it_is():
    assert rr.fmt_right_align(["5", "      ", "12"], nbsp=" ") == [" 5", "      ", "12"]
    d = rr.fmt_right_align(["5", "      ", "12"])
    assert _unbsp(d) == [" 5", "      ", "12"]
    assert d[0] == f"{NB}5"
    assert rr.fmt_right_align(["5", "", "12"], nbsp=" ") == [" 5", "", "12"]


# FT-FM3014 [FR-FM244] (covered row: the custom padding added here)
def test_ft_fm3014_fmt_right_align_padding():
    assert rr.fmt_right_align(["5", "120"]) == [f"{NB}{NB}5", "120"]
    assert rr.fmt_right_align(["5", "120"], nbsp=" ") == ["  5", "120"]
    assert rr.fmt_right_align(["5", "120"], nbsp="_") == ["__5", "120"]


# FT-FM3015 [FR-FM247]
@pytest.mark.parametrize("na", [float("nan"), ["-", "x"], 1, []])
def test_ft_fm3015_fmt_right_align_bad_na(na):
    with pytest.raises(TypeError) as e:
        rr.fmt_right_align(["5"], na=na)
    assert str(e.value) == NA_MSG


def test_ft_fm3015_fmt_right_align_na_none_is_empty():
    assert rr.fmt_right_align(["5", None], na=None, nbsp=" ") == ["5", ""]


# FT-FM3016 [FR-FM251]
def test_ft_fm3016_sas_rounding_absorbs_only_the_representation_error():
    assert rr.round_num(2.675, 2, rounding="sas") == 2.68
    assert rr.round_num(1.00499999, 2, rounding="sas") == 1
    assert rr.round_num(123456789.125, 0, rounding="sas") == 123456789
    assert rr.round_num(1e15, 0, rounding="sas") == 1e15
    assert f"{rr.round_num(1e15, 0, rounding='sas'):.0f}" == "1000000000000000"
    assert rr.fmt_round([2.675, 1.00499999], 2, rounding="sas") == ["2.68", "1.00"]
    assert rr.fmt_signif(2.675, 3, rounding="sas") == "2.68"
    assert rr.fmt_signif(1.00499999, 3, rounding="sas") == "1.00"
    assert rr.fmt_signif(123456789.125, 9, rounding="sas") == "123456789"
    assert rr.fmt_signif(1e15, 3, rounding="sas") == "1000000000000000"
    df = pd.DataFrame({"v": [2.675, 1.00499999]})
    assert list(rr.fmt_numeric(df, "v", digits=2, rounding="sas")["v"]) == ["2.68", "1.00"]
    assert list(rr.fmt_numeric(df, "v", signif=3, rounding="sas")["v"]) == ["2.68", "1.00"]
    big = pd.DataFrame({"v": [123456789.125, 1e15]})
    assert list(rr.fmt_numeric(big, "v", digits=0, rounding="sas")["v"]) == [
        "123456789", "1000000000000000"]
    assert rr.fmt_count_pct(1, 0.0100499999, nbsp=" ", rounding="sas") == ["  1  (1.0)"]
    assert rr.fmt_count_pct(1, 6.249999, pct_unit="percent", nbsp=" ",
                            rounding="sas") == ["  1  (6.2)"]
    assert rr.fmt_count_pct(1, 6.25, pct_unit="percent", nbsp=" ",
                            rounding="sas") == ["  1  (6.3)"]
    assert rr.fmt_count_pct(1, 0.0625, nbsp=" ", rounding="sas") == ["  1  (6.3)"]
    assert rr.fmt_value_paren("12 (100.4999999)", nbsp=" ", rounding="sas") == ["12 (100)"]
    assert rr.fmt_value_paren("12 (100.5)", nbsp=" ", rounding="sas") == ["12 (101)"]


# FT-FM3017 [FR-FM252]
def test_ft_fm3017_string_or_logical_digits_stop_in_each_function():
    def msg(call):
        with pytest.raises(ValueError) as e:
            call()
        return str(e.value)

    dg = "`round_num(digits=)` must be a single non-negative integer."
    nd = "`fmt_numeric(digits=)` must be a single non-negative integer."
    ns = "`fmt_numeric(signif=)` must be a single positive integer."
    for bad in ("2", True):
        assert msg(lambda: rr.round_num(1, digits=bad)) == dg
        assert msg(lambda: rr.fmt_round(1, digits=bad)) == (
            "`fmt_round(digits=)` must be a single non-negative integer.")
        assert msg(lambda: rr.fmt_signif(1, digits=bad)) == (
            "`fmt_signif(digits=)` must be a single positive integer.")
        df = pd.DataFrame({"v": [1.25, 2.35]})
        assert msg(lambda: rr.fmt_numeric(df, "v", digits=bad)) == nd
        assert msg(lambda: rr.fmt_numeric(df, "v", signif=bad)) == ns
    d2 = pd.DataFrame({"g": ["Mean", "SD"], "v": [1.25, 2.35]})

    def rule(r):
        return rr.fmt_numeric(d2, "v", by="g", formats={"Mean": r, "SD": r})

    for bad in ("2", True):
        assert msg(lambda: rule({"digits": bad})) == nd
        assert msg(lambda: rule({"signif": bad})) == ns
    # the numbers still work
    assert list(rule({"digits": 1})["v"]) == ["1.2", "2.4"]


# FT-FM3018 [FR-FM253]
@pytest.mark.parametrize("bad", [float("nan"), 1, ["a", "b"], []])
def test_ft_fm3018_na_is_one_string(bad):
    x = [1, None]
    for call in (lambda: rr.fmt_round(x, 1, na=bad),
                 lambda: rr.fmt_signif(x, 3, na=bad),
                 lambda: rr.fmt_numeric(pd.DataFrame({"v": x}), "v", digits=1, na=bad)):
        with pytest.raises(TypeError) as e:
            call()
        assert str(e.value) == NA_MSG


def test_ft_fm3018_na_none_is_empty_and_a_string_is_printed():
    x = [1, None]
    assert rr.fmt_round(x, 1, na=None) == ["1.0", ""]
    assert rr.fmt_signif(x, 3, na=None) == ["1.00", ""]
    assert list(rr.fmt_numeric(pd.DataFrame({"v": x}), "v", digits=1, na=None)["v"]) == [
        "1.0", ""]
    assert list(rr.fmt_numeric(pd.DataFrame({"v": x}), "v", digits=1, na="-")["v"]) == [
        "1.0", "-"]

"""R tests/testthat/test-validation-fm.R, ported (P5d batch d).

The format area's leaf requirements.  R's ``data.frame`` is a dict of
columns here; positions are 0-based.
"""

import warnings

import pytest

import rtfreporter as rr
from rtfreporter.format_count_pct import _realign_count_pct

NBSP = " "
# R's message names base::round(); Python's names round() (see the report)
ROUNDING_MSG = ('`rounding` must be "r" (half to even, as round() does) or "sas" '
                "(half away from zero, as SAS ROUND() does).")
NA_MSG = ('`na` must be a single string -- the text printed for a missing value '
          '(e.g. "-" or "NA").  "" (the default) leaves the cell empty.')
ERR = (TypeError, ValueError)


def _raises(msg, fn, *args, **kw):
    with pytest.raises(ERR) as e:
        fn(*args, **kw)
    assert str(e.value) == msg


# R: FT-FM087 [FR-FM128 FR-FM174 FR-FM196]
def test_rounding_other_than_r_or_sas_refused_and_unknown_pct_unit():
    d = {"b": [1.234, 5.678]}
    _raises(ROUNDING_MSG, rr.fmt_round, 1.5, rounding="x")
    _raises(ROUNDING_MSG, rr.fmt_numeric, d, cols="b", digits=1, rounding="x")
    _raises(ROUNDING_MSG, rr.fmt_count_pct, 1, 0.5, rounding="x")
    with pytest.raises(ValueError, match="should be one of"):
        rr.fmt_count_pct(1, 0.5, pct_unit="x")


# R: FT-FM088 [FR-FM147]
def test_fmt_signif_refuses_unknown_small():
    with pytest.raises(ValueError, match="should be one of"):
        rr.fmt_signif(0.5, small="x")


# R: FT-FM089 [FR-FM168 FR-FM172 FR-FM173]
def test_fmt_numeric_refuses_several_by_missing_column_bad_digits():
    d = {"a": ["x", "y"], "b": [1.234, 5.678], "c": ["g", "h"]}
    fm = {"x": {"digits": 1}, "y": {"digits": 2}}
    _raises("`fmt_numeric(by = )` must name a single column.",
            rr.fmt_numeric, d, cols="b", by=["a", "c"], formats=fm)
    _raises("`fmt_numeric(cols)` column 'zz' not found in the table.",
            rr.fmt_numeric, d, cols="zz")
    _raises("`fmt_numeric(cols)` index 8 out of range (0..2).", rr.fmt_numeric, d, cols=8)
    _raises("`fmt_numeric(by)` column 'zz' not found in the table.",
            rr.fmt_numeric, d, cols="b", by="zz", formats=fm)
    _raises("`fmt_numeric(by)` index 8 out of range (0..2).",
            rr.fmt_numeric, d, cols="b", by=8, formats=fm)
    for v in (-1, [1, 2], "a", 1.5):
        _raises("`fmt_numeric(digits = )` must be a single non-negative integer.",
                rr.fmt_numeric, d, cols="b", digits=v)
        _raises("`fmt_numeric(signif = )` must be a single positive integer.",
                rr.fmt_numeric, d, cols="b", signif=v)
    # a rule's own digits / signif is checked the same way
    _raises("`fmt_numeric(digits = )` must be a single non-negative integer.",
            rr.fmt_numeric, d, cols="b", by="a",
            formats={"x": {"digits": -1}, "y": {"digits": 1}})
    _raises("`fmt_numeric(signif = )` must be a single positive integer.",
            rr.fmt_numeric, d, cols="b", by="a",
            formats={"x": {"signif": "a"}, "y": {"digits": 1}})
    _raises("`fmt_numeric(digits = )` must be a single non-negative integer.",
            rr.fmt_numeric, d, cols="b", by="a",
            formats={"x": {"digits": 0.5}, "y": {"digits": 1}})
    # a whole number given as a float is fine
    assert rr.fmt_numeric(d, cols="b", digits=1.0)["b"] == ["1.2", "5.7"]


# R: FT-FM098 [FR-FM127 FR-FM146]
def test_fmt_round_and_fmt_signif_refuse_fractional_digits():
    _raises("`fmt_round(digits = )` must be a single non-negative integer.",
            rr.fmt_round, 1.234, digits=1.5)
    _raises("`fmt_signif(digits = )` must be a single positive integer.",
            rr.fmt_signif, 1.234, digits=2.5)
    assert rr.fmt_round(1.234, digits=1) == "1.2"


# R: FT-FM090 [FR-FM195 FR-FM211 FR-FM239]
def test_na_not_one_string_refused():
    # (R's na = NA has no Python value)
    _raises(NA_MSG, rr.fmt_count_pct, 1, 0.5, na=["a", "b"])
    _raises(NA_MSG, _realign_count_pct, "1 (5.0)", na=1)
    _raises(NA_MSG, rr.fmt_value_paren, "1 (2)", na=["a", "b"])


# R: FT-FM091 [FR-FM115 FR-FM136 FR-FM133]
def test_default_digits_and_recomputed_decade():
    assert rr.fmt_round(1.23456) == "1.23"
    assert rr.fmt_round(1.23456) == rr.fmt_round(1.23456, digits=2)
    assert rr.fmt_signif(123.456) == "123"
    assert rr.fmt_signif(0.0123456) == rr.fmt_signif(0.0123456, digits=3)
    assert rr.fmt_signif(0.99996, 4) == "1.000"


# R: FT-FM092 [FR-FM160]
def test_fmt_numeric_small_default_and_rules_without_small():
    d = {"b": [0.000123, 12.3]}
    assert rr.fmt_numeric(d, cols="b", signif=2)["b"] == [
        rr.fmt_signif(0.000123, 2), rr.fmt_signif(12.3, 2)]
    assert rr.fmt_numeric(d, cols="b", signif=2, small="fixed")["b"] == [
        rr.fmt_signif(0.000123, 2, small="fixed"), rr.fmt_signif(12.3, 2, small="fixed")]
    # a rule with no small of its own takes the call's
    r = {"g": ["x", "y"], "b": [0.000123, 0.000123]}
    out = rr.fmt_numeric(r, cols="b", by="g",
                         formats={"x": {"signif": 2}, "y": {"signif": 2}}, small="fixed")
    assert out["b"] == [rr.fmt_signif(0.000123, 2, small="fixed")] * 2


# R: FT-FM094 [FR-FM237 FR-FM243]
def test_padding_non_breaking_by_default_every_space_replaced():
    x = ["1.2 (3.4)", "10.25 (3.4)"]
    assert all(NBSP in s for s in rr.fmt_value_paren(x))
    plain = rr.fmt_value_paren(x, nbsp=" ")
    assert not any(NBSP in s for s in plain)
    assert [s.replace(NBSP, " ") for s in rr.fmt_value_paren(x)] == plain
    # fmt_right_align: a number is text, and the space inside a padded cell goes too
    assert [s.replace(NBSP, "_") for s in rr.fmt_right_align([1, 100])] == ["__1", "100"]
    assert [s.replace(NBSP, "_") for s in rr.fmt_right_align(["a b", "long text"])] == [
        "______a_b", "long_text"]


# R: FT-FM095 [FR-FM104 FR-FM113]
def test_round_num_roundings_agree_away_from_half_fractional_digits_cut():
    x = [1.234, 5.6789, -3.14159, 100.001]
    assert rr.round_num(x, 2, rounding="r") == rr.round_num(x, 2, rounding="sas")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert rr.round_num(1.2345, 1.9) == rr.round_num(1.2345, 1)


# R: FT-FM096 [FR-FM123 FR-FM163 FR-FM191]
def test_na_text_inf_and_zero_length():
    assert rr.fmt_round([1.234, None], na="-") == ["1.23", "-"]
    out = rr.fmt_numeric({"b": [float("inf"), float("-inf"), 1.5]}, cols="b", digits=1)
    assert out["b"] == ["Inf", "-Inf", "1.5"]
    assert rr.fmt_count_pct([], []) == []


# R: FT-FM097 [FR-FM215 FR-FM235]
def test_paren_formats_empty_numbers_as_text_nested_parentheses():
    assert rr.fmt_count_paren([]) == []
    assert rr.fmt_count_paren([12, 3]) == rr.fmt_count_paren(["12", "3"])
    assert rr.fmt_value_paren([]) == []
    assert rr.fmt_value_paren("1.2 (3.4 (5))") == ["1.2 (3.4 (5))"]


# R: FT-FM099 [FR-FM248]
# completes tests/test_r_formals_gaps_49.py::test_fmt_value_paren_rounding
def test_fmt_value_paren_rounding_none_follows_option():
    old = rr.rtfreporter_options(rounding="sas")
    try:
        assert rr.fmt_value_paren("1 (100.5)", nbsp=" ") == ["1 (101)"]
        rr.rtfreporter_options(rounding="r")
        assert rr.fmt_value_paren("1 (100.5)", nbsp=" ") == ["1 (100)"]
    finally:
        rr.rtfreporter_options(**old)

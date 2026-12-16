"""Port of R tests/testthat/test-decimal-split-width.R (#304): padding,
floor and cap for the two halves of a decimal-split column.  R's
.decimal_split_ratio() is rtfreporter.decimal_split.split_ratio() here."""

import math
import re

import pytest

import rtfreporter as rr
from rtfreporter.decimal_split import split_ratio as ratio
from rtfreporter.render import render_rtftable


def split_at(**kw):
    """The split point inside a single 1200-twip data column, from its left edge."""
    tbl = rr.set_decimal_split(
        rr.rtftable({"P": ["a", "b"], "V": ["0.0000", "0.0125"]}, border="none",
                    column_widths_twips=[1200, 1200]), cols=1, **kw)
    hit = next(r for r in render_rtftable(tbl, 13680) if ".0000" in r)
    return int(re.findall(r"cellx([0-9]+)", hit)[1]) - 1200


# R: "a short column holds the 4 : 6 baseline"
def test_baseline():
    for wl, wr in [(1, 5), (2, 3), (3, 5), (2, 5)]:
        assert ratio(wl, wr) == pytest.approx(0.4)


# R: "a longer half scales from its own measurement"
def test_longer_half_scales():
    assert ratio(4, 5) == pytest.approx(5 / 11)
    assert ratio(4, 3) == pytest.approx(5 / 11)
    assert ratio(5, 2) == pytest.approx(0.5)


# R: "the floor is applied after the padding, per half"
def test_floor_after_padding():
    assert ratio(1, 9) == pytest.approx(4 / 14)
    assert ratio(9, 1) == pytest.approx(10 / 16)


# R: "past max_chars the raw measured ratio is used"
def test_past_cap_raw_ratio():
    assert ratio(3, 8) == pytest.approx(3 / 11)
    assert ratio(6, 5) == pytest.approx(6 / 11)
    assert ratio(4, 7) == pytest.approx(4 / 11)


# R: "the cap boundary is exclusive -- 10 keeps the allowance"
def test_cap_boundary_exclusive():
    assert ratio(4, 6) == pytest.approx(5 / 12)
    assert ratio(4, 7) == pytest.approx(4 / 11)


# R: "max_chars = Inf never drops the allowance"
def test_inf_cap():
    assert ratio(3, 8, max_chars=math.inf) == pytest.approx(4 / 13)


# R: "the cap allows an extreme ratio when the content demands it"
def test_extreme_ratio():
    assert ratio(1, 12) == pytest.approx(1 / 13)
    assert ratio(12, 1) == pytest.approx(12 / 13)


# R: "pad, floor and cap are configurable"
def test_configurable():
    assert ratio(1, 5, pad_chars=(0, 0), min_chars=(0, 0)) == pytest.approx(1 / 6)
    assert ratio(1, 5, pad_chars=(1, 0), min_chars=(0, 0)) == pytest.approx(2 / 7)
    assert ratio(1, 5, pad_chars=(0, 0), min_chars=(4, 4)) == pytest.approx(4 / 9)
    assert ratio(1, 5, max_chars=5) == pytest.approx(1 / 6)


# R: "the ratio stays inside (0, 1)"
def test_ratio_inside_unit_interval():
    for wl in range(1, 15):
        for wr in range(1, 15):
            assert 0 < ratio(wl, wr) < 1


# R: "the default widens the integer half of a `0.0000` column"
def test_default_split_point():
    assert split_at() == 480


# R: "pad and floor of zero restore the pre-#304 split point"
def test_zero_pad_and_floor_split_point():
    assert split_at(pad_chars=(0, 0), min_chars=(0, 0)) == 200


# R: "an explicit ratio still overrides the rule"
def test_explicit_ratio_split_point():
    assert split_at(ratio=0.25) == 300


# R: "the settings are carried on the table"
def test_settings_carried():
    ds = rr.set_decimal_split(rr.rtftable({"P": ["a"], "V": ["1.5"]}), cols=1).decimal_split
    assert list(ds["pad_chars"]) == [1, 1]
    assert list(ds["min_chars"]) == [4, 6]
    assert ds["max_chars"] == 10


# R: "they survive paginate_cols()"
def test_settings_survive_paginate_cols():
    tbl = rr.rtftable({"P": ["a"], "Q": ["b"], "V1": ["1.5"], "V2": ["2.5"]},
                      column_widths_twips=[1000, 1000, 1000, 1000])
    tbl = rr.set_decimal_split(tbl, cols=[2, 3], pad_chars=(1, 2), max_chars=20)
    pages = rr.paginate_cols(tbl, at=3, keep=[0, 1])
    assert list(pages[0].decimal_split["pad_chars"]) == [1, 2]
    assert pages[1].decimal_split["max_chars"] == 20


# R: "the arguments are validated"
def test_arguments_validated():
    t = rr.rtftable({"P": ["a"], "V": ["1.5"]})
    for kw in [{"pad_chars": 1}, {"pad_chars": (-1, 2)}, {"min_chars": "x"}]:
        with pytest.raises(ValueError, match="two non-negative numbers"):
            rr.set_decimal_split(t, cols=1, **kw)
    for kw in [{"max_chars": 0}, {"max_chars": (1, 2)}]:
        with pytest.raises(ValueError, match="single positive number"):
            rr.set_decimal_split(t, cols=1, **kw)


# R: "NULL means the documented defaults"
def test_none_means_defaults():
    assert ratio(1, 5, pad_chars=None, min_chars=None, max_chars=None) == pytest.approx(0.4)

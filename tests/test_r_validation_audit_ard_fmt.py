"""R tests/testthat/test-validation-audit-ard-fmt.R, ported (P5d batch d).

Only the number-format blocks (FT-FM100, FT-FM101): the ARD helpers are out
of scope in 0.8.x.
"""

import pytest

import rtfreporter as rr


# R: FT-FM100 [FR-FM249]
# completes tests/test_format_count_pct.py::test_format_count_pct_fraction_count_stops
def test_fmt_count_pct_takes_whole_counts_only():
    with pytest.raises(ValueError) as e:
        rr.fmt_count_pct(2.5, 0.5)
    assert str(e.value) == "`count` must be whole numbers; got 2.5."
    assert rr.fmt_count_pct(2, 0.5, nbsp=" ") == ["  2 (50.0)"]


# R: FT-FM101 [FR-FM250]
def test_nan_is_missing_to_the_cell_formats_inf_is_not():
    nan, inf = float("nan"), float("inf")
    assert rr.fmt_right_align([nan, inf, 12], na="-", nbsp=" ") == ["  -", "Inf", " 12"]
    assert rr.fmt_right_align([nan, 12], nbsp=" ") == ["", "12"]
    assert rr.fmt_count_paren([nan, inf], na="-", nbsp=" ") == ["-", "Inf"]
    assert rr.fmt_value_paren([nan, -inf, 12], na="-", nbsp=" ") == ["   -", "-Inf", "  12"]

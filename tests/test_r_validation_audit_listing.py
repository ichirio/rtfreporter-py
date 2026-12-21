"""R tests/testthat/test-validation-audit-listing.R, ported (P5d batch d).

The blocks that close the listing audit's gaps (FT-LS151..FT-LS153).  R's
NA_character_ has no Python value; a float NaN stands for R's NA_real_.
"""

import pytest

import rtfreporter as rr


# R: FT-LS151 [FR-LS248]
def test_listing_take_and_split_after_take_one_string_and_one_width_or_sep():
    for bad in (["a", "b"], 1, []):
        with pytest.raises(ValueError) as e:
            rr.listing_take(bad, 3)
        assert str(e.value) == "`listing_take()`: `x` must be one string."
        with pytest.raises(ValueError) as e:
            rr.listing_split_after(bad, "/")
        assert str(e.value) == "`listing_split_after()`: `text` must be one string."
    for bad in (-1, float("nan"), [1, 2], "3"):
        with pytest.raises(ValueError) as e:
            rr.listing_take("abc", bad)
        assert str(e.value) == ("`listing_take()`: `width` must be one number of 0 or more "
                                "(a display width).")
    for bad in (["/", "-"], 1):
        with pytest.raises(ValueError) as e:
            rr.listing_split_after("a/b", bad)
        assert str(e.value) == "`listing_split_after()`: `sep` must be one string, or None."
    assert rr.listing_take("abc", 0) == "a"


# R: FT-LS152 [FR-LS249]
def test_listing_split_after_takes_any_separator_literally():
    assert rr.listing_split_after("a\\Eb\\Ec", "\\E") == ["a\\E", "b\\E", "c"]
    assert rr.listing_split_after("a\\b", "\\") == ["a\\", "b"]
    assert rr.listing_split_after("a.*b.*", ".*") == ["a.*", "b.*"]
    assert rr.listing_split_after("AGE / SEX / RACE", " / ") == ["AGE / ", "SEX / ", "RACE"]
    assert rr.listing_split_after("a//b", "/") == ["a/", "/", "b"]
    assert rr.listing_split_after("頭痛・吐き気", "・") == ["頭痛・", "吐き気"]
    assert rr.listing_split_after("", "/") == [""]
    # the rule built on it breaks after such a separator too
    assert rr.listing_wrap("HEADACHE\\ENAUSEA", 10, sep="\\E") == ["HEADACHE\\E", "NAUSEA"]


# R: FT-LS153 [FR-LS250]
def test_a4_landscape_half_inch_margins_holds_159_at_8pt_142_at_9pt():
    d = {"USUBJID": ["EX-001", "EX-002"], "AETERM": ["HEADACHE", "NAUSEA"]}
    spec = rr.listing_spec([rr.listing_col("USUBJID"), rr.listing_col("AETERM")])
    pg = rr.rtf_page(paper_size="A4", orientation="landscape",
                     margin_left_in=0.5, margin_right_in=0.5)

    def budget(**kw):
        return rr.fit_listing_widths(d, spec, page=pg, **kw).fit["total_width"]

    assert budget(font_size_half_points=16) == 159
    assert budget() == 142

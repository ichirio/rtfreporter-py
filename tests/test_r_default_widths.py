"""Port of R tests/testthat/test-default-widths.R: default_col_widths(), the
column widths of a table that gives none -- the cases
tests/test_default_col_widths.py did not have.  The widths are R's
(data-raw/xcheck/p5b_headers_r.R writes them), as are the documents."""

import pytest

import rtfreporter as rr
from helpers import p5_golden, p5_json, p5_out

N = "default_widths"
R = p5_json(N, "widths")


def _dm(label="Age (years)"):
    return {"Characteristic": [label, "  Mean (SD)", "  Median"],
            "Placebo": ["", "75.2 (8.59)", "76.0"],
            "Active": ["", "74.4 (7.89)", "75.0"]}


def _short(nd):
    return {"Param": ["A", "B"], **{f"V{i}": ["1", "1"] for i in range(1, nd + 1)}}


def _same(got, exp):
    assert list(got) == list(exp)
    assert got == pytest.approx(exp, abs=1e-6)


# R: "the data columns share the rest equally; the row headings by content"
def test_data_columns_share_equally_row_headings_by_content():
    _same(rr.default_col_widths(_dm()), R["dm"])
    _same(rr.default_col_widths(_dm("x" * 60)), R["long"])
    _same(rr.default_col_widths(_dm("x" * 200), digits=6), R["huge"])


# R: "many data columns lower the row headings' cap; indentation raises it"
def test_many_columns_lower_the_cap_and_indentation_raises_it():
    wide = {**_dm("x" * 200), **{f"V{i}": ["1"] * 3 for i in range(1, 11)}}
    _same(rr.default_col_widths(wide, digits=6), R["wide"])
    flat = _dm("x" * 200)
    flat["Characteristic"] = [s.strip() for s in flat["Characteristic"]]
    _same(rr.default_col_widths(flat, digits=6), R["flat"])
    _same(rr.default_col_widths(_dm("x" * 200), digits=6), R["indented"])


# R: "the row headings are at least one and a half data columns, at any count (#791)"
def test_row_headings_are_at_least_one_and_a_half_columns():
    for nd, exp in zip([1, 2, 3, 6, 12], R["short"], strict=True):
        _same(rr.default_col_widths(_short(nd), digits=6), exp)
    _same(rr.default_col_widths(_short(1)), R["short1"])


# R: "a data column whose cells do not fit is widened from the others"
def test_a_column_that_does_not_fit_is_widened():
    d = {"Subject": ["S-001", "S-002"], "Term": ["long term " * 8, "x"],
         "Grade": ["1", "2"], "Serious": ["N", "Y"]}
    _same(rr.default_col_widths(d, digits=6), R["term"])


# R: "an rtftable with no widths renders them; one with widths is unchanged"
def test_a_table_with_no_widths_renders_the_defaults():
    assert p5_out(rr.rtf_tables(rr.rtf_document(), [rr.rtftable(_dm())])) == \
        p5_golden(N, "no_widths")
    assert p5_out(rr.rtf_tables(rr.rtf_document(),
                                [rr.rtftable(_dm(), col_rel_width=[2, 1, 1])])) == \
        p5_golden(N, "rel_widths")


# R: "a table split into column pages keeps each column's default width"
def test_column_pages_keep_the_default_widths():
    d = {**_dm(), **{f"V{i}": ["1"] * 3 for i in range(1, 5)}}
    pages = rr.paginate_cols(rr.rtftable(d), at=4, keep=0)
    assert [p.col_rel_width for p in pages] == R["split_rel"]

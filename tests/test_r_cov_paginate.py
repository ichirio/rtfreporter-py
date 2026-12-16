"""R tests/testthat/test-cov-paginate.R, ported (P5d batch a).

Row pagination of empty bodies, cuts that land on a counted separator, a
group of separators only, a listing record cut at a page edge, and column
pages of a table whose relative widths are all zero or whose spanning cell a
cut would break.  R-only: the internals .row_is_blank(), .edge_cost() and
.resolve_col_blocks(), and the legacy ``spanning_header`` field (a failing
selector there; Python resolves a selector when the table is built).
"""

import pandas as pd
import pytest

import rtfreporter as rr


def _col(page, name):
    j = page.column_names.index(name)
    return [r[j] for r in page.rows]


def _empty():
    return pd.DataFrame({"g": pd.Series([], dtype=str), "v": pd.Series([], dtype=int)})


# R: "group_safe on an empty body gives one empty page"
def test_group_safe_on_an_empty_body_gives_one_empty_page():
    pages = rr.as_rtftables(_empty(), split="group_safe", max_rows=5, group_col="g")
    assert len(pages) == 1
    assert pages[0].rows == []
    assert pages[0].column_names == ["g", "v"]


# R: "by_value on an empty body gives one empty page"
def test_by_value_on_an_empty_body_gives_one_empty_page():
    pages = rr.as_rtftables(_empty(), split="by_value", group_col="g")
    assert len(pages) == 1
    assert pages[0].rows == []


# R: "page_by on an empty body falls back to one unsplit page"
def test_page_by_on_an_empty_body_gives_one_page():
    pages = rr.as_rtftables(_empty(), page_by="g", max_rows=5)
    assert len(pages) == 1
    assert pages[0].rows == []


# R: "group_force moves the cut onto a counted separator at the page edge"
def test_group_force_cut_merges_with_a_counted_separator():
    d = pd.DataFrame({"g": [c for c in "ABC" for _ in range(3)],
                      "v": [f"r{i}" for i in range(1, 10)]})
    pages = rr.as_rtftables(d, split="group_force", max_rows=4, group_col="g",
                            group_by="value", blank_rows="between_groups",
                            blank_row_end=True, count_blank_rows=True)
    assert len(pages) == 3
    assert [_col(p, "v") for p in pages] == [["r1", "r2", "r3"], ["r4", "r5", "r6"],
                                            ["r7", "r8", "r9"]]
    # One blank at the foot of every page, never two (R's position 3: after row 3).
    for p in pages:
        assert p.blank_rows == [3]


# R: "group_safe holds back a group of separators only and drops it at a page top"
def test_group_safe_drops_a_separator_only_group_at_a_page_top():
    d = pd.DataFrame({"g": ["A", "A", None, "B", "B"], "v": ["1", "2", "3", "4", "5"]})
    pages = rr.as_rtftables(d, split="group_safe", max_rows=3, group_col="g",
                            group_by="value", blank_rows="between_groups",
                            count_blank_rows=True)
    assert [_col(p, "v") for p in pages] == [["1", "2"], ["3"], ["4", "5"]]
    for p in pages:
        assert p.blank_rows == []


# R: "group_force moves the cut back to the start of a listing record"
# (covered row: tests/test_xcheck_vs_r.py listing_record_group_force; R's own
# data and assertion added here)
def test_group_force_moves_the_cut_back_to_a_record_start():
    src = pd.DataFrame({"G": ["S1", "S1", "S2"],
                        "A": ["R1-a\nR1-b\nR1-c", "R2-a\nR2-b\nR2-c", "R3-a\nR3-b\nR3-c"]})
    spec = rr.listing_spec([rr.listing_col("G"), rr.listing_col("A")], spacer=False)
    pages = rr.as_rtftables(src, listing=spec, max_rows=7, split="group_force",
                            group_col="G")
    got = ["|".join(str(v) for v in _col(p, "A")) for p in pages]
    assert got == ["R1-a|R1-b|R1-c|", "R2-a|R2-b|R2-c|", "R3-a|R3-b|R3-c|"]


def _wide():
    return pd.DataFrame({"id": ["a", "b"], "x1": [1, 2], "x2": [3, 4], "x3": [5, 6]})


# R: "paginate_cols() counts columns when every relative width is zero"
def test_paginate_cols_counts_columns_when_every_weight_is_zero():
    t0 = rr.rtftable(_wide(), col_rel_width=[0, 0, 0, 0])
    pages = rr.paginate_cols(t0, at=3, keep=0, fit=False)
    assert pages[0].table_width_pct_of_writable == pytest.approx(3 / 4)
    assert pages[1].table_width_pct_of_writable == pytest.approx(2 / 4)


# R: "allow_span_break = FALSE resolves a selector `pos` before refusing the cut"
def test_allow_span_break_false_refuses_a_cut_through_a_selector_span():
    w = _wide()
    tbl = rr.rtftable(w, col_header=[
        [rr.col_cell(lambda n: [x in ("x1", "x2") for x in n], "Sel")], list(w.columns)])
    with pytest.raises(ValueError, match=r"would break the spanning header cell 'Sel' "
                                         r"\(columns 1\.\.2\) at column 2"):
        rr.paginate_cols(tbl, at=2, keep=0, allow_span_break=False)

"""Port of R tests/testthat/test-set-blank-rows.R: set_blank_rows(), the
standalone blank-row attribute helper.  The R cases test_phase4_helpers.py
did not cover yet.

R stores the positions in R's convention (0 = before the first row, k = after
row k) as the ``rtf_blank_rows`` attribute; Python returns a Frame whose
``blank_rows`` rtftable() reads, and rtftable(...).blank_rows holds them in
R's convention, so that is what is compared with R's values.  A Python
``blank_rows`` integer is 0-based ("after row i"), so R's ``c(1L, 3L)`` is
``[0, 2]`` here."""

import pandas as pd

import rtfreporter as rr


def _r_pos(frame):
    return rr.rtftable(frame).blank_rows


# R: "integer positions land in rtf_blank_rows"
def test_integer_positions():
    assert _r_pos(rr.set_blank_rows({"a": [1, 2, 3, 4, 5]}, blank_rows=[0, 2])) == [1, 3]


# R: "blank_row_first = TRUE prepends position 0"
def test_blank_row_first():
    assert _r_pos(rr.set_blank_rows({"a": [1, 2, 3, 4, 5]}, blank_row_first=True)) == [0]


# R: "blank_row_end = TRUE appends position nrow(df)"
def test_blank_row_end():
    assert _r_pos(rr.set_blank_rows({"a": [1, 2, 3, 4, 5]}, blank_row_end=True)) == [5]


# R: "between_groups detects indent-based group transitions"
def test_between_groups_by_indent():
    df = {"label": ["A", "  a1", "  a2", "B", "  b1", "  b2"], "v": [1, 2, 3, 4, 5, 6]}
    assert _r_pos(rr.set_blank_rows(df, blank_rows="between_groups")) == [3]


# R: "explicit group_col overrides indent detection"
def test_group_col():
    df = {"visit": ["Wk1", "Wk1", "Wk2", "Wk2", "Wk4"], "v": [1, 2, 3, 4, 5]}
    out = rr.set_blank_rows(df, blank_rows="between_groups", group_col="visit")
    assert _r_pos(out) == [2, 4]


# R: "blank_rows + blank_row_first + blank_row_end union as expected" and
# "rtftable(read_attributes = TRUE) consumes set_blank_rows() output"
def test_union_read_by_rtftable():
    df = {"label": ["A", "  a1", "  a2", "B", "  b1"], "v": [1, 2, 3, 4, 5]}
    out = rr.set_blank_rows(df, blank_rows="between_groups",
                            blank_row_first=True, blank_row_end=True)
    assert _r_pos(out) == [0, 3, 5]


# R: "out-of-range positions are silently clipped" (R c(0L, 99L))
def test_out_of_range_positions_are_clipped():
    out = rr.set_blank_rows({"a": [1, 2, 3]}, blank_rows=[rr.BEFORE_FIRST, 98])
    assert _r_pos(out) == [0]


# R: "empty spec leaves the attribute absent"
def test_empty_spec_leaves_no_positions():
    assert rr.set_blank_rows({"a": [1, 2, 3]}).blank_rows is None


# R: "set_blank_rows() preserves tibble class" -- docs/r-differences.md: a
# pandas frame comes back as the Frame rtftable() reads the positions from.
def test_pandas_input_returns_a_frame():
    out = rr.set_blank_rows(pd.DataFrame({"a": [1, 2, 3]}), blank_row_first=True)
    assert isinstance(out, rr.Frame)
    assert _r_pos(out) == [0]


def test_rtf_tables_takes_set_blank_rows_result():
    # R: rtf_tables(doc, list(set_blank_rows(df, ...))) -- the data frame with
    # its blank rows is a page, as rtftable() takes it
    import pandas as pd

    import rtfreporter as rr

    f = rr.set_blank_rows(pd.DataFrame({"a": ["x", "y", "z"], "b": [1, 2, 3]}), [1])
    want = rr.rtf_document().rtf_tables([rr.rtftable(f)]).generate_rtfreport()
    assert rr.rtf_document().rtf_tables([f]).generate_rtfreport() == want
    assert rr.rtf_document().rtf_tables(f).generate_rtfreport() == want

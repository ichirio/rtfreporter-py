"""rtftable() of several data frames (R ``rtftable(list(df1, df2))``, P5c):
each data frame is a table of its own under the shared widths, borders and
styles.  The goldens are R's (data-raw/xcheck/p5_r.R, section multi-df)."""

import pytest

import rtfreporter as rr
from helpers import p5_golden, p5_json, p5_out

N = "multi_df"
D1 = {"a": ["Age", "Sex"], "b": ["1.5", "20"]}
D2 = {"c": ["Weight"], "d": ["300.25"]}
D3 = {"e": ["BMI", "BMI", "Ht"], "f": ["7", "8", "9"]}


def _same(id, x):
    assert p5_out(x) == p5_golden(N, id)


@pytest.mark.parametrize("id,kw", [
    ("names", {}),
    ("shared", {"col_header": ["Item", "Value"]}),
    ("per_df", {"col_header": [["Item A", "Value A"], None]}),
    ("per_df_rows", {"col_header": [[["G1", "G1"], ["x", "y"]], ["P", "Q"]]}),
    ("shared_span", {"col_header": rr.rtf_col_header(
        [rr.col_cell(0, ""), rr.col_cell(1, "Group")], ["Item", "Value"])}),
    ("blank_rows", {"blank_rows": [rr.BEFORE_FIRST, 0]}),
    ("widths", {"col_rel_width": [3, 1], "table_align": "center", "border": "none"}),
])
def test_two_data_frames_write_a_table_each(id, kw):
    second = D3 if id == "blank_rows" else D2
    _same(id, rr.rtftable([D1, second], **kw))


def test_a_header_of_two_rows_is_shared_by_three_data_frames():
    _same("shared_rows", rr.rtftable([D1, D2, D3], col_header=[["Top", "Top"], ["Item", "Value"]]))


def test_cell_styles_run_on_across_the_data_frames():
    tbl = rr.rtftable([{"A": ["a1", "a2"], "B": [1, 2]}, {"A": ["z9"], "B": [3]}],
                      cell_styles=[None, None, {"bold": [True, None]}])
    _same("cell_styles", tbl)


def test_decimal_split_reads_every_data_frame():
    _same("decimal", rr.set_decimal_split(rr.rtftable([D1, D2]), cols="b"))


def test_collapse_repeats_collapses_each_data_frame_on_its_own():
    rev = {"e": D3["e"][::-1], "f": D3["f"][::-1]}
    _same("collapse", rr.collapse_repeats(rr.rtftable([D3, rev]), cols="e"))


def test_header_verbs_reach_every_data_frame():
    _same("add_row", rr.add_header_row(rr.rtftable([D1, D2]), ["", "Treatment"]))
    _same("add_row_bottom", rr.add_header_row(rr.rtftable([D1, D2], col_header=["I", "V"]),
                                              ["", "n"], position="bottom"))
    sh = rr.set_col_header(rr.rtftable([D1, D2]), ["i1", "p1"], ["i2", "p2"])
    _same("set_header", sh)
    with pytest.warns(UserWarning, match="shared by ALL label rows"):
        _same("style_header", rr.style_header(sh, row=1, cols=1, bold=True, align="right"))
    _same("style_header_u", rr.style_header(sh, row=0, cols=1, underline=True))


def test_style_header_styles_the_header_the_table_was_built_with():
    # R #1195: a header given at construction, or the column names
    _same("style_header_built", rr.style_header(
        rr.rtftable([D1, D2], col_header=["I", "V"]), cols=1, underline=True))
    _same("style_header_names", rr.style_header(rr.rtftable([D1, D2]), cols=0,
                                                underline=True))


def test_after_last_is_after_each_data_frames_last_row():
    # R #1196
    _same("blank_rows_last", rr.rtftable([D1, D3], blank_rows=[rr.BEFORE_FIRST, rr.AFTER_LAST]))


def test_a_list_of_one_dict_of_columns_is_one_page():
    # a dict of columns is a frame, as R's list(df); not rows of lists
    _same("one_frame_page", rr.rtf_document().rtf_tables([D1]))
    assert len(rr.as_rtftables([D1, D2])) == 2


def test_style_body_rows_count_across_the_data_frames():
    _same("style_body", rr.style_body(rr.rtftable([D1, D2]), rows=2, italic=True))


def test_paginate_cols_cuts_every_data_frame():
    w = {"P": ["a", "b"], "Q": ["1", "2"], "R": ["3", "4"], "S": ["5", "6"]}
    w2 = {k: v[::-1] for k, v in w.items()}
    _same("paginate_cols", rr.paginate_cols(rr.rtftable([w, w2]), at=2, keep=0, fit=False))
    _same("paginate_cols_hdr", rr.paginate_cols(rr.rtftable([w, w]), at=2, keep=0, fit=False,
                                                col_header=["p", "q", "r", "s"]))


def test_print_shows_the_first_table_and_counts_them_all():
    # R counts the row-title columns from 1; Python shows the 0-based position
    r = {k: [x.replace("Row title:  col 1", "Row title:  col 0") for x in v]
         for k, v in p5_json(N, "print").items()}
    assert str(rr.rtftable([D1, D2])).split("\n") == r["names"][:-1]
    assert (str(rr.rtftable([D1, D2], col_header=[None, ["X", "Y"]])).split("\n")
            == r["per_df"][:-1])
    meta = rr.rtftable([D1, D2, D3], col_header=["Item", "Value"]).summary().split("\n")
    assert meta == r["summary"][:r["summary"].index("")]


def test_errors_say_what_r_says():
    r = p5_json(N, "errors")
    with pytest.raises(ValueError, match=r"`data\[1\]` must be a data frame"):
        rr.rtftable([D1, "x"])
    with pytest.raises(ValueError, match="same number of columns"):
        rr.rtftable([D1, {"a": [1], "b": [2], "c": [3]}])
    with pytest.raises(ValueError, match="by_change / by_rule specs are not supported"):
        rr.rtftable([D1, D2], blank_rows=rr.blank_rows_by_change("a"))
    with pytest.raises(ValueError, match="only a table of one data frame is cut"):
        rr.rtf_document().rtf_tables([rr.rtftable([D1, D1])], first_rows=1, page_break=False)
    assert "one data frame" in r["cut"]
    assert "same number of columns" in r["ncol"]


def test_a_list_of_dicts_of_scalars_is_still_records():
    tbl = rr.rtftable([{"x": 1, "y": "a"}, {"x": 2, "y": "b"}])
    assert not tbl.is_multi
    assert tbl.rows == [[1, "a"], [2, "b"]]
    assert rr.rtftable([{"x": [1]}, {"x": [2]}]).section_sizes == [1, 1]


def test_pandas_and_polars_frames_are_several_tables_too():
    pd = pytest.importorskip("pandas")
    _same("names", rr.rtftable([pd.DataFrame(D1), pd.DataFrame(D2)]))
    pl = pytest.importorskip("polars")
    _same("names", rr.rtftable([pl.DataFrame(D1), pd.DataFrame(D2)]))

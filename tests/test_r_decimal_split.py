"""Port of R tests/testthat/test-decimal-split.R: set_decimal_split(),
render-time decimal-point alignment.  The R cases test_decimal_vs_r.py did
not cover yet (its R goldens already hold the #509 font / fill rows, the
`cols = NULL` clear and the argument checks it lists).

R's internal helpers have Python counterparts in rtfreporter.decimal_split:
.decimal_split_cells() -> split_cells(), .decimal_split_width() -> _width(),
.decimal_split_plan() -> plan(); .render_rtftable() / .compute_cellx() /
.content_width_twips() -> rtfreporter.render.  Indices are 0-based."""

import re

import pytest

import rtfreporter as rr
from rtfreporter.decimal_split import _width, plan, split_cells
from rtfreporter.render import compute_cellx, content_width_twips, render_rtftable

W = 9360
SCRIPT = frozenset({"script"})


def _df():
    return {
        "Statistic": ["n", "Mean", "SD", "Median", "p-value", "Category"],
        "Value": ["12", "3.45", "-0.7", "100.0", "<0.001", "n (%)"],
        "Other": ["1", "2", "3", "4", "5", "6"],
    }


def _split_tbl(**kw):
    return rr.set_decimal_split(rr.rtftable(_df(), col_rel_width=[3, 2, 2]),
                                cols="Value", **kw)


def _plan(tbl, n=3):
    cx = compute_cellx(n, W, tbl)
    return cx, plan(tbl, cx, tbl.col_spec, SCRIPT)


def _n_cells(row):
    return len(re.findall(r"\\cellx", row))


# -- cell classification ---------------------------------------------------------

# R: ".decimal_split_cells splits at the first separator"
def test_splits_at_first_separator():
    left, right, split = split_cells(["3.45", "12", "100.0", "8.125"])
    assert left == ["3", "12", "100", "8"]
    assert right == [".45", "", ".0", ".125"]
    assert all(split)


# R: "a relational or sign prefix travels with the left half"
def test_prefix_travels_left():
    left, right, split = split_cells(["<0.001", ">=0.5", "-0.7", "+1.25"])
    assert left == ["<0", ">=0", "-0", "+1"]
    assert right == [".001", ".5", ".7", ".25"]
    assert all(split)


# R: "a suffix travels with the right half"
def test_suffix_travels_right():
    left, right, split = split_cells(["45.6%", "12.3^{a}"])
    assert left == ["45", "12"]
    assert right == [".6%", ".3^{a}"]
    assert all(split)


# R: "free text is not split and keeps its original value"
def test_free_text_not_split():
    x = ["n (%)", "Grade 3 or higher", "NE"]
    left, right, split = split_cells(x)
    assert left == x
    assert right == ["", "", ""]
    assert not any(split)


# R: "compound values are excluded by default and opt-in-able"
def test_compound_values_opt_in():
    x = ["12.3 (4.56)", "45 (67.8%)"]
    left, _, split = split_cells(x)
    assert not any(split)
    assert left == x
    left, right, split = split_cells(x, include_compound=True)
    assert all(split)
    assert left == ["12", "45 (67"]
    assert right == [".3 (4.56)", ".8%)"]


# R: "empty and NA cells split into two empty halves"
def test_empty_and_na_cells():
    left, right, split = split_cells(["", None, "   "])
    assert left == ["", "", ""]
    assert right == ["", "", ""]
    assert all(split)


# R: "NBSP padding left by fmt_right_align() does not block the split"
def test_nbsp_padding_does_not_block():
    left, right, split = split_cells(rr.fmt_right_align(["5.25", "120.5"]))
    assert all(split)
    assert left == ["5", "120"]
    assert right == [".25", ".5"]


# R: "a non-default decimal_mark is honoured"
def test_decimal_mark():
    left, right, _ = split_cells(["3,45", "12"], decimal_mark=",")
    assert left == ["3", "12"]
    assert right == [",45", ""]


# -- width measurement -------------------------------------------------------------

# R: ".decimal_split_width counts a relational pair as one glyph"
def test_width_relational_pair():
    assert _width(">=0", frozenset({"relational"})) == 2
    assert _width(">=0", frozenset()) == 3


# R: ".decimal_split_width ignores non-printing script markers"
def test_width_ignores_script_markers():
    assert _width(".3^{a}", SCRIPT) == 3


# -- the plan ------------------------------------------------------------------------

# R: "the plan splits only the selected column and keeps the total width"
def test_plan_splits_selected_column():
    tbl = _split_tbl()
    cx, pl = _plan(tbl)
    assert pl["n0"] == 3
    assert pl["n1"] == 4
    assert pl["do_split"] == [False, True, False]
    assert pl["cellx"][3] == cx[2]
    assert [pl["cellx"][i] for i in (0, 2, 3)] == cx
    assert pl["cellx"][0] < pl["cellx"][1] < pl["cellx"][2]


# R: "the split point follows the widest left / right part" (#304)
def test_split_point_raw_ratio():
    tbl = _split_tbl(pad_chars=(0, 0), min_chars=(0, 0))
    cx, pl = _plan(tbl)
    assert pl["cellx"][1] == cx[0] + round((cx[1] - cx[0]) * 3 / 7)


# R: "by default each half is padded and floored (#304)"
def test_split_point_padded_and_floored():
    cx, pl = _plan(_split_tbl())
    assert pl["cellx"][1] == cx[0] + round((cx[1] - cx[0]) * 0.4)


# R: "an explicit ratio overrides the automatic one"
def test_explicit_ratio():
    cx, pl = _plan(_split_tbl(ratio=0.5))
    assert pl["cellx"][1] == cx[0] + round((cx[1] - cx[0]) * 0.5)


# R: "the plan scans every data.frame of a multi-DF table"
def test_plan_scans_every_data_frame():
    tbl = rr.set_decimal_split(rr.rtftable([{"a": ["x"], "v": ["1.5"]},
                                            {"a": ["y"], "v": ["1000.25"]}]), cols="v")
    _, pl = _plan(tbl, 2)
    left, right, _ = pl["parts"][1]
    assert left == ["1", "1000"]
    assert right == [".5", ".25"]


# -- rendering -----------------------------------------------------------------------

# R: "data rows gain a cell while the header keeps the original geometry"
def test_data_rows_gain_a_cell():
    tbl = _split_tbl()
    out = render_rtftable(tbl, W)
    cx = compute_cellx(3, W, tbl)
    assert _n_cells(out[0]) == 3
    assert _n_cells(out[1]) == 4
    assert _n_cells(out[6]) == 3
    assert all(re.search(rf"\\cellx{cx[2]}[^0-9]", r) for r in out)


# R: "the halves are right- then left-aligned and carry the split text"
def test_halves_aligned_and_split():
    out = render_rtftable(_split_tbl(), W)
    assert "\\qr\\li0\\ri0 3\\cell" in out[2]
    assert "\\ql\\li0\\ri0 .45\\cell" in out[2]


# R: "a non-eligible row keeps the column's own alignment"
def test_non_eligible_row_keeps_alignment():
    out = render_rtftable(_split_tbl(), W)
    assert "\\qc\\li0\\ri0 n (%)\\cell" in out[6]


# R: "the interior edge of the pair carries no padding"
def test_interior_edge_no_padding():
    tbl = rr.set_decimal_split(rr.rtftable(_df(), col_rel_width=[3, 2, 2],
                                           cell_padding_left_twips=72,
                                           cell_padding_right_twips=72), cols="Value")
    out = render_rtftable(tbl, W)
    assert "\\qr\\li72\\ri0 3\\cell" in out[2]
    assert "\\ql\\li0\\ri72 .45\\cell" in out[2]


# R: "the interior vertical rule is suppressed inside the pair"
def test_interior_vertical_rule_suppressed():
    vert = rr.rtf_border(left=rr.rtf_border_line("single"),
                         right=rr.rtf_border_line("single"),
                         inside_v=rr.rtf_border_line("single"))
    tbl = rr.set_decimal_split(
        rr.style_zone(rr.rtftable(_df(), col_rel_width=[3, 2, 2]), body=vert), cols="Value")
    out = render_rtftable(tbl, W)
    _, pl = _plan(tbl)

    def cmds_after(row, pos):
        for chunk in row.split("\\cellx"):
            if re.match(rf"^{pos}\\", chunk):
                return chunk
        return None

    left_def = cmds_after(out[2], pl["cellx"][0])
    right_def = cmds_after(out[2], pl["cellx"][1])
    assert "clbrdrl" in left_def
    assert "clbrdrr" not in left_def
    assert "clbrdrl" not in right_def
    assert "clbrdrr" in right_def


# R: "split rendering leaves the table's total width untouched"
def test_total_width_untouched():
    plain = rr.rtftable(_df(), col_rel_width=[3, 2, 2])
    split = rr.set_decimal_split(plain, cols="Value")
    assert content_width_twips(split, W) == content_width_twips(plain, W)


# R: "a table without the option renders byte-identically"
def test_on_then_off_renders_identically():
    plain = rr.rtftable(_df(), col_rel_width=[3, 2, 2])
    on_off = rr.set_decimal_split(rr.set_decimal_split(plain, cols="Value"), cols=None)
    assert render_rtftable(on_off, W) == render_rtftable(plain, W)


# R: "per-cell styles follow the column onto both halves"
def test_cell_styles_follow_both_halves():
    tbl = rr.set_decimal_split(rr.style_body(rr.rtftable(_df(), col_rel_width=[3, 2, 2]),
                                             rows=1, cols=1, bold=True), cols="Value")
    out = render_rtftable(tbl, W)
    assert "\\qr\\li0\\ri0 \\b 3\\b0 \\cell" in out[2]
    assert "\\ql\\li0\\ri0 \\b .45\\b0 \\cell" in out[2]


# R: "a per-cell align override cannot break a split pair"
def test_align_override_cannot_break_pair():
    tbl = rr.set_decimal_split(rr.style_body(rr.rtftable(_df(), col_rel_width=[3, 2, 2]),
                                             rows=1, cols=1, align="center"), cols="Value")
    out = render_rtftable(tbl, W)
    assert "\\qr\\li0\\ri0 3\\cell" in out[2]
    assert "\\ql\\li0\\ri0 .45\\cell" in out[2]


# R: "spanning headers still render over the original columns"
def test_spanning_headers_over_original_columns():
    tbl = rr.set_decimal_split(rr.rtftable(
        _df(), col_rel_width=[3, 2, 2],
        col_header=[[rr.col_cell((1, 2), "Statistics")], ["Statistic", "Value", "Other"]]),
        cols="Value")
    out = render_rtftable(tbl, W)
    assert _n_cells(out[0]) == 2
    assert _n_cells(out[1]) == 3
    assert _n_cells(out[2]) == 4


# -- the verb ------------------------------------------------------------------------

# R: "set_decimal_split() stores resolved column positions"
def test_stores_resolved_positions():
    ds = rr.set_decimal_split(rr.rtftable(_df()), cols="Value").decimal_split
    assert ds["cols"] == [1]
    assert ds["decimal_mark"] == "."
    assert ds["include_compound"] is False
    assert ds["ratio"] is None


# R: "set_decimal_split() never touches the data"
def test_never_touches_the_data():
    df = _df()
    t0 = rr.rtftable(df)
    tbl = rr.set_decimal_split(t0, cols="Value")
    assert tbl.rows == t0.rows
    assert tbl.ncols == 3


# R: "set_decimal_split() validates its arguments"
def test_validates_arguments():
    tbl = rr.rtftable(_df())
    with pytest.raises((ValueError, KeyError), match="Nope"):
        rr.set_decimal_split(tbl, cols="Nope")
    with pytest.raises(ValueError, match="strictly between 0 and 1"):
        rr.set_decimal_split(tbl, cols="Value", ratio=0)
    with pytest.raises(ValueError, match="strictly between 0 and 1"):
        rr.set_decimal_split(tbl, cols="Value", ratio=1.5)
    with pytest.raises(ValueError, match="non-empty string"):
        rr.set_decimal_split(tbl, cols="Value", decimal_mark="")


# R: "set_decimal_split() maps over a page list"
def test_maps_over_page_list():
    out = rr.set_decimal_split([rr.rtftable(_df()), rr.rtftable(_df())], cols="Value")
    assert len(out) == 2
    assert out[0].decimal_split["cols"] == [1]
    assert out[1].decimal_split["cols"] == [1]


# R: "set_decimal_split() rejects a list that is not pages"
def test_rejects_list_not_pages():
    with pytest.raises((TypeError, ValueError), match="set_decimal_split"):
        rr.set_decimal_split([1, 2], cols=0)


# The rows of the rendering cases above, byte for byte with R's
# .render_rtftable() (data-raw/xcheck/p5b_formats_r.R).
def test_rendered_rows_match_r():
    from helpers import p5_json

    r = p5_json("decimal_split", "rows")
    base = rr.rtftable(_df(), col_rel_width=[3, 2, 2])
    vert = rr.rtf_border(left=rr.rtf_border_line("single"), right=rr.rtf_border_line("single"),
                         inside_v=rr.rtf_border_line("single"))
    py = {
        "default": _split_tbl(),
        "padding": rr.set_decimal_split(rr.rtftable(_df(), col_rel_width=[3, 2, 2],
                                                    cell_padding_left_twips=72,
                                                    cell_padding_right_twips=72), cols="Value"),
        "vertical": rr.set_decimal_split(rr.style_zone(base, body=vert), cols="Value"),
        "bold": rr.set_decimal_split(rr.style_body(base, rows=1, cols=1, bold=True),
                                     cols="Value"),
        "spanning": rr.set_decimal_split(rr.rtftable(
            _df(), col_rel_width=[3, 2, 2],
            col_header=[[rr.col_cell((1, 2), "Statistics")], ["Statistic", "Value", "Other"]]),
            cols="Value"),
    }
    for k, t in py.items():
        assert render_rtftable(t, W) == r[k], k

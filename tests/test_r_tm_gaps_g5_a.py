"""Port of R tests/testthat/test-tm-gaps-g5.R (P5d batch b, part g5a):
FT-TB3200 .. FT-TB3249 -- set_decimal_split(), default and automatic column
widths, text_width_in(), the style verbs and rtf_table_style().  Expected
values written in the R tests are used as they are (positions 0-based); what
R computes beyond them is in tests/xcheck_golden/p5d/b/g5a/
(data-raw/xcheck/p5d_b/g5a.R)."""

import json
import re
import warnings
from pathlib import Path

import pytest

import rtfreporter as rr
from rtfreporter.decimal_split import split_cells, split_ratio
from rtfreporter.render import render_rtftable

G = Path(__file__).parent / "xcheck_golden" / "p5d" / "b" / "g5a"


def _json(id):
    return json.loads((G / f"{id}.json").read_text(encoding="utf-8"))


def _golden(id):
    return (G / f"{id}.rtf").read_bytes().decode("ascii").replace("\r\n", "\n")


def _cellx(row):
    """Every \\cellx position of one rendered row (R .g5_cellx())."""
    return [int(v) for v in re.findall(r"\\cellx([0-9]+)", row)]


def _rows(t):
    return render_rtftable(t, 9360)


@pytest.fixture(autouse=True)
def _reset_options():
    yield
    rr.rtfreporter_reset_defaults()


# ------------------------------------------------------- set_decimal_split

# R test-tm-gaps-g5.R: "FT-TB3201 [FR-TB349]: one numeric ratio gives the same
# split point on every page"
def test_tb3201_one_ratio_same_split_point_on_every_page():
    p1 = {"a": ["x", "y"], "v": ["1.5", "2.25"]}
    p2 = {"a": ["z", "w"], "v": ["1000.125", "20.5"]}
    pages = [rr.rtftable(p1, col_rel_width=[1, 1]), rr.rtftable(p2, col_rel_width=[1, 1])]

    def split_x(tbls):
        return [_cellx(_rows(t)[1])[1] for t in tbls]

    # no ratio: each page sizes the halves from its own widest parts
    auto = rr.set_decimal_split(pages, cols=1)
    a = split_x(auto)
    assert a[0] != a[1]
    assert rr.rtf_document().rtf_tables(auto).generate_rtfreport().replace("\r\n", "\n") \
        == _golden("decimal_auto_pages")
    # a ratio of 0.3: 4680 + round(4680 * 0.3) = 6084 on both pages
    assert split_x(rr.set_decimal_split(pages, cols=1, ratio=0.3)) == [6084, 6084]


# R test-tm-gaps-g5.R: "FT-TB3202 [FR-TB351]: the first separator in a cell is
# the split point"
def test_tb3202_first_separator_is_the_split_point():
    left, right, _ = split_cells(["1.2.3", "1.5,2"])
    assert left == ["1", "1"]
    assert right == [".2.3", ".5,2"]
    left, right, _ = split_cells(["1,2,3", "1.5,2"], decimal_mark=",")
    assert left == ["1", "1.5"]
    assert right == [",2,3", ",2"]


# R test-tm-gaps-g5.R: "FT-TB3203 [FR-TB357]: NULL pad_chars, min_chars and
# max_chars are the defaults"
def test_tb3203_none_pad_min_max_are_the_defaults():
    # max_chars None = 10: 3 + 8 = 11 is over the cap, so the raw 3 : 8
    assert split_ratio(3, 8, max_chars=None) == pytest.approx(3 / 11)
    # ... while 3 + 7 = 10 is not over it: (3 + 1) : (7 + 1)
    assert split_ratio(3, 7, max_chars=None) == pytest.approx(4 / 12)
    # pad_chars None = (1, 1): (4 + 1) : max(2 + 1, 6)
    assert split_ratio(4, 2, pad_chars=None) == pytest.approx(5 / 11)
    assert split_ratio(4, 2, pad_chars=(0, 0)) == pytest.approx(4 / 10)
    # min_chars None = (4, 6): max(1 + 1, 4) : max(1 + 1, 6)
    assert split_ratio(1, 1, min_chars=None) == pytest.approx(4 / 10)
    assert split_ratio(1, 1, min_chars=(0, 0)) == pytest.approx(2 / 4)


# R test-tm-gaps-g5.R: "FT-TB3204 [FR-TB359]: a prefix goes with the left half,
# a suffix with the right"
def test_tb3204_prefix_left_suffix_right():
    left, right, split = split_cells(["~5.2", "<=3.1", ">4.7", "5.2%", "100"])
    assert left == ["~5", "<=3", ">4", "5", "100"]
    assert right == [".2", ".1", ".7", ".2%", ""]
    assert all(split)


# R test-tm-gaps-g5.R: "FT-TB3205 [FR-TB360]: free text is one cell across the
# pair, as without the option"
def test_tb3205_free_text_is_one_cell_as_without_the_option():
    d = {"Statistic": ["Mean", "n", "Group A"], "Value": ["3.45", "n (%)", "Placebo"]}
    plain = _rows(rr.rtftable(d, col_rel_width=[1, 1]))
    split = _rows(rr.set_decimal_split(rr.rtftable(d, col_rel_width=[1, 1]), cols=1))
    # the decimal row has three cells, the free-text rows two as before
    assert len(_cellx(split[1])) == 3
    assert len(_cellx(split[2])) == 2
    assert len(_cellx(split[3])) == 2
    assert _cellx(split[2]) == _cellx(plain[2])
    assert _cellx(split[3]) == _cellx(plain[3])
    assert split[2] == plain[2]
    assert split[3] == plain[3]


# R test-tm-gaps-g5.R: "FT-TB3206 [FR-TB362]: a column with no separator on a
# page is left untouched there"
def test_tb3206_no_separator_on_a_page_leaves_that_page_untouched():
    p1 = {"a": ["x", "y"], "v": ["1.5", "2.25"]}
    p2 = {"a": ["z", "w"], "v": ["10", "20"]}
    pages = rr.set_decimal_split([rr.rtftable(p1), rr.rtftable(p2)], cols=1)
    r1 = _rows(pages[0])
    r2 = _rows(pages[1])
    assert len(_cellx(r1[1])) == 3   # page 1: split
    assert len(_cellx(r2[1])) == 2   # page 2: untouched
    assert r2 == _rows(rr.rtftable(p2))


# ------------------------------------------------- widths and text widths

def _short(nd, label=("a", "b"), pad=""):
    """A statistics table, every cell short, with `nd` data columns."""
    d = {"Param": [pad + v for v in label]}
    for i in range(nd):
        d[f"V{i + 1}"] = ["1", "2"]
    return d


# R test-tm-gaps-g5.R: "FT-TB3207 [FR-TB370]: Arial is one flat average width
# and the size scales it"
def test_tb3207_auto_col_widths_arial_flat_average_and_size():
    d = {"a": ["i" * 20], "b": ["W" * 20]}
    assert rr.auto_col_widths(d, font="Arial") == [2088, 2088]
    assert rr.auto_col_widths(d, font="Courier New") == [2454, 2454]
    assert rr.auto_col_widths(d, font="Courier") == [2454, 2454]
    assert rr.auto_col_widths(d, font="No Such Font") == [2454, 2454]
    assert rr.auto_col_widths(d) == [2454, 2454]
    # 18 pt (36 half-points) doubles the character width
    assert rr.auto_col_widths(d, font="Arial", font_size_half_points=36) == [3888, 3888]
    assert rr.auto_col_widths(d, font_size_half_points=36) == [4620, 4620]


# R test-tm-gaps-g5.R: "FT-TB3208 [FR-TB376]: default_col_widths is a named
# vector, smallest data column 1" (the cellx part; the values are
# test_default_col_widths.py::test_default_col_widths_matches_r)
def test_tb3208_default_widths_are_the_tables_own():
    d = {"Characteristic": ["Age (years)", "  Mean (SD)", "  Median"],
         "Placebo": ["", "75.2 (8.59)", "76.0"],
         "Active": ["", "74.4 (7.89)", "75.0"]}
    w = rr.default_col_widths(d)
    assert list(w) == list(d)
    assert all(isinstance(v, float) for v in w.values())
    assert min(list(w.values())[1:]) == 1
    none = _rows(rr.rtftable(d))[1]
    given = _rows(rr.rtftable(d, col_rel_width=list(w.values())))[1]
    assert _cellx(given) == _cellx(none)
    assert _cellx(none) == [4011, 6685, 9360]


# R test-tm-gaps-g5.R: "FT-TB3209 [FR-TB378]: row_title names the row-heading
# column by position or name"
def test_tb3209_row_title_by_position_or_name():
    d = {"Item": ["x", "y"], "Param": ["p", "q"], "V": ["1", "2"]}
    assert rr.default_col_widths(d) == {"Item": 1.5, "Param": 1, "V": 1}
    assert rr.default_col_widths(d, row_title=None) == {"Item": 1.5, "Param": 1, "V": 1}
    assert rr.default_col_widths(d, row_title=1) == {"Item": 1, "Param": 1.5, "V": 1}
    assert rr.default_col_widths(d, row_title="Param") == {"Item": 1, "Param": 1.5, "V": 1}


# R test-tm-gaps-g5.R: "FT-TB3210 [FR-TB381]: width_chars decides whether a
# long cell fits its share"
def test_tb3210_width_chars_decides_whether_a_cell_fits():
    d = {"Param": ["a", "b"], "V1": ["x" * 28, "y"], "V2": ["1", "2"]}
    # 120 characters: the 30 a cell needs fits its 34.3-character share
    assert rr.default_col_widths(d) == {"Param": 1.5, "V1": 1, "V2": 1}
    # 60 characters: the share is 17.1 and V1 is widened (25.7 : 25.7 : 8.6)
    assert rr.default_col_widths(d, width_chars=60) == {"Param": 3, "V1": 3, "V2": 1}


# R test-tm-gaps-g5.R: "FT-TB3211 [FR-TB383]: the row-heading width is its
# longest line + 2, capped by share"
def test_tb3211_row_heading_width_capped_by_share():
    def share(d):
        w = list(rr.default_col_widths(d, digits=8).values())
        return w[0] / sum(w)

    # six data columns: a 30-character heading takes 32 of the 120 characters
    assert share(_short(6, ("x" * 30, "y"))) == pytest.approx(32 / 120, abs=1e-6)
    # at most 40% ... 4 data columns: 48 of 120
    assert share(_short(4, ("x" * 100, "y"))) == pytest.approx(0.40, abs=1e-6)
    # less with many data columns: 0.40 - 0.02 * (10 - 4), and 20% at the least
    assert share(_short(10, ("x" * 100, "y"))) == pytest.approx(0.28, abs=1e-6)
    assert share(_short(20, ("x" * 100, "y"))) == pytest.approx(0.20, abs=1e-6)
    # 5 points more when the headings are indented
    assert share(_short(4, ("x" * 100, "y"), pad="  ")) == pytest.approx(0.45, abs=1e-6)
    # never less than 1.5 times a data column's share, and 60:40 with one data column
    assert list(rr.default_col_widths(_short(3), digits=8).values()) \
        == pytest.approx([1.5, 1, 1, 1])
    assert list(rr.default_col_widths(_short(1)).values()) == [1.5, 1]


# R test-tm-gaps-g5.R: "FT-TB3212 [FR-TB387]: every block of paginate_cols keeps
# each column's default width"
def test_tb3212_paginate_cols_blocks_keep_default_widths():
    d = {"Param": ["a", "b"], "V1": ["1", "2"], "V2": ["x" * 30, "y"],
         "V3": ["1", "2"], "V4": ["1", "2"], "V5": ["1", "2"]}
    dw = rr.default_col_widths(d, digits=8)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        pages = rr.paginate_cols(rr.rtftable(d), at=[2, 4])
    assert len(pages) == 3
    for p in pages:
        cols = p.column_names
        got = [w / p.col_rel_width[0] for w in p.col_rel_width]
        assert got == pytest.approx([dw[c] / dw[cols[0]] for c in cols], abs=1e-6)
    assert [c for p in pages for c in p.column_names] \
        == ["Param", "V1", "Param", "V2", "V3", "Param", "V4", "V5"]


# R test-tm-gaps-g5.R: "FT-TB3213 [FR-TB389]: text_width_in coerces to character
# and counts NA as empty" (a factor is R's own; None is R's NA)
def test_tb3213_text_width_in_coerces_and_counts_none_as_empty():
    one = 5.415 / 72   # one Courier New character at 9 pt, in inches
    assert rr.text_width_in([1, 12.5]) == pytest.approx([1 * one, 4 * one])
    assert rr.text_width_in([None, "ab"]) == pytest.approx([0, 2 * one])
    assert rr.text_width_in(None) == [0]


# R test-tm-gaps-g5.R: "FT-TB3214 [FR-TB390]: font names match whatever the case,
# spaces and hyphens"
def test_tb3214_font_names_match_whatever_the_case():
    arial = rr.text_width_in("abc", font="Arial")
    times = rr.text_width_in("abc", font="Times New Roman")
    courier = rr.text_width_in("abc", font="Courier New")
    assert arial != pytest.approx(times)
    assert arial != pytest.approx(courier)
    for f in ("Times-Roman", "TIMES", "times_new_roman", "Times"):
        assert rr.text_width_in("abc", font=f) == times
    for f in ("helvetica", "ARIAL", "Helvetica"):
        assert rr.text_width_in("abc", font=f) == arial
    for f in ("Courier", "courier_new", "COURIER-NEW"):
        assert rr.text_width_in("abc", font=f) == courier
    # None is the package's font
    rr.rtfreporter_options(font="Arial")
    assert rr.text_width_in("abc") == arial
    assert rr.text_width_in("abc", font=None) == arial
    rr.rtfreporter_options(font="Times New Roman")
    assert rr.text_width_in("abc") == times
    # the widths are R's (AFM metrics, #740)
    r = _json("text_width")
    for key, font, size in (("arial", "Arial", 18), ("times", "Times New Roman", 18),
                            ("courier", "Courier New", 18), ("arial_24", "Arial", 24)):
        assert rr.text_width_in(r["text"], font=font, font_size_half_points=size) \
            == pytest.approx(r[key], rel=1e-12, abs=1e-15)


# R test-tm-gaps-g5.R: "FT-TB3215 [FR-TB391]: an unknown font falls back to
# Courier New without a warning" (the value; the fallback is
# test_text_width.py::test_text_width_unknown_font_treated_as_courier)
def test_tb3215_unknown_font_no_warning():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        w = rr.text_width_in("abc", font="Comic Sans")
    assert w == pytest.approx([3 * 5.415 / 72])


# R test-tm-gaps-g5.R: "FT-TB3216 [FR-TB392]: the default size is 18 half-points
# (9 pt) and is in half-points"
def test_tb3216_default_size_is_18_half_points():
    assert rr.text_width_in("abc") == rr.text_width_in("abc", font_size_half_points=18)
    assert rr.text_width_in("abc") == pytest.approx([3 * 5.415 / 72])
    # 24 half-points = 12 pt: 7.22 pt a character
    assert rr.text_width_in("abc", font_size_half_points=24) == pytest.approx([3 * 7.22 / 72])


# R test-tm-gaps-g5.R: "FT-TB3217 [FR-TB542]: with no AFM file Arial is measured
# at the flat average"
def test_tb3217_no_afm_widths_arial_is_the_flat_average(monkeypatch):
    import rtfreporter.text_width as tw

    monkeypatch.setattr(tw, "_afm_widths", lambda family: None)
    # 3 characters of 6.0 * 9 / 12 = 4.5 pt each
    assert rr.text_width_in("abc", font="Arial") == pytest.approx([3 * 4.5 / 72])
    assert rr.text_width_in(["iii", "WWW"], font="Arial") == pytest.approx([3 * 4.5 / 72] * 2)


# ------------------------------------------------------------ style verbs

def _df():
    return {"Item": ["Age", "Sex", "Mean"], "A": ["1", "2", "3"], "B": ["4", "5", "6"],
            "C": ["7", "8", "9"]}


def _hdr_tbl():
    """A three-row header: a spanner over columns 2-3, a second row, the leaf labels."""
    hdr = rr.rtf_col_header(
        [rr.col_cell(0, ""), rr.col_cell(1, ""), rr.col_cell((2, 3), "Group")],
        [rr.col_cell(0, ""), rr.col_cell(1, ""), rr.col_cell((2, 3), "(N = 9)")],
        ["Item", "A", "B", "C"])
    return rr.rtftable(_df(), col_header=hdr)


def _flag_rows(x, flag):
    """Which body rows (0-based) carry a True flag in any column."""
    return [i for i, r in enumerate(x.cell_styles or [])
            if r and any(v is True for v in (r.get(flag) or []))]


# R test-tm-gaps-g5.R: "FT-TB3218 [FR-TB395]: style_body with rows = NULL styles
# every body row"
def test_tb3218_style_body_rows_none_styles_every_row():
    out = rr.style_body(rr.rtftable(_df()), bold=True)
    assert _flag_rows(out, "bold") == [0, 1, 2]
    for r in range(3):
        assert out.cell_styles[r]["bold"] == [True] * 4


# R test-tm-gaps-g5.R: "FT-TB3219 [FR-TB396]: rows of a multi-data-frame table are
# counted across all frames" (R's formula is a function here)
def test_tb3219_rows_counted_across_the_frames():
    d1 = {"g": ["a", "b"], "b": [1, 2]}
    d2 = {"g": ["c", "d", "e"], "b": [0, 3, None]}
    m = rr.rtftable([d1, d2])
    # the function is called on each frame in turn; b > 1 holds for row 2 of
    # the first frame and row 2 of the second (global row 4, 0-based 3); the
    # missing value of row 5 selects nothing
    out = rr.style_body(m, rows=lambda r: r["b"] is not None and r["b"] > 1, bold=True)
    assert _flag_rows(out, "bold") == [1, 3]
    assert _flag_rows(rr.style_body(m, rows=[2, 4], italic=True), "italic") == [2, 4]


# R test-tm-gaps-g5.R: "FT-TB3220 [FR-TB399]: cols are resolved against the final
# printed columns"
def test_tb3220_cols_resolved_against_printed_columns():
    d = {"Param": ["x", "x"], "Visit": ["V1", "V2"], "A": ["1", "2"], "B": ["3", "4"]}
    tbl = rr.as_rtftables(d, stub=rr.stub_spec(vars=["Param", "Visit"]))[0]
    assert tbl.column_names == ["Param / Visit", "A", "B"]
    out = rr.style_body(tbl, cols=["Param / Visit", 2], bold=True)
    assert out.cell_styles[0]["bold"] == [True, None, True]
    with pytest.raises(ValueError, match="column 'Param' not found"):
        rr.style_body(tbl, cols="Param", bold=True)
    # None is every column
    assert rr.style_body(tbl, bold=True).cell_styles[0]["bold"] == [True] * 3


# R test-tm-gaps-g5.R: "FT-TB3221 [FR-TB401]: italic is set and a NULL flag
# leaves an existing one"
def test_tb3221_italic_set_none_flag_keeps_existing():
    t0 = rr.rtftable(_df())
    t1 = rr.style_body(t0, rows=[1], bold=True)
    t2 = rr.style_body(t1, rows=[1], italic=True, bold=None)
    assert t2.cell_styles[1]["italic"] == [True] * 4
    assert t2.cell_styles[1]["bold"] == [True] * 4
    assert t2.cell_styles[0] is None
    t3 = rr.style_body(t2, rows=[1], underline=True)
    assert t3.cell_styles[1]["italic"] == [True] * 4
    assert t3.cell_styles[1]["underline"] == [True] * 4
    assert "\\b \\i Sex\\i0 \\b0 \\cell" in _rows(t2)[2]


# R test-tm-gaps-g5.R: "FT-TB3222 [FR-TB410]: a selection that matches no row
# returns the table unchanged"
def test_tb3222_no_matching_row_returns_the_table():
    tbl = rr.rtftable(_df())
    assert rr.style_body(tbl, rows=lambda r: r["Item"] == "nothing", bold=True) == tbl
    assert rr.style_body(tbl, rows=lambda d: [v == "zzz" for v in d["Item"]],
                         bold=True) == tbl
    assert rr.style_body(tbl, rows=[], bold=True) == tbl


# R test-tm-gaps-g5.R: "FT-TB3223 [FR-TB412]: style_body on a page list refuses
# integer and logical rows" (R's "or one-sided formula" is R's own)
def test_tb3223_page_list_refuses_positions_and_bools():
    t1 = rr.rtftable(_df())
    msg = ("`style_body()` on a page list cannot take integer/logical `rows` -- "
           "page-local row numbers are ambiguous across pages. Use a predicate "
           "function (evaluated per page), or style a single page directly.")
    with pytest.raises(ValueError) as e:
        rr.style_body([t1, t1], rows=[0], bold=True)
    assert str(e.value) == msg
    with pytest.raises(ValueError) as e:
        rr.style_body([t1, t1], rows=[True, False, True], bold=True)
    assert str(e.value) == msg
    with pytest.raises(TypeError) as e:
        rr.style_body([t1, _df()], rows=lambda r: True, bold=True)
    assert str(e.value) == ("`style_body()` on a list expects every element to be an "
                            "rtftable (as returned by as_rtftables()); element 2 is 'dict'.")


# R test-tm-gaps-g5.R: "FT-TB3224 [FR-TB414]: style_cols patches every column, or
# each page of a list"
def test_tb3224_style_cols_every_column_or_each_page():
    t1 = rr.rtftable(_df())
    all_bold = rr.style_cols(t1, bold=True)
    assert [s.bold for s in all_bold.col_spec] == [True] * 4
    assert [s.bold for s in t1.col_spec] == [False] * 4
    pages = rr.style_cols([t1, t1], cols=0, align="right")
    assert len(pages) == 2
    for p in pages:
        assert [s.align for s in p.col_spec] == ["right", "center", "center", "center"]


# R test-tm-gaps-g5.R: "FT-TB3225 [FR-TB415]: style_cols names a missing column
# and an out-of-range position"
def test_tb3225_style_cols_missing_column_and_out_of_range():
    t1 = rr.rtftable(_df())
    with pytest.raises(ValueError) as e:
        rr.style_cols(t1, cols="nope", bold=True)
    assert str(e.value) == "`style_cols(cols)` column 'nope' not found in the table."
    with pytest.raises(ValueError) as e:
        rr.style_cols(t1, cols=8, bold=True)
    assert str(e.value) == "`style_cols(cols)` index 8 out of range (0..3)."
    mixed = rr.style_cols(t1, cols=["A", 3], bold=True)
    assert [s.bold for s in mixed.col_spec] == [False, True, False, True]


# R test-tm-gaps-g5.R: "FT-TB3226 [FR-TB417]: style_cols names the align argument
# it rejects"
def test_tb3226_style_cols_names_the_align_argument():
    t1 = rr.rtftable(_df())
    with pytest.raises(ValueError) as e:
        rr.style_cols(t1, align="middle")
    assert str(e.value) == '`style_cols(align = )` must be "left", "center", or "right".'
    with pytest.raises(ValueError) as e:
        rr.style_cols(t1, header_align="middle")
    assert str(e.value) == \
        '`style_cols(header_align = )` must be "left", "center", or "right".'


# R test-tm-gaps-g5.R: "FT-TB3227 [FR-TB418]: style_cols sets body italic and
# underline and the header look"
def test_tb3227_style_cols_italic_underline_and_header_look():
    out = rr.style_cols(rr.rtftable(_df()), cols=1, italic=True, underline=True,
                        header_bold=True, header_italic=True)
    s = out.col_spec[1]
    assert s.italic and s.underline and s.header_bold and s.header_italic
    assert out.col_spec[2].italic is False
    assert out.col_spec[2].underline is False
    assert out.col_spec[2].header_bold is False
    assert "\\i \\ul 2\\ulnone \\i0 \\cell" in _rows(out)[2]


# R test-tm-gaps-g5.R: "FT-TB3228 [FR-TB420]: style_cols sets the body indent in
# twips and the colour"
def test_tb3228_style_cols_indent_and_colour():
    out = rr.style_cols(rr.rtftable(_df()), cols=1, indent_twips=120, color="#FF0000")
    assert out.col_spec[1].indent_twips == 120
    assert out.col_spec[1].color == "#FF0000"
    assert out.col_spec[2].indent_twips == 0
    rows = _rows(out)
    assert "\\qc\\li120\\ri0" in rows[2]
    assert "\\qc\\li0\\ri0 5\\cell" in rows[2]


# R test-tm-gaps-g5.R: "FT-TB3229 [FR-TB426]: style_header with row = NULL styles
# every header row"
def test_tb3229_style_header_row_none_styles_every_row():
    out = rr.style_header(_hdr_tbl(), bold=True)
    for r in (0, 1):
        assert all(c.bold for c in out.col_header[r].spans)
    # the leaf label row is styled through the columns
    assert [s.header_bold for s in out.col_spec] == [True] * 4
    # row = 1 touches only the second row
    one = rr.style_header(_hdr_tbl(), row=1, bold=True)
    assert not any(c.bold for c in one.col_header[0].spans)
    assert all(c.bold for c in one.col_header[1].spans)


# R test-tm-gaps-g5.R: "FT-TB3230 [FR-TB428]: style_header cols mix names and
# positions; spans intersect"
def test_tb3230_style_header_cols_names_positions_and_spans():
    t1 = _hdr_tbl()

    def bolds(x, r):
        return [c.bold for c in x.col_header[r].spans]

    # "A" is column 1, position 3 lies in the 2-3 span: the Item cell is untouched
    assert bolds(rr.style_header(t1, row=0, cols=["A", 3], bold=True), 0) == [False, True, True]
    # a position inside a span targets the spanning cell
    assert bolds(rr.style_header(t1, row=0, cols=3, bold=True), 0) == [False, False, True]
    # None is every column
    assert bolds(rr.style_header(t1, row=0, bold=True), 0) == [True, True, True]
    with pytest.raises(ValueError) as e:
        rr.style_header(t1, cols="x", bold=True)
    assert str(e.value) == "`style_header(cols)` column 'x' not found in the table."
    with pytest.raises(ValueError) as e:
        rr.style_header(t1, cols=8, bold=True)
    assert str(e.value) == "`style_header(cols)` index 8 out of range (0..3)."


# R test-tm-gaps-g5.R: "FT-TB3231 [FR-TB429]: several labels are recycled over the
# targeted cells in order"
def test_tb3231_labels_recycled_over_the_cells():
    t1 = rr.rtftable(_df(), col_header=["A1", "B1", "C1", "D1"])
    out = rr.style_header(t1, row=0, cols=[0, 1, 2], label=["X", "Y"])
    assert out.col_header[0].labels == ["X", "Y", "X", "D1"]
    out2 = rr.style_header(_hdr_tbl(), row=0, label=["X", "Y"])
    assert [c.label for c in out2.col_header[0].spans] == ["X", "Y", "X"]


# R test-tm-gaps-g5.R: "FT-TB3232 [FR-TB430]: border sides merge, a later call wins
# per side, none erases"
def test_tb3232_header_border_sides_merge():
    t1 = _hdr_tbl()
    b1 = rr.style_header(t1, row=1, cols=3, border=rr.rtf_border(top=True))
    b2 = rr.style_header(b1, row=1, cols=3, border=rr.rtf_border(bottom=True))
    cell = b2.col_header[1].spans[2]
    assert cell.border.top.style == "single"
    assert cell.border.bottom.style == "single"
    # the other side of a later call: top again overrides, bottom survives
    b3 = rr.style_header(b2, row=1, cols=3, border=rr.rtf_border(top="double"))
    cell3 = b3.col_header[1].spans[2]
    assert cell3.border.top.style == "double"
    assert cell3.border.bottom.style == "single"
    # "none" is an explicit no-line, not an unset side
    b4 = rr.style_header(b3, row=1, cols=3, border=rr.rtf_border(top="none"))
    assert b4.col_header[1].spans[2].border.top.style == "none"
    # the cell next to it is untouched
    assert b2.col_header[1].spans[1].border is None


# R test-tm-gaps-g5.R: "FT-TB3233 [FR-TB432]: style_header pins the message of
# each bad argument" (R's italic = NA has no Python value)
def test_tb3233_style_header_messages():
    t1 = rr.rtftable(_df())
    with pytest.raises(ValueError) as e:
        rr.style_header(t1, align="middle")
    assert str(e.value) == '`style_header(align = )` must be "left", "center", or "right".'
    with pytest.raises(TypeError) as e:
        rr.style_header(t1, border={"top": 1})
    assert str(e.value) == "`style_header(border = )` must be an rtf_border() object."
    with pytest.raises(ValueError) as e:
        rr.style_header(t1, bold="yes")
    assert str(e.value) == "`style_header(bold = )` must be TRUE or FALSE."


# R test-tm-gaps-g5.R: "FT-TB3234 [FR-TB436]: style_header on a table with no
# columns stops"
def test_tb3234_style_header_no_columns_stops():
    with pytest.raises(ValueError) as e:
        rr.style_header(rr.rtftable({}), bold=True)
    assert str(e.value) == "`style_header()`: this rtftable has no column header."


# R test-tm-gaps-g5.R: "FT-TB3235 [FR-TB438]: style_header warns with the valid
# arguments, a bad list stops" (the misspelt argument is a TypeError here,
# docs/r-differences.md)
def test_tb3235_style_header_bad_list_and_misspelt_argument():
    t1 = rr.rtftable(_df())
    with pytest.raises(TypeError, match="labl"):
        rr.style_header(t1, labl="x")
    with pytest.raises(TypeError) as e:
        rr.style_header([t1, _df()], bold=True)
    assert str(e.value) == ("`style_header()` on a list expects every element to be an "
                            "rtftable (as returned by as_rtftables()); element 2 is 'dict'.")


# ------------------------------------------------- style_zone and borders

_ZONES = ("header", "spanning", "body", "first_row", "last_row")


def _one():
    """One body row: no multi-row zone, so a zone border raises no warning."""
    return {"Item": ["a"], "A": ["1"], "B": ["2"]}


def _edge(style):
    return rr.rtf_border(bottom=rr.rtf_border_line(style))


# R test-tm-gaps-g5.R: "FT-TB3236 [FR-TB439]: style_zone merges onto an empty
# border and returns a copy"
def test_tb3236_style_zone_onto_an_empty_border():
    tbl = rr.rtftable(_one(), border="none")
    assert tbl.border is None
    out = rr.style_zone(tbl, body=rr.rtf_border(top=True))
    assert isinstance(out, rr.RtfTable)
    assert out.border.body.top == rr.rtf_border_line("single", 15)
    assert tbl.border is None                    # the original is unchanged
    # each zone lands on its own
    for z in _ZONES:
        o = rr.style_zone(tbl, **{z: _edge("dot")})
        assert getattr(o.border, z).bottom.style == "dot"
        for k in _ZONES:
            if k != z:
                assert getattr(o.border, k) is None


# R test-tm-gaps-g5.R: "FT-TB3237 [FR-TB439]: a NULL side keeps what was there,
# FALSE or none erases it"
def test_tb3237_none_side_keeps_false_or_none_erases():
    base = rr.style_zone(rr.rtftable(_one(), border="none"),
                         last_row=rr.rtf_border(top=True, bottom=True))
    kept = rr.style_zone(base, last_row=rr.rtf_border(top="double"))
    assert kept.border.last_row.top.style == "double"
    assert kept.border.last_row.bottom.style == "single"
    off = rr.style_zone(base, last_row=rr.rtf_border(bottom=False))
    assert off.border.last_row.bottom.style == "none"
    assert off.border.last_row.top.style == "single"
    off2 = rr.style_zone(base, last_row=rr.rtf_border(bottom="none"))
    assert off2.border.last_row.bottom.style == "none"
    # the table it was made from still has both rules
    assert base.border.last_row.bottom.style == "single"


# R test-tm-gaps-g5.R: "FT-TB3238 [FR-TB440]: a zone left NULL is untouched and no
# zone returns the table" (the other zones; the no-zone call is
# test_style_verbs.py::test_style_zone_merges_side_by_side)
def test_tb3238_zones_left_none_are_untouched():
    tbl = rr.style_zone(rr.rtftable(_one(), border="none"), spanning=_edge("dash"),
                        body=_edge("dot"), first_row=_edge("thick"), last_row=_edge("double"))
    assert rr.style_zone(tbl) == tbl
    out = rr.style_zone(tbl, header=_edge("single"))
    assert out.border.header.bottom.style == "single"
    for z in _ZONES[1:]:
        assert getattr(out.border, z) == getattr(tbl.border, z)
    assert [getattr(out.border, z).bottom.style for z in _ZONES[1:]] \
        == ["dash", "dot", "thick", "double"]


# ----------------------------------------------------- rtf_table_style

# R test-tm-gaps-g5.R: "FT-TB3242 [FR-TB449]: header_bold and header_italic
# default FALSE, non-TRUE is FALSE"
def test_tb3242_header_bold_italic_default_and_non_true():
    d = rr.rtf_table_style()
    assert d.header_bold is False and d.header_italic is False
    odd = rr.rtf_table_style(header_bold="yes", header_italic=1)
    assert odd.header_bold is False and odd.header_italic is False
    on = rr.rtf_table_style(header_bold=True, header_italic=True)
    assert on.header_bold is True and on.header_italic is True


# R test-tm-gaps-g5.R: "FT-TB3243 [FR-TB451]: bold, italic and underline style the
# data cells, default FALSE"
def test_tb3243_body_bold_italic_underline():
    d = {"Item": ["a"], "A": ["1"]}
    df = rr.rtf_table_style()
    assert (df.bold, df.italic, df.underline) == (False, False, False)
    odd = rr.rtf_table_style(bold="yes", italic=1, underline="TRUE")
    assert (odd.bold, odd.italic, odd.underline) == (False, False, False)
    tbl = rr.rtftable(d, style=rr.rtf_table_style(bold=True, italic=True, underline=True))
    for s in tbl.col_spec:
        assert (s.bold, s.italic, s.underline) == (True, True, True)
    assert "\\b \\i \\ul a\\ulnone \\i0 \\b0 \\cell" in _rows(tbl)[1]
    plain = rr.rtftable(d, style=df)
    for s in plain.col_spec:
        assert (s.bold, s.italic, s.underline) == (False, False, False)


def _ri(doc, text):
    """The \\ri of the cells of the row that holds `text`, in a document's RTF."""
    rtf = doc.generate_rtfreport()
    row = next(ln for ln in rtf.splitlines() if text in ln)
    return sorted(set(re.findall(r"\\ri[0-9]+", row)))


def _doc_of(tbl, **kw):
    return rr.rtf_config(rr.rtf_document().rtf_tables([tbl]), **kw)


# R test-tm-gaps-g5.R: "FT-TB3244 [FR-TB452]: the style's right padding is \\ri,
# NULL leaves the document's"
def test_tb3244_style_right_padding_and_none():
    d = {"Item": ["Zed"], "A": ["1"]}
    styled = rr.rtftable(d, style=rr.rtf_table_style(cell_padding_right_twips=77))
    assert styled.cell_padding_right_twips == 77
    assert _ri(rr.rtf_document().rtf_tables([styled]), "Zed") == ["\\ri77"]
    # None padding: the table carries none and the document's applies
    bare = rr.rtftable(d, style=rr.rtf_table_style())
    assert bare.cell_padding_right_twips is None
    assert bare.cell_padding_left_twips is None
    doc = _doc_of(bare, style=rr.rtf_style(cell_padding_right_twips=55))
    assert _ri(doc, "Zed") == ["\\ri55"]


# R test-tm-gaps-g5.R: "FT-TB3245 [FR-TB570]: padding cascades style, then
# rtf_style, then option, then 0"
def test_tb3245_padding_cascade():
    d = {"Item": ["Zed"], "A": ["1"]}
    # none set: 0
    assert _ri(_doc_of(rr.rtftable(d)), "Zed") == ["\\ri0"]
    # the option alone
    rr.rtfreporter_options(cell_padding_right_twips=9)
    assert _ri(_doc_of(rr.rtftable(d)), "Zed") == ["\\ri9"]
    # rtf_style beats the option
    assert _ri(_doc_of(rr.rtftable(d), style=rr.rtf_style(cell_padding_right_twips=33)),
               "Zed") == ["\\ri33"]
    # the table's style beats rtf_style, and the table's own argument beats its style
    tbl = rr.rtftable(d, style=rr.rtf_table_style(cell_padding_right_twips=44))
    assert _ri(_doc_of(tbl, style=rr.rtf_style(cell_padding_right_twips=33)), "Zed") \
        == ["\\ri44"]
    own = rr.rtftable(d, style=rr.rtf_table_style(cell_padding_right_twips=44),
                      cell_padding_right_twips=11)
    assert _ri(_doc_of(own, style=rr.rtf_style(cell_padding_right_twips=33)), "Zed") \
        == ["\\ri11"]
    # left padding too
    rr.rtfreporter_options(cell_padding_left_twips=8)
    rtf = _doc_of(rr.rtftable(d)).generate_rtfreport()
    assert "\\li8\\ri9" in next(ln for ln in rtf.splitlines() if "Zed" in ln)


# R test-tm-gaps-g5.R: "FT-TB3246 [FR-TB454]: printing a style lists zones,
# alignments and padding"
def test_tb3246_printing_a_style():
    b = rr.rtf_border(top=True)
    sty = rr.rtf_table_style(border_header=b, border_first_row=b, border_last_row=b,
                             header_bold=True, align="right", bold=True)
    assert str(sty).splitlines() == [
        "<rtf_table_style>",
        "  borders:",
        "    header    : <rtf_border>",
        "    spanning  : none",
        "    body      : none",
        "    first_row : <rtf_border>",
        "    last_row  : <rtf_border>",
        "  header_align : (inherit align)",
        "  header_bold  : TRUE",
        "  align        : right",
        "  bold         : TRUE",
        "  cell_padding : L=(default) R=(default)"]
    sty2 = rr.rtf_table_style(border_spanning=b, border_body=b, header_align="left",
                              cell_padding_left_twips=10, cell_padding_right_twips=20)
    out = str(sty2).splitlines()
    assert out[2:12] == [
        "    header    : none",
        "    spanning  : <rtf_border>",
        "    body      : <rtf_border>",
        "    first_row : none",
        "    last_row  : none",
        "  header_align : left",
        "  header_bold  : FALSE",
        "  align        : (per column)",
        "  bold         : FALSE",
        "  cell_padding : L=10 R=20"]


# R test-tm-gaps-g5.R: "FT-TB3247 [FR-TB455]: a style as border or style gives
# its five zones"
def test_tb3247_style_as_border_or_style_gives_five_zones():
    d = {"Item": ["a"], "A": ["1"]}
    dbl = rr.rtf_border(top="double", bottom="double")
    sty = rr.rtf_table_style(border_header=dbl, border_last_row=dbl)
    for tbl in (rr.rtftable(d, border=sty), rr.rtftable(d, style=sty)):
        assert tbl.border.header == dbl
        assert tbl.border.last_row == dbl
        assert tbl.border.spanning is None
        assert tbl.border.body is None
        assert tbl.border.first_row is None
    # all five zones

    def b(s):
        return rr.rtf_border(bottom=s)

    full = rr.rtf_table_style(border_header=b("single"), border_spanning=b("double"),
                              border_body=b("dot"), border_first_row=b("dash"),
                              border_last_row=b("thick"))
    t5 = rr.rtftable(d, style=full)
    assert {z: getattr(t5.border, z).bottom.style for z in _ZONES} == {
        "header": "single", "spanning": "double", "body": "dot",
        "first_row": "dash", "last_row": "thick"}


# R test-tm-gaps-g5.R: "FT-TB3248 [FR-TB456]: rtf_table_style_tfl is a header
# rule pair, new each call"
def test_tb3248_tfl_style_is_a_header_rule_pair_new_each_call():
    s = rr.rtf_table_style_tfl()
    assert isinstance(s, rr.TableStyle)
    line = rr.rtf_border_line("single", 15)
    assert s.border_header.top == line
    assert s.border_header.bottom == line
    assert s.border_header.top.color is None
    assert s.border_header.top.width == 15
    for z in ("border_spanning", "border_body", "border_first_row", "border_last_row"):
        assert getattr(s, z) is None
    assert s.header_bold is False
    assert s.header_align is None
    # a new object each time: changing one leaves the next call's as it was
    # (a TableStyle is frozen, so a change is a modified copy)
    import dataclasses

    with pytest.raises(dataclasses.FrozenInstanceError):
        s.header_bold = True
    changed = rr.rtf_table_style_with(s, header_bold=True)
    assert changed.header_bold is True
    fresh = rr.rtf_table_style_tfl()
    assert fresh.header_bold is False
    assert fresh.border_header.top.width == 15


# R test-tm-gaps-g5.R: "FT-TB3249 [FR-TB459]: rtf_table_style_tfl takes no
# argument" (R's "unused argument" is Python's TypeError)
def test_tb3249_tfl_style_takes_no_argument():
    with pytest.raises(TypeError):
        rr.rtf_table_style_tfl(header_bold=True)
    with pytest.raises(TypeError):
        rr.rtf_table_style_tfl(1)
    derived = rr.rtf_table_style_with(rr.rtf_table_style_tfl(), header_bold=True)
    assert derived.header_bold is True

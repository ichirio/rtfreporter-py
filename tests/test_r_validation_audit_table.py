"""R tests/testthat/test-validation-audit-table.R, ported (P5d batch d).

Each test names its R block.  The expected values are literal in the R test;
positions are 0-based here, R's blank_rows 0 / -1 are BEFORE_FIRST /
AFTER_LAST, and a page list has no names, so a page's name is its ``.name``
(the base name, as tests/test_r_paginate_names.py says).
"""

import re

import pytest

import rtfreporter as rr
from rtfreporter import AFTER_LAST, BEFORE_FIRST


def _rs(doc):
    return rr.generate_rtfreport(doc).replace("\r\n", "\n")


def _one(tbl, doc=None):
    return _rs(rr.rtf_tables(doc if doc is not None else rr.rtf_document(), [tbl]))


def _df():
    return {"g1": ["a", "b"], "g2": ["1", "2"], "g3": ["x", "y"]}


def _lines(s, txt):
    return [line for line in s.split("\n") if txt in line]


def _cellx(line):
    return [int(x) for x in re.findall(r"\\cellx([0-9]+)", line)]


def _raises(call, msg, exc=(TypeError, ValueError)):
    with pytest.raises(exc) as e:
        call()
    assert msg in str(e.value), str(e.value)


# R: FT-TB706 [FR-TB561]
def test_data_is_a_data_frame_or_a_list_of_data_frames_of_the_same_width():
    t1 = rr.rtftable(_df())
    assert t1.column_names == ["g1", "g2", "g3"] and t1.section_sizes is None
    m = rr.rtftable([_df(), {"g1": ["a"], "g2": ["1"], "g3": ["x"]}])
    assert len(m.section_sizes) == 2
    # each frame its own header; the widths shared
    s = _one(rr.rtftable([_df(), _df()], col_header=[["H1", "H2", "H3"], ["K1", "K2", "K3"]]))
    assert "H1" in s and "K3" in s
    assert _cellx(_lines(s, "H1")[0]) == _cellx(_lines(s, "K1")[0])
    # (R's "x" and list() are refused by Python's input check, in its words:
    # tests/test_inputs.py)
    _raises(lambda: rr.rtftable([_df(), "b"]), "`data[1]` must be a data frame")
    _raises(lambda: rr.rtftable([_df(), {"g1": ["a"], "g2": ["b"]}]),
            "All data frames in `data` must have the same number of columns.")


# R: FT-TB707 [FR-TB562]
def test_col_header_none_is_the_names_a_list_by_position_or_by_name():
    assert _lines(_one(rr.rtftable(_df())), "g1")
    assert rr.rtftable(_df(), col_header=["A", "B", "C"]).col_header[0].labels == ["A", "B", "C"]
    # named: order-independent (R's unnamed element that is a column name is a
    # dict key naming itself here)
    assert rr.rtftable(_df(), col_header={"g3": "G3", "g1": "G1"}).col_header[0].labels == \
        ["G1", "g2", "G3"]
    _raises(lambda: rr.rtftable(_df(), col_header={"zz": "Z"}),
            'col_header: unknown column name "zz".')


# R: FT-TB708 [FR-TB563]
def test_col_header_as_rows_spanning_rows_col_cell_by_name_and_per_frame():
    h = [[rr.col_cell(("g2", "g3"), "Drug A")], ["G1", "G2", "G3"]]
    t = rr.rtftable(_df(), col_header=h)
    assert len(t.col_header) == 2
    span = t.col_header[0].spans
    assert [c.label for c in span] == ["", "Drug A"]
    assert (span[1].start, span[1].end) == (1, 2)
    s = _one(t)
    # the rows top to bottom: the spanner, then the labels
    assert s.index("Drug A") < s.index("G2")
    # the legacy spanning row
    t2 = rr.rtftable(_df(), col_header=[[{"from": 0, "to": 1, "label": "AB"}], ["A", "B", "C"]])
    assert t2.col_header[0].spans[0].label == "AB"
    # multi-DF: one header per data frame
    m = rr.rtftable([_df(), _df()], col_header=[["A", "B", "C"], ["D", "E", "F"]])
    assert [[r.labels for r in hs] for hs in m.col_header_list] == \
        [[["A", "B", "C"]], [["D", "E", "F"]]]


# R: FT-TB709 [FR-TB564] (completes tests/test_header_alignment.py)
def test_col_header_align_follows_the_data_alignment():
    t = rr.rtftable(_df(), col_spec=[{"col": 1, "align": "right"}])
    assert [c.header_align for c in t.col_spec] == ["left", "right", "center"]
    assert "\\qr\\li0\\ri0 g2" in _one(t)
    _raises(lambda: rr.rtftable(_df(), col_header_align=["left", "right"]),
            "must have length 1 or 3")
    with pytest.raises((TypeError, ValueError), match="left.*center.*right"):
        rr.rtftable(_df(), col_header_align="justify")


# R: FT-TB710 [FR-TB565]
def test_col_spec_targets_a_column_by_index_or_name_and_styles_it():
    t = rr.rtftable(_df(), col_spec=[
        {"col": "g2", "align": "right", "bold": True, "italic": True, "underline": True,
         "indent_twips": 200, "color": "#FF0000"},
        {"col": 2, "header_align": "left", "header_bold": True, "header_italic": True}])
    cs = t.col_spec
    assert cs[1].align == "right"
    assert cs[1].bold and cs[1].italic and cs[1].underline
    assert (cs[2].header_align, cs[2].header_bold, cs[2].header_italic) == ("left", True, True)
    s = _one(t)
    # the colour is added to the colour table and written on the column's cells
    assert "\\red255\\green0\\blue0;" in s
    line = _lines(s, " 1\\")[0]
    assert "\\qr\\li200" in line
    assert all(x in line for x in ("\\b", "\\i", "\\ul", "\\cf"))
    _raises(lambda: rr.rtftable(_df(), col_spec="x"), "`col_spec` must be a list")
    _raises(lambda: rr.rtftable(_df(), col_spec=[{"align": "right"}]),
            "must be a list with a `col` key")
    _raises(lambda: rr.rtftable(_df(), col_spec=[{"col": "nope"}]), "not found in data")
    _raises(lambda: rr.rtftable(_df(), col_spec=[{"col": 4}]), "out of range")


# R: FT-TB711 [FR-TB566]
def test_border_tfl_rules_the_column_header_only_none_draws_nothing():
    df = {"A": ["r1", "r2", "r3"]}
    s = _one(rr.rtftable(df))
    hdr = _lines(s, " A\\cell")[0]
    assert "\\clbrdrt" in hdr and "\\clbrdrb" in hdr
    for r in ("r1", "r2", "r3"):
        assert "\\clbrdr" not in _lines(s, r + "\\cell")[0], r
    assert "\\clbrdr" not in _one(rr.rtftable(df, border="none"))


# R: FT-TB712 [FR-TB567] (completes tests/test_blank_rows.py)
def test_blank_rows_takes_positions_change_and_rule_specs_and_a_list():
    df = {"g": ["a", "a", "b", "b"], "v": [1, 2, 3, 4]}
    assert rr.rtftable(df, blank_rows=[BEFORE_FIRST, 1, AFTER_LAST]).blank_rows == [0, 2, 4]
    assert rr.rtftable(df, blank_rows=rr.blank_rows_by_change(
        "g", include_before_first=False, include_after_last=False)).blank_rows == [2]
    assert rr.rtftable(df, blank_rows=rr.blank_rows_by_rule(
        "g", "^b$", where="after")).blank_rows == [3, 4]
    # a list: the positions unioned
    assert rr.rtftable(df, blank_rows=[
        BEFORE_FIRST, rr.blank_rows_by_rule("g", "^b$", where="before"), [1, AFTER_LAST]
    ]).blank_rows == [0, 2, 3, 4]
    s = _one(rr.rtftable(df, blank_rows=[1]))
    assert len(re.findall(r"\\row", s)) == 6
    # multi-DF: positions only, applied to every frame
    m = [df, df]
    # (R's internal positions c(-1L, 1L): AFTER_LAST and after row 1)
    assert rr.rtftable(m, blank_rows=[0, AFTER_LAST]).blank_rows == [-1, 1]
    _raises(lambda: rr.rtftable(m, blank_rows=rr.blank_rows_by_change("g")),
            "In multi-DF mode, `blank_rows` must be")


def _right(**kw):
    line = _lines(_one(rr.rtftable(_df(), **kw)), "x\\cell")[0]
    return max(_cellx(line))


# R: FT-TB713 [FR-TB568] (completes tests/test_page.py)
def test_widths_size_the_columns():
    df = _df()
    x = _cellx(_lines(_one(rr.rtftable(df, col_rel_width=[2, 1, 1], table_width_twips=8000)),
                      "x\\cell")[0])
    assert [b - a for a, b in zip([0] + x, x, strict=False)] == [4000, 2000, 2000]
    x = _cellx(_lines(_one(rr.rtftable(df, col_rel_width=[2, 1, 1],
                                       column_widths_twips=[3000, 2000, 1000])), "x\\cell")[0])
    assert [b - a for a, b in zip([0] + x, x, strict=False)] == [3000, 2000, 1000]
    # table_width_pct is table_width_pct_of_writable * 100
    a = _cellx(_lines(_one(rr.rtftable(df, table_width_pct=50)), "x\\cell")[0])
    b = _cellx(_lines(_one(rr.rtftable(df, table_width_pct_of_writable=0.5)), "x\\cell")[0])
    assert a == b
    assert max(a) == 13680 // 2


# R: FT-TB991 [FR-TB568]
def test_table_width_twips_and_the_percentages_given_together():
    # the twips win over either percentage
    assert _right(table_width_twips=6000, table_width_pct=50) == 6000
    assert _right(table_width_twips=6000, table_width_pct_of_writable=0.5) == 6000
    assert _right(table_width_twips=6000, table_width_pct=50,
                  table_width_pct_of_writable=0.25) == 6000
    # of the two percentages, table_width_pct is the one used
    assert _right(table_width_pct=50, table_width_pct_of_writable=0.25) == 13680 // 2
    assert _right(table_width_pct_of_writable=0.25) == 13680 // 4


# R: FT-TB714 [FR-TB569]
def test_row_height_left_none_inherits_style_document_option_font():
    def h(s):
        return sorted({m for line in _lines(s, "x\\cell")
                       for m in re.findall(r"\\trrh-?[0-9]+", line)})

    df = _df()
    assert h(_one(rr.rtftable(df))) == ["\\trrh230"]
    assert h(_one(rr.rtftable(df, style=rr.rtf_table_style(row_height_twips=444)))) == \
        ["\\trrh444"]
    assert h(_one(rr.rtftable(df), rr.rtf_document(style=rr.rtf_style(row_height_twips=400)))) \
        == ["\\trrh400"]
    old = rr.rtfreporter_options(row_height_twips=333)
    try:
        assert h(_one(rr.rtftable(df))) == ["\\trrh333"]
    finally:
        rr.rtfreporter_options(**old)
    # the table's own wins over all of them
    assert h(_one(rr.rtftable(df, row_height_twips=500),
                  rr.rtf_document(style=rr.rtf_style(row_height_twips=400)))) == ["\\trrh500"]


# R: FT-TB715 [FR-TB570] (completes tests/test_cell_padding.py)
def test_left_and_right_padding_inherit_style_document_option():
    def line(s):
        return _lines(s, "x\\cell")[0]

    df = _df()
    st = rr.rtf_table_style(cell_padding_left_twips=11, cell_padding_right_twips=12)
    assert "\\li11\\ri12 x" in line(_one(rr.rtftable(df, style=st)))
    old = rr.rtfreporter_options(cell_padding_left_twips=88)
    try:
        assert "\\li88\\ri0 x" in line(_one(rr.rtftable(df)))
    finally:
        rr.rtfreporter_options(**old)


# R: FT-TB716 [FR-TB571] (completes tests/test_arg_checks_vs_r.py: a string,
# an NA and a vector are refused too, not only a negative number)
@pytest.mark.parametrize("a", ["row_height_twips", "header_row_height_twips",
                               "blank_row_height_twips", "cell_padding_left_twips",
                               "cell_padding_right_twips", "table_width_twips"])
def test_rtftables_twips_arguments_are_single_non_negative_integers(a):
    msg = f"`{a}` must be a single non-negative integer (twips) or None."
    for bad in ("a", -1, [1, 2], float("nan")):
        with pytest.raises((TypeError, ValueError)) as e:
            rr.rtftable(_df(), **{a: bad})
        assert str(e.value) == msg, (a, bad)
    t = rr.rtftable(_df(), row_height_twips=300, cell_padding_left_twips=0)
    assert (t.row_height_twips, t.cell_padding_left_twips) == (300, 0)


# R: FT-TB717 [FR-TB572]
def test_table_width_pct_of_writable_and_table_width_pct_ranges():
    for bad in (0, 2, "x", [0.2, 0.3], float("nan")):
        _raises(lambda bad=bad: rr.rtftable(_df(), table_width_pct_of_writable=bad),
                "`table_width_pct_of_writable` must be a number in (0, 1].")
    assert rr.rtftable(_df(), table_width_pct_of_writable=1).table_width_pct_of_writable == 1
    for bad in (0, 200, "x"):
        _raises(lambda bad=bad: rr.rtftable(_df(), table_width_pct=bad),
                "`table_width_pct` must be a number in (0, 100].")


# R: FT-TB718 [FR-TB573]
def test_rtftable_returns_a_table_rtf_tables_places_the_examples_render():
    assert isinstance(rr.rtftable({"Subject": ["001", "002"], "Age": [34, 45]}), rr.RtfTable)
    dm = {"Parameter": ["Age (years)", "  Mean (SD)", "  Median"],
          "Placebo": ["", "75.1 (8.2)", "76.0"], "Active": ["", "74.3 (7.9)", "75.0"]}
    tbl = rr.rtftable(dm, col_header=[[{"from": 1, "to": 2, "label": "Treatment",
                                        "underline": True}],
                                      ["Parameter", "Placebo", "Active"]],
                      col_spec=[{"col": 0, "align": "left"}], col_rel_width=[2, 1, 1],
                      border="tfl")
    doc = rr.rtf_section(rr.rtf_document(), page=1)
    s = _rs(rr.rtf_tables(doc, tbl, titles=["Table 14.1.1"]))
    assert "Treatment" in s and "Table 14.1.1" in s
    # the spanner over the two arms, the row-label column twice as wide
    x = _cellx(_lines(s, "76.0")[0])
    w = [b - a for a, b in zip([0] + x, x, strict=False)]
    assert w[0] / w[1] == pytest.approx(2, rel=0.01)


# R: FT-TB719 [FR-TB173]
def test_footnote_rows_left_aligned_with_no_rule_unless_rtf_footnotes_border():
    doc = rr.rtf_document()
    t1 = [rr.rtftable({"A": [1]})]
    s = _rs(rr.rtf_tables(doc, t1, footnotes=[["FNX", {"l": "FNL", "r": "FNR"}]]))
    line = _lines(s, "FNX")[0]
    assert "\\ql" in line and "brdr" not in line
    line = _lines(s, "FNL")[0]
    assert "\\qr" in line and "FNR" in line
    _raises(lambda: _rs(rr.rtf_tables(doc, t1, footnotes=[[{"text": "FNY"}]])),
            "A footnote row is a string or a named vector")
    s = _rs(rr.rtf_footnotes(rr.rtf_tables(doc, t1), "FNZ", border=rr.rtf_border(top=True)))
    assert "\\clbrdrt" in _lines(s, "FNZ")[0]
    # a list of length(tables) blocks, or of length 1 (one block for every page)
    two = rr.rtf_tables(doc, [t1[0], t1[0]], footnotes=[["ONE"], ["TWO"]])
    assert [p["footnote"] for p in two._pages] == [["ONE"], ["TWO"]]
    same = rr.rtf_tables(doc, [t1[0], t1[0]], footnotes=[["ONE"]])
    assert same._pages[1]["footnote"] == ["ONE"]
    assert rr.rtf_tables(doc, t1)._pages[0].get("footnote") is None


# R: FT-TB720 [FR-TB574]
def test_auto_title_writes_the_name_the_same_under_either_title_format():
    tl = {"Alpha": rr.rtftable({"x": [1]}), "Beta": rr.rtftable({"x": [2]})}

    def titles_of(fmt):
        s = _rs(rr.rtf_tables(rr.rtf_document(style=rr.rtf_style(title_format=fmt)), tl,
                              titles=[["TT"]], auto_title=True))
        return [re.sub(r".*\\b (.*)\\b0.*", r"\1", line)
                for line in s.split("\n") if re.search("TT|Alpha|Beta", line)]

    assert titles_of("text") == ["TT", "Alpha", "TT", "Beta"]
    assert titles_of("table") == titles_of("text")
    # with auto_section, the name goes in the section header too
    doc = rr.rtf_section(rr.rtf_document(), header=rr.rtf_header({"l": "HDR"}))
    s = _rs(rr.rtf_tables(doc, tl, auto_title=True, auto_section=True))
    hdr = [line for line in s.split("\n") if "{\\header" in line]
    assert len(hdr) == 2
    assert "Alpha" in hdr[0] and "Beta" in hdr[1]
    assert s.count("Alpha") == 2


# R: FT-TB721 [FR-TB124] (completes tests/test_r_paginate_names.py)
def test_max_rows_is_optional_for_by_value_and_ignored_by_none_and_rows():
    bv = {"g": ["A"] * 5 + ["B"] * 2, "v": list(range(1, 8))}
    p = rr.as_rtftables(bv, split="by_value", group_col="g", max_rows=2)
    assert [t.name for t in p] == ["A", "A", "A", "A", "B"]
    assert [t.nrows for t in p] == [2] * 5
    assert [t.name for t in rr.as_rtftables(bv, split="by_value", group_col="g")] == ["A", "B"]
    # ignored by "none" and "rows"
    assert len(rr.as_rtftables(bv, max_rows=2)) == 1
    assert len(rr.as_rtftables(bv, split="rows", split_rows=[3], max_rows=2)) == 2
    g = {"g": ["A", "A", "B", "B", "C", "C"], "v": list(range(1, 7))}
    for sp in ("group_safe", "group_force"):
        pg = rr.as_rtftables(g, split=sp, max_rows=4, group_col="g")
        assert [t.nrows for t in pg] == [4, 2], sp
        _raises(lambda sp=sp: rr.as_rtftables(g, split=sp, group_col="g"),
                f'`max_rows` is required when split = "{sp}".')


# R: FT-TB722 [FR-TB151]
def test_first_rows_with_split_by_value_stops():
    bv = {"g": ["A"] * 5 + ["B"] * 2, "v": list(range(1, 8))}
    _raises(lambda: rr.as_rtftables(bv, split="by_value", group_col="g", first_rows=2),
            '`first_rows` paginates by rows or groups: not split = "by_value".')


# R: FT-TB723 [FR-TB116]
def test_a_named_input_names_its_pages():
    df = {"x": [1, 2, 3, 4, 5, 6]}
    p = rr.as_rtftables({"X": df, "Y": {"x": [1, 2]}}, split="group_force", max_rows=3,
                        min_group_rows=0)
    assert [t.name for t in p] == ["X", "X", "Y"]
    # the tail is not part of the heading auto_title prints
    s = _rs(rr.rtf_tables(rr.rtf_document(), p, auto_title=True))
    assert "X...1" not in s
    assert s.count("\\b X\\b0") == 2


# R: FT-TB724 [FR-TB121 FR-TB126 FR-TB139] (completes tests/test_pagination.py)
def test_the_examples_of_as_rtftables_give_the_pages_they_say():
    df = {"Parameter": ["Age", "  Mean", "  SD", "Sex", "  F", "  M"],
          "Value": ["", "75.1", "8.2", "", "53%", "47%"]}
    assert len(rr.as_rtftables(df)) == 1

    def three(d, **kw):
        return [rr.Frame(d.column_names, d.rows[:3]), rr.Frame(d.column_names, d.rows[3:])]

    assert len(rr.as_rtftables(df, split=three)) == 2
    assert [t.nrows for t in rr.as_rtftables(df, split="group_force", max_rows=2)] == [2] * 4
    assert rr.as_rtftables(df, blank_rows=[2, AFTER_LAST])[0].blank_rows == [3, 6]


# R: FT-TB725 [FR-TB575]
def test_group_force_cuts_every_max_rows_where_group_safe_keeps_groups_whole():
    lab = [x for i in range(1, 11) for x in (f"G {i}", "  a", "  b", "  c")]
    g = {"lab": lab, "v": ["1"] * len(lab)}

    def pages(split):
        return rr.as_rtftables(g, split=split, max_rows=30, count_blank_rows=True,
                               blank_rows="between_groups", blank_row_first=True,
                               blank_row_end=True)

    assert [t.nrows + len(t.blank_rows) for t in pages("group_safe")] == [26, 26]
    p = pages("group_force")
    assert [t.nrows + len(t.blank_rows) for t in p] == [30, 24]
    # the sixth group is cut: page 2 opens with its continuation row
    assert p[1].rows[0][0] == "G 6 (Cont.)"


# R: FT-TB726 [FR-TB576]
def test_a_dropped_group_col_still_names_pages_and_hides_the_marker():
    gd = {"grp": ["G1", "G1", "G1", "G2"], "lab": ["a", "b", "c", "d"]}
    p = rr.as_rtftables(gd, split="by_value", group_col="grp", drop_cols="grp")
    assert [t.name for t in p] == ["G1", "G2"]
    assert p[0].column_names == ["lab"]
    p = rr.as_rtftables(gd, split="group_force", max_rows=2, group_col="grp",
                        group_by="value", drop_cols="grp", min_group_rows=0)
    assert p[1].column_names == ["lab"]
    assert not any("Cont." in str(r[0]) for t in p for r in t.rows)
    # on the visible column the marker shows
    gd2 = {"lab": gd["lab"], "grp": gd["grp"]}
    p = rr.as_rtftables(gd2, split="group_force", max_rows=2, group_col="grp",
                        group_by="value", min_group_rows=0)
    assert "(Cont.)" in p[1].rows[0][1]


# R: FT-TB754 [FR-TB139] (completes tests/test_xcheck_vs_r.py)
def test_after_last_puts_a_blank_after_the_bodys_last_row_on_the_last_page():
    df = {"x": [f"r{i}" for i in range(1, 6)]}
    assert rr.as_rtftables(df, blank_rows=[BEFORE_FIRST, AFTER_LAST])[0].blank_rows == [0, 5]
    p = rr.as_rtftables(df, split="rows", split_rows=[3], blank_rows=[AFTER_LAST])
    assert [t.blank_rows or None for t in p] == [None, [2]]
    rows = _one(p[1]).split("\n")
    i = next(k for k, line in enumerate(rows) if "r5\\cell" in line)
    assert "\\cell\\row" in rows[i + 1]


# R: FT-TB772 [FR-TB162]
def test_header_sep_splits_on_each_separator_as_literal_text():
    def hdr(nm, sep):
        df = dict(zip(nm, [["a"], ["1"], ["2"]], strict=False))
        return rr.as_rtftables(df, header_sep=sep)[0].col_header

    h = hdr(["id", "A\\Ex", "A\\Ey"], "\\E")
    assert len(h) == 2
    assert [c.label for c in h[0].spans] == ["", "A"]
    assert h[1].labels == ["id", "x", "y"]
    # regular-expression characters are literal; the longest separator wins
    h = hdr(["id", "A.|x", "A.|y"], [".", ".|"])
    assert [c.label for c in h[0].spans] == ["", "A"]
    assert h[1].labels == ["id", "x", "y"]

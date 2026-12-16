"""R tests/testthat/test-validation-tb.R, ported (P5d batch d).

Each test names its R block.  Positions are 0-based here (a message naming
one counts it so); R's ``TRUE`` / ``FALSE`` / ``NULL`` in a message are
``True`` / ``False`` / ``None`` except in the style verbs, whose messages
are R's own words.
"""

import re

import pytest

import rtfreporter as rr
from rtfreporter import borders


def _raises(call, msg, exc=(TypeError, ValueError)):
    with pytest.raises(exc) as e:
        call()
    assert msg in str(e.value), str(e.value)


def _rs(tbl):
    doc = rr.rtf_tables(rr.rtf_section(rr.rtf_document(), page=1), [tbl])
    return doc.generate_rtfreport().replace("\r\n", "\n")


def _body(tbl):
    """The table rows (R's .vg_body())."""
    return re.findall(r"\\trowd[^\n]*?\\row", _rs(tbl))


def _vg():
    return {"A": ["a1", "a2"], "B": ["b1", "b2"], "C": ["c1", "c2"]}


# R: FT-TB678 [FR-TB303 FR-TB314 FR-TB309]
def test_set_blank_rows_guards_and_a_plain_list_is_unioned():
    d = {"a": ["x", "y", "z"], "b": [1, 2, 3]}
    _raises(lambda: rr.set_blank_rows(d, blank_rows="between_groups", group_col="nope"),
            "`group_col` 'nope' not found in the table.")
    _raises(lambda: rr.set_blank_rows(d, blank_rows="between_groups", group_col=9),
            "`group_col` index 9 out of range (0..1).")
    # every entry's positions, duplicates dropped (R list(1L, c(1L, 2L)))
    assert rr.set_blank_rows(d, blank_rows=[[0], [0, 1]]).blank_rows == [0, 1]


# R: FT-TB679 [FR-TB322 FR-TB323]
def test_blank_rows_by_change_filled_and_auto():
    e = {"l": ["G1", None, "", "G2", ""], "v": [1, 2, 3, 4, 5]}
    filled = rr.set_blank_rows(e, blank_rows=rr.blank_rows_by_change("l", group_by="filled"))
    # None and "" are members of the group above: one blank, before G2
    # (R's 3: after the third row)
    assert filled.blank_rows == [2]
    auto = rr.set_blank_rows(e, blank_rows=rr.blank_rows_by_change("l", group_by="auto"))
    assert auto.blank_rows == [2]
    v = {"l": ["A", "A", "B", "B"], "v": [1, 2, 3, 4]}
    assert rr.set_blank_rows(v, blank_rows=rr.blank_rows_by_change("l", group_by="auto")).blank_rows \
        == rr.set_blank_rows(v, blank_rows=rr.blank_rows_by_change("l", group_by="value")).blank_rows


# R: FT-TB680 [FR-TB336 FR-TB337 FR-TB340]
def test_blank_rows_by_rule_after_and_the_first_and_last_row():
    f = {"l": ["Total", "a", "Total", "b"], "v": [1, 2, 3, 4]}
    after = rr.set_blank_rows(f, blank_rows=rr.blank_rows_by_rule("l", "^Total", where="after"))
    assert after.blank_rows == [0, 2]
    with pytest.raises(ValueError, match="should be one of"):
        rr.blank_rows_by_rule("l", "^Total", where="between")
    before = rr.set_blank_rows(f, blank_rows=rr.blank_rows_by_rule("l", "^Total", where="before"))
    assert before.blank_rows == [1]
    g = {"l": ["a", "Total", "b", "Total"], "v": [1, 2, 3, 4]}
    last = rr.set_blank_rows(g, blank_rows=rr.blank_rows_by_rule("l", "^Total", where="after"))
    assert last.blank_rows == [1]
    p = rr.as_rtftables(g, blank_rows=rr.blank_rows_by_rule("l", "^Total", where="after"))[0]
    assert 3 not in p.blank_rows


# R: FT-TB681 [FR-TB368 FR-TB373]
def test_auto_col_widths_adds_col_padding_twips():
    d = {"a": ["x" * 40], "b": ["y" * 60]}
    w0 = rr.auto_col_widths(d, col_padding_twips=0)
    w = rr.auto_col_widths(d)
    assert [a - b for a, b in zip(w, w0, strict=False)] == [288, 288]


# R: FT-TB682 [FR-TB377 FR-TB379 FR-TB380 FR-TB382 FR-TB385 FR-TB386]
def test_default_col_widths_guards_header_digits_and_cells():
    d = {"a": ["x", "y"], "b": [1, 2], "c": ["p", "q"]}
    _raises(lambda: rr.default_col_widths(d, row_title="x"),
            "`row_title` column(s) not found in data: x")
    _raises(lambda: rr.default_col_widths(d, row_title=9),
            "`row_title` indices must be within 0..2.")
    _raises(lambda: rr.default_col_widths(d, row_title=True),
            "`row_title` must be None, an integer vector, or column names.")
    k = {"a": ["l"], "b": ["x"], "c": ["y"]}

    def dcw(data, **kw):
        return rr.default_col_widths(data, **kw)

    long = dcw(k, col_header=["a", "Treatment_group_label_long", "c"], width_chars=30)
    assert long["b"] > dcw(k, width_chars=30)["b"]
    assert dcw(k, col_header=["a", "Treat group label long xx", "c"], width_chars=30) == \
        dcw(k, col_header=["a", "Treat", "c"], width_chars=30)
    assert dcw(k, col_header=[["x", "Treatment_group_label_long", "x"], ["a", "b", "c"]],
               width_chars=30) == dcw(k, col_header=["a", "b", "c"], width_chars=30)
    e = {"a": ["label"], "b": ["x" * 7], "c": ["y" * 11]}
    w1 = dcw(e)
    w3 = dcw(e, digits=3)
    assert all(round(v, 1) == v for v in w1.values())
    assert all(round(v, 3) == v for v in w3.values())
    # every cell is text, None is empty, a multi-line cell is its longest line
    assert dcw({"a": ["l", "l"], "b": [None, "abc"]}) == dcw({"a": ["l", "l"], "b": ["", "abc"]})
    assert dcw({"a": ["l"], "b": ["abc\nx"]}) == dcw({"a": ["l"], "b": ["abc"]})
    assert dcw({"a": ["l"], "b": [123]}) == dcw({"a": ["l"], "b": ["123"]})
    # no data column apart from the row headings, or an empty row_title: equal widths
    assert list(dcw({"a": ["x", "y"]}, row_title=0).values()) == [1]
    assert list(dcw(d, row_title=[]).values()) == [1, 1, 1]


# R: FT-TB683 [FR-TB399 FR-TB400 FR-TB402 FR-TB404 FR-TB407 FR-TB409]
def test_style_body_every_column_colour_and_guards():
    d = {"a": ["x", "y", "z"], "b": [1, 2, 3], "c": ["p", "q", "r"]}
    t = rr.rtftable(d)
    col = rr.style_body(t, rows=1, color="#FF0000")
    assert "\\red255\\green0\\blue0" in _rs(col)
    _raises(lambda: rr.style_body(t, cols="x"),
            "`style_body(cols)` column 'x' not found in the table.")
    _raises(lambda: rr.style_body(t, cols=9), "`style_body(cols)` index 9 out of range (0..2).")
    for a in ("bold", "italic", "underline"):
        _raises(lambda a=a: rr.style_body(t, **{a: "yes"}),
                f"`style_body({a} = )` must be TRUE or FALSE.")
    _raises(lambda: rr.style_body(t, align="middle"),
            '`style_body(align = )` must be "left", "center", or "right".')
    _raises(lambda: rr.style_body(t, border="single"),
            "`style_body(border = )` must be an rtf_border() object.")


# R: FT-TB684 [FR-TB419] (completes tests/test_parity_p1_vs_r.py)
@pytest.mark.parametrize("a", ["bold", "italic", "underline", "header_bold", "header_italic"])
def test_style_cols_refuses_a_flag_that_is_not_true_or_false(a):
    t = rr.rtftable({"a": [1], "b": [2]})
    _raises(lambda: rr.style_cols(t, cols=0, **{a: "yes"}),
            f"`style_cols({a} = )` must be TRUE or FALSE.")


# R: FT-TB685 [FR-TB441 FR-TB468 FR-TB470]
def test_style_zone_and_rtf_table_border_refuse_a_zone_that_is_not_a_border():
    t = rr.rtftable({"a": [1], "b": [2]})
    _raises(lambda: rr.style_zone(t, header="single"),
            "`style_zone(header = )` must be an rtf_border() object.")
    _raises(lambda: rr.style_zone(t, body="single"),
            "`style_zone(body = )` must be an rtf_border() object.")
    _raises(lambda: borders._rtf_table_border(outer="single"),
            "`outer` must be None or an rtf_border object (the table's four outermost edges).")
    _raises(lambda: borders._rtf_table_border(inside_h=rr.rtf_border(top=True)),
            "`inside_h` must be None or an rtf_border_line object.")


# R: FT-TB686 [FR-TB505]
def test_rtf_border_tfl_stops_with_rtf_border_lines_message():
    with pytest.raises(ValueError, match="should be one of"):
        borders._rtf_border_tfl(style="nope")
    _raises(lambda: borders._rtf_border_tfl(width=0), "`width` must be a positive integer (twips).")


# R: FT-TB687 [FR-TB453]
def test_rtf_table_style_row_height_twips_is_the_row_height():
    assert rr.rtf_table_style(row_height_twips=400).row_height_twips == 400
    assert rr.rtf_table_style().row_height_twips is None
    s = _rs(rr.rtftable({"a": [1], "b": [2]},
                        style=rr.rtf_table_style(row_height_twips=400)))
    assert "\\trrh400" in s


# R: FT-TB688 [FR-TB165]
def test_as_rtftables_border_and_style_reach_every_page():
    d = {"a": list("abcdef"), "b": [1, 2, 3, 4, 5, 6]}
    first3 = {"a": list("abc"), "b": [1, 2, 3]}
    default = rr.as_rtftables(d, max_rows=3, split="group_force")
    assert len(default) == 2
    tfl = rr.rtftable(first3, border="tfl")
    assert all(p.border == tfl.border for p in default)
    none = rr.as_rtftables(d, max_rows=3, split="group_force", border="none")
    assert all(p.border == rr.rtftable(first3, border="none").border for p in none)
    sty = rr.rtf_table_style(row_height_twips=400)
    for p in rr.as_rtftables(d, max_rows=3, split="group_force", style=sty):
        assert "\\trrh400" in _rs(p)


# R: FT-TB689 [FR-TB206]
def test_stub_cols_reads_the_values_as_text_a_missing_one_as_empty():
    d = {"g": ["A", "A", "B"], "l": [1, None, 3], "v": [1, 2, 3]}
    out = rr.stub_cols(d, vars=["g", "l"])
    lab = [r[0] for r in out.rows]
    assert all(isinstance(x, str) for x in lab)
    stripped = [x.strip("\u00a0 ") for x in lab]
    assert {"A", "B", "1", "3"} <= set(stripped)
    assert "None" not in stripped and "nan" not in stripped
    ch = {"g": ["A", "A", "B"], "l": ["1", "", "3"], "v": [1, 2, 3]}
    assert lab == [r[0] for r in rr.stub_cols(ch, vars=["g", "l"]).rows]


# R: FT-TB690 [FR-TB236]
def test_add_header_row_refuses_a_wrong_length_row_and_a_bad_position():
    t = rr.rtftable({"a": [1], "b": [2], "c": [3]})
    _raises(lambda: rr.add_header_row(t, ["A", "B"]),
            "`col_header` row 0 has 2 labels but the table has 3 columns")
    with pytest.raises(ValueError, match="should be one of"):
        rr.add_header_row(t, ["A", "B", "C"], position="middle")


# R: FT-IX025 [FR-IX340]
def test_rtf_border_side_named_wins_over_all_in_either_order():
    a = rr.rtf_border(all=rr.rtf_border_line("double"), top=rr.rtf_border_line("dot"))
    b = rr.rtf_border(top=rr.rtf_border_line("dot"), all=rr.rtf_border_line("double"))
    assert a == b
    assert a.top.style == "dot"
    for side in ("bottom", "left", "right"):
        assert getattr(a, side).style == "double"


# R: FT-TB696 [FR-TB547 FR-TB548 FR-TB549]
def test_row_title_table_width_pct_of_writable_and_table_align():
    assert "\\ql\\li0\\ri0 a1\\cell\\qc\\li0\\ri0 b1\\cell\\qc" in _body(rr.rtftable(_vg()))[1]
    assert "\\ql\\li0\\ri0 a1\\cell\\ql\\li0\\ri0 b1\\cell\\qc" in \
        _body(rr.rtftable(_vg(), row_title=[0, 1]))[1]
    assert "\\ql\\li0\\ri0 a1\\cell\\ql\\li0\\ri0 b1\\cell\\qc" in \
        _body(rr.rtftable(_vg(), row_title=["A", "B"]))[1]
    assert "\\cellx6840\\ql" in _body(rr.rtftable(_vg(), table_width_pct_of_writable=0.5))[1]
    assert "\\cellx13680\\ql" in _body(rr.rtftable(_vg()))[1]
    assert not any(re.search(r"\\trq[lcr]", r) for r in _body(rr.rtftable(_vg())))
    assert all("\\trqc" in r for r in _body(rr.rtftable(_vg(), table_align="center")))
    assert all("\\trqr" in r for r in _body(rr.rtftable(_vg(), table_align="right")))
    _raises(lambda: rr.rtftable(_vg(), table_align="middle"),
            "`table_align` must be 'left', 'center', or 'right'.")


# R: FT-TB697 [FR-TB550 FR-TB551 FR-TB558]
def test_the_tables_own_font_size_font_and_markup():
    r = _body(rr.rtftable(_vg(), font_size_half_points=24))[1]
    assert "\\trrh290" in r and "\\fs24 a1\\cell" in r
    assert "\\fs" not in _body(rr.rtftable(_vg()))[1]
    assert "{\\f1\\fnil\\fcharset0 Arial;}" in _rs(rr.rtftable(_vg(), font="Arial"))
    assert "\\f1 a1\\cell" in _body(rr.rtftable(_vg(), font="Arial"))[1]
    d = {"A": ["x >= 1"], "B": ["y^{2}"]}
    assert "x >= 1\\cell\\qc\\li0\\ri0 y{\\super 2}\\cell" in _body(rr.rtftable(d))[1]
    assert "x \\u8805? 1\\cell\\qc\\li0\\ri0 y^\\{2\\}\\cell" in \
        _body(rr.rtftable(d, markup="relational"))[1]
    assert "x >= 1\\cell\\qc\\li0\\ri0 y^\\{2\\}\\cell" in _body(rr.rtftable(d, markup="none"))[1]


# R: FT-TB698 [FR-TB552 FR-TB553 FR-TB554 FR-TB555]
def test_exact_row_heights_header_and_blank_heights_and_cell_valign():
    assert all(r.startswith("\\trowd\\trrh-230")
               for r in _body(rr.rtftable(_vg(), row_height_exact=True)))
    assert all(r.startswith("\\trowd\\trrh230") for r in _body(rr.rtftable(_vg())))
    r = _body(rr.rtftable(_vg(), header_row_height_twips=400))
    assert r[0].startswith("\\trowd\\trrh400") and r[1].startswith("\\trowd\\trrh230")
    r = _body(rr.rtftable(_vg(), blank_rows=[0], blank_row_height_twips=111))
    assert r[2] == "\\trowd\\trgaph0\\trleft0\\trrh111\\clvertalb\\cellx13680 \\cell\\row"
    assert r[1].startswith("\\trowd\\trrh230")
    r = _body(rr.rtftable(_vg(), blank_rows=[0]))
    assert r[2].startswith("\\trowd\\trgaph0\\trleft0\\trrh230")
    assert "\\clvertalb\\cellx" in _body(rr.rtftable(_vg()))[1]
    assert "\\clvertalt\\cellx" in _body(rr.rtftable(_vg(), cell_valign="top"))[1]
    assert "\\clvertalc\\cellx" in _body(rr.rtftable(_vg(), cell_valign="center"))[1]
    _raises(lambda: rr.rtftable(_vg(), cell_valign="middle"),
            "`cell_valign` must be 'top', 'center', or 'bottom'.")


# R: FT-TB699 [FR-TB556 FR-TB557] (completes tests/test_r_blank_row_normalize.py)
def test_cell_styles_override_single_cells():
    r = _body(rr.rtftable(_vg(), cell_styles=[{"bold": [None, True, None]}, None]))
    assert "a1\\cell\\qc\\li0\\ri0 \\b b1\\b0 \\cell\\qc\\li0\\ri0 c1\\cell" in r[1]
    assert "\\b " not in r[2]


# R: FT-TB700 [FR-TB559] (completes tests/test_r_print_methods.py::test_ascii_fallback:
# this table's first line, and the box rule when the option is off)
def test_print_ascii_prints_an_rtftable_with_ascii_rules():
    t = rr.rtftable({"A": ["a1", "a2"], "B": ["b1", "b2"]})
    old = rr.rtfreporter_options(print_ascii=True)
    try:
        out = str(t).split("\n")
        assert out[0] == "------"
        assert all(re.fullmatch(r"[ -~]*", line) for line in out)
        rr.rtfreporter_options(print_ascii=False)
        assert str(t).split("\n")[0] == "─" * 6
    finally:
        rr.rtfreporter_options(**old)

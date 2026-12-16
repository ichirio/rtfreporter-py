"""Port of R tests/testthat/test-tm-thicken-10.R (area TB: the table
builders and verbs -- default_col_widths(), text_width_in(), style_body(),
style_cols(), style_header(), style_zone(), rtf_table_style(), rtf_border(),
rtf_border_line(), col_cell(), rtftable() widths and padding): one test per
R block, named after it.

Python positions are 0-based where R's are 1-based.  R's one-sided formula
``rows = ~ expr`` is a Python function of the body (the R predicate form).
"""

import inspect
import re

import pytest

import rtfreporter as rr
from rtfreporter.render import render_rtftable


def _render(tb, width=9360):
    return render_rtftable(tb, width)


def _widths(tb, width=9360):
    """R .t10_widths(): the cell widths of every rendered row with \\cellx marks."""
    out = []
    for line in _render(tb, width):
        x = [int(v) for v in re.findall(r"cellx([0-9]+)", line)]
        if x:
            out.append([b - a for a, b in zip([0] + x[:-1], x)])
    return out


def _short(nd, label=("a", "b"), pad=""):
    d = {"Param": [pad + lb for lb in label]}
    for i in range(nd):
        d[f"V{i + 1}"] = ["1", "2"]
    return d


def _rtf(x):
    """R .t10_rtf(): the lines of the RTF document of one table or a list of pages."""
    pages = [x] if isinstance(x, rr.RtfTable) else list(x)
    return rr.rtf_tables(rr.rtf_document(), pages).generate_rtfreport().split("\n")


def _row(rtf, txt):
    """R .t10_row(): the first table row that holds `txt` as a whole cell."""
    hits = [ln for ln in rtf if "trowd" in ln and f" {txt}\\" in ln]
    return hits[0] if hits else None


def _flag_rows(x, flag):
    """R .t10_flag_rows(), 0-based: the body rows with `flag` on any cell."""
    return [i for i, r in enumerate(x.cell_styles or [])
            if r and any(v is True for v in (r.get(flag) or []))]


def _df():
    return {"Item": ["Age", "Sex", "Mean", "Max"], "A": ["1", "2", "3", "4"],
            "B": ["5", "6", "7", "8"]}


def _tb2():
    return {"Item": ["Age", "Sex"], "A": ["1", "2"], "B": ["4", "5"]}


def _cidx(rtf, hex_):
    """R .t10_cidx(): the colour-table index of "#RRGGBB" (1 = first after auto)."""
    line = next(ln for ln in rtf if "\\colortbl" in ln)
    ents = re.sub(r"^\{\\colortbl;", "", re.sub(r"\}$", "", line)).split(";")
    v = [int(hex_[i:i + 2], 16) for i in (1, 3, 5)]
    key = f"\\red{v[0]}\\green{v[1]}\\blue{v[2]}"
    return ents.index(key) + 1 if key in ents else None


def _err(fn, *a, **kw):
    with pytest.raises((ValueError, TypeError)) as e:
        fn(*a, **kw)
    return str(e.value)


# ---- default_col_widths(), text_width_in() ---------------------------------------

# R: FT-TB6001 [FR-TB376] (the plan_columns(widths = ) part is the ARD layer:
# out of scope)
def test_default_col_widths_named_and_used_by_rtftable():
    d = {"Characteristic": ["Age (years)", "  Mean (SD)", "  Median"],
         "Placebo": ["", "75.2 (8.59)", "76.0"], "Active": ["", "74.4 (7.89)", "75.0"]}
    w = rr.default_col_widths(d)
    assert isinstance(w, dict)
    assert all(isinstance(v, float) for v in w.values())
    assert list(w) == list(d)
    assert len(w) == 3
    assert min(list(w.values())[1:]) == 1
    w6 = list(rr.default_col_widths(d, digits=6).values())
    wv = list(w.values())
    assert w6[0] / w6[1] == pytest.approx(wv[0] / wv[1], rel=0.05)
    none = _widths(rr.rtftable(d))
    given = _widths(rr.rtftable(d, col_rel_width=w))
    assert none == given
    assert sum(none[0]) == 9360
    assert [sum(none[0][:k + 1]) for k in range(3)] == [4011, 6685, 9360]


# R: FT-TB6002 [FR-TB383]
def test_row_heading_share():
    def share(d):
        w = list(rr.default_col_widths(d, digits=8).values())
        return w[0] / sum(w)
    x = "x"
    assert share(_short(6, (x * 30, "y"))) == pytest.approx(32 / 120, abs=1e-6)
    assert share(_short(6, (x * 30 + "\n" + "y" * 5, "y"))) == pytest.approx(32 / 120, abs=1e-6)
    assert share(_short(6, (x * 26, "y"))) == pytest.approx(28 / 120, abs=1e-6)
    assert share(_short(4, (x * 100, "y"))) == pytest.approx(0.40, abs=1e-6)
    assert share(_short(10, (x * 100, "y"))) == pytest.approx(0.28, abs=1e-6)
    assert share(_short(20, (x * 100, "y"))) == pytest.approx(0.20, abs=1e-6)
    assert share(_short(4, (x * 100, "y"), pad="  ")) == pytest.approx(0.45, abs=1e-6)
    assert list(rr.default_col_widths(_short(3), digits=8).values()) == [1.5, 1, 1, 1]
    assert share(_short(2, (x * 100, "y"))) == pytest.approx(3 / 7, abs=1e-6)
    assert list(rr.default_col_widths(_short(2, (x * 100, "y")), digits=8).values()) == [
        1.5, 1, 1]
    assert list(rr.default_col_widths(_short(1)).values()) == [1.5, 1]


# R: FT-TB6003 [FR-TB387] (`at` 0-based)
def test_paginate_cols_blocks_keep_default_widths():
    d = {"Param": ["a", "b"], "V1": ["1", "2"], "V2": ["x" * 30, "y"], "V3": ["1", "2"],
         "V4": ["1", "2"], "V5": ["1", "2"]}
    dw = rr.default_col_widths(d, digits=8)
    with pytest.warns(Warning):
        pages = rr.paginate_cols(rr.rtftable(d), at=[2, 4])
    assert len(pages) == 3
    assert [p.column_names for p in pages] == [["Param", "V1"], ["Param", "V2", "V3"],
                                               ["Param", "V4", "V5"]]
    for p in pages:
        cols = p.column_names
        rel = [w / p.col_rel_width[0] for w in p.col_rel_width]
        want = [dw[c] / dw[cols[0]] for c in cols]
        assert rel == pytest.approx(want, abs=1e-6)
        r = _widths(p)[0]
        assert all(abs(a / r[0] - b) < 0.01 for a, b in zip(r, want))
    assert pages[1].col_rel_width[1] > pages[1].col_rel_width[2]


# R: FT-TB6004 [FR-TB388]
def test_text_width_in_per_character():
    out = rr.text_width_in(["hello", "w", None, ""])
    assert all(isinstance(v, float) for v in out)
    assert len(out) == 4
    assert out[2:] == [0, 0]
    one = rr.text_width_in("a")[0]
    assert rr.text_width_in("hello")[0] == pytest.approx(5 * one, abs=1e-10)
    assert rr.text_width_in("WiW. ")[0] == pytest.approx(5 * one, abs=1e-10)
    assert rr.text_width_in("iiii") == rr.text_width_in("WWWW")

    def ar(x):
        return rr.text_width_in(x, font="Arial", font_size_half_points=24)
    assert ar("iWn")[0] == pytest.approx((222 + 944 + 556) / 1000 * 12 / 72)
    assert ar("iWn")[0] == pytest.approx(ar("i")[0] + ar("W")[0] + ar("n")[0])
    assert ar(["i", "W", "iW"]) == pytest.approx([v / 1000 * 12 / 72 for v in (222, 944, 1166)])

    def tr(x):
        return rr.text_width_in(x, font="Times New Roman", font_size_half_points=24)
    assert tr("iWn")[0] == pytest.approx((278 + 944 + 500) / 1000 * 12 / 72)
    assert tr("iWn")[0] == pytest.approx(tr("i")[0] + tr("W")[0] + tr("n")[0])
    assert len(tr(["a", "bb", "ccc"])) == 3


# ---- style_body(), style_cols() ----------------------------------------------------

# R: FT-TB6005 [FR-TB395]
def test_style_body_rows_forms():
    t0 = rr.rtftable(_df())
    assert _flag_rows(rr.style_body(t0, bold=True), "bold") == [0, 1, 2, 3]
    assert _flag_rows(rr.style_body(t0, rows=None, bold=True), "bold") == [0, 1, 2, 3]
    assert _flag_rows(rr.style_body(t0, rows=[3, 1], bold=True), "bold") == [1, 3]
    assert _flag_rows(rr.style_body(t0, rows=[True, False, False, True], bold=True),
                      "bold") == [0, 3]
    assert _flag_rows(rr.style_body(t0, rows=lambda d: [float(a) > 2 for a in d["A"]],
                                    bold=True), "bold") == [2, 3]
    f = rr.style_body(t0, rows=lambda r: r["Item"] == "Mean", bold=True)
    assert _flag_rows(f, "bold") == [2]
    rtf = _rtf(f)
    assert "\\b Mean\\b0 " in _row(rtf, "Mean")
    assert "\\b " not in _row(rtf, "Age")


# R: FT-TB6006 [FR-TB396]
def test_style_body_rows_on_several_frames():
    d1 = {"g": ["a", "b"], "b": [1.0, 2.0]}
    d2 = {"g": ["c", "d", "e"], "b": [0.0, 3.0, None]}
    m = rr.rtftable([d1, d2])
    assert _flag_rows(rr.style_body(m, rows=[2, 4], italic=True), "italic") == [2, 4]

    def is_max(d):
        b = list(d["b"])
        mx = max(v for v in b if v is not None and v == v)
        return [v == mx for v in b]
    assert _flag_rows(rr.style_body(m, rows=is_max, bold=True), "bold") == [1, 3]
    assert _flag_rows(rr.style_body(m, rows=lambda r: r["b"] is not None and r["b"] > 0,
                                    bold=True), "bold") == [0, 1, 3]
    assert "positions must be in 0..4" in _err(rr.style_body, m, rows=5, bold=True)
    assert _flag_rows(rr.style_body(m, rows=4, bold=True), "bold") == [4]


# R: FT-TB6007 [FR-TB399]
def test_style_body_cols_against_printed_columns():
    d = {"Param": ["x", "x"], "Visit": ["V1", "V2"], "A": ["1", "2"], "B": ["3", "4"]}
    tbl = rr.as_rtftables(d, stub=rr.stub_spec(vars=["Param", "Visit"]))[0]
    assert tbl.column_names == ["Param / Visit", "A", "B"]
    assert rr.style_body(tbl, bold=True).cell_styles[0]["bold"] == [True] * 3
    assert rr.style_body(tbl, cols=None, bold=True).cell_styles[0]["bold"] == [True] * 3
    out = rr.style_body(tbl, rows=0, cols=["Param / Visit", 2], bold=True)
    assert out.cell_styles[0]["bold"] == [True, None, True]
    assert out.cell_styles[1] is None
    assert _err(rr.style_body, tbl, cols="Param", bold=True) == (
        "`style_body(cols)` column 'Param' not found in the table.")
    assert _err(rr.style_body, tbl, cols=3, bold=True) == (
        "`style_body(cols)` index 3 out of range (0..2).")
    row = _row(_rtf(out), "x")
    assert row is not None
    assert row.count("\\b ") == 2


# R: FT-TB6008 [FR-TB401]
def test_style_body_flags():
    t0 = rr.rtftable(_df())
    t1 = rr.style_body(t0, rows=1, cols=1, bold=True, italic=True, underline=True)
    cs = t1.cell_styles[1]
    assert cs["bold"] == [None, True, None]
    assert cs["italic"] == [None, True, None]
    assert cs["underline"] == [None, True, None]
    assert t1.cell_styles[0] is None
    assert "\\b \\i \\ul 2\\ulnone \\i0 \\b0 " in _row(_rtf(t1), "2")
    t2 = rr.style_body(t1, rows=1, cols=1, italic=False)
    assert t2.cell_styles[1]["bold"] == [None, True, None]
    assert t2.cell_styles[1]["underline"] == [None, True, None]
    assert t2.cell_styles[1]["italic"] == [None, False, None]
    assert rr.style_body(t0, rows=1, align="left").cell_styles[1].get("bold") is None
    assert "\\b " not in _row(_rtf(t1), "Age")


# R: FT-TB6009 [FR-TB405] (R's internal .cell_shading_cmd() has no Python form)
def test_style_body_background():
    d = {"Item": ["Age", "Sex"], "A": ["1", "2"]}
    assert not any("clcbpat" in ln for ln in _rtf(rr.rtftable(d)))
    rtf = _rtf(rr.style_body(rr.rtftable(d), rows=1, background="#123456"))
    assert any("\\red18\\green52\\blue86;" in ln for ln in rtf)
    assert _row(rtf, "Sex").count("clcbpat3") == 2
    assert "clcbpat" not in _row(rtf, "Age")
    t2 = rr.style_body(rr.style_cols(rr.rtftable(d), cols="A", background="#EFEFEF"),
                       rows=1, cols="A", background="#F8D7DA")
    rtf2 = _rtf(t2)
    assert any("\\red239\\green239\\blue239;\\red248\\green215\\blue218;" in ln for ln in rtf2)
    assert "clcbpat3" in _row(rtf2, "Age")
    assert "clcbpat4" in _row(rtf2, "Sex")
    assert "clcbpat3" not in _row(rtf2, "Sex")
    for bg in ("", None):
        rtf3 = _rtf(rr.style_body(rr.rtftable(d), rows=1, background=bg))
        assert not any("clcbpat" in ln for ln in rtf3)
        assert any("{\\colortbl;\\red0\\green0\\blue0;\\red255\\green255\\blue255;}" in ln
                   for ln in rtf3)


# R: FT-TB6010 [FR-TB410]
def test_style_body_drop_cols_and_empty_selection():
    df = {"Item": ["Age", "Sex"], "A": ["1", "2"], "B": ["3", "4"], "C": ["5", "6"]}
    b = rr.rtf_border(bottom=rr.rtf_border_line("double"))
    styles = [{"align": ["right", "left", None, "center"], "border": [None, b, None, None]},
              None]
    p3 = rr.as_rtftables(df, drop_cols=2, cell_styles=styles)[0]
    assert p3.column_names == ["Item", "A", "C"]
    assert p3.cell_styles[0]["align"] == ["right", "left", "center"]
    assert len(p3.cell_styles[0]["border"]) == 3
    assert p3.cell_styles[0]["border"][1].bottom.style == "double"
    assert p3.cell_styles[0]["border"][0] is None
    p1 = rr.as_rtftables(df, drop_cols=0, cell_styles=styles)[0]
    assert p1.column_names == ["A", "B", "C"]
    assert p1.cell_styles[0]["align"] == ["left", None, "center"]
    assert p1.cell_styles[0]["border"][0].bottom.style == "double"
    row = _row(_rtf(p1), "1")
    assert "\\clbrdrb\\brdrdb" in row
    assert "\\ql\\li0\\ri0 1\\cell" in row
    tbl = rr.rtftable(_df())
    for rows in (lambda r: r["Item"] == "nothing", lambda d: [i == "zzz" for i in d["Item"]],
                 [], [False] * 4):
        assert vars(rr.style_body(tbl, rows=rows, bold=True)) == vars(tbl)


# R: FT-TB6011 [FR-TB411]
def test_style_body_on_a_list_of_pages():
    df = {"Item": ["a", "b", "c", "d"], "A": [1, 2, 3, 4]}
    pages = rr.as_rtftables(df, split="group_force", max_rows=2)
    assert len(pages) == 2
    f = rr.style_body(pages, rows=lambda r: r["Item"] == "c", bold=True)
    assert len(f) == 2
    assert f[0].cell_styles is None
    assert _flag_rows(f[1], "bold") == [0]
    p = rr.style_body(pages, rows=lambda d: [a > 1 for a in d["A"]], italic=True)
    assert _flag_rows(p[0], "italic") == [1]
    assert _flag_rows(p[1], "italic") == [0, 1]
    a = rr.style_body(pages, bold=True)
    assert [len(_flag_rows(x, "bold")) for x in a] == [2, 2]
    for rows in (0, [True, False], [0, 1]):
        assert "ambiguous" in _err(rr.style_body, pages, rows=rows, bold=True)


# R: FT-TB6012 [FR-TB414]
def test_style_cols_patches_a_copy():
    t1 = rr.rtftable(_tb2())

    def bolds(x):
        return [s.bold for s in x.col_spec]
    one = rr.style_cols(t1, cols="A", bold=True)
    assert bolds(one) == [False, True, False]
    assert bolds(rr.style_cols(t1, bold=True)) == [True] * 3
    assert bolds(rr.style_cols(t1, cols=None, bold=True)) == [True] * 3
    assert bolds(t1) == [False] * 3
    assert isinstance(one, rr.RtfTable)
    assert one.col_spec[0] == t1.col_spec[0]
    assert one.col_spec[2] == t1.col_spec[2]
    rtf = _rtf(one)
    assert "\\b 1\\b0 " in _row(rtf, "1")
    assert "\\b Age" not in _row(rtf, "Age")
    assert "\\b 4" not in _row(rtf, "Age")
    a, b = rr.rtftable(_tb2()), rr.rtftable(_tb2())
    a.name, b.name = "p1", "p2"
    out = rr.style_cols([a, b], cols=0, align="right")
    assert [p.name for p in out] == ["p1", "p2"]
    for p in out:
        assert [s.align for s in p.col_spec] == ["right", "center", "center"]
    assert [s.align for s in t1.col_spec] == ["left", "center", "center"]


# R: FT-TB6013 [FR-TB415]
def test_style_cols_cols_forms():
    t1 = rr.rtftable(_tb2())

    def bolds(x):
        return [s.bold for s in x.col_spec]
    assert bolds(rr.style_cols(t1, cols="B", bold=True)) == [False, False, True]
    assert bolds(rr.style_cols(t1, cols=1, bold=True)) == [False, True, False]
    assert bolds(rr.style_cols(t1, cols=["Item", 2], bold=True)) == [True, False, True]
    assert bolds(rr.style_cols(t1, cols=None, bold=True)) == [True] * 3
    assert _err(rr.style_cols, t1, cols="nope", bold=True) == (
        "`style_cols(cols)` column 'nope' not found in the table.")
    assert _err(rr.style_cols, t1, cols=9, bold=True) == (
        "`style_cols(cols)` index 9 out of range (0..2).")
    assert _err(rr.style_cols, t1, cols=["A", "nope"], bold=True) == (
        "`style_cols(cols)` column 'nope' not found in the table.")


# R: FT-TB6014 [FR-TB416]
def test_style_cols_align_and_header_align():
    t1 = rr.rtftable(_tb2())
    for al, a in (("left", "ql"), ("center", "qc"), ("right", "qr")):
        rtf = _rtf(rr.style_cols(t1, cols="A", align=al))
        assert f"\\{a}\\li0\\ri0 1\\cell" in _row(rtf, "1")
        assert "\\ql\\li0\\ri0 Age\\cell" in _row(rtf, "Age")
        assert "\\qc\\li0\\ri0 A\\cell" in _row(rtf, "A")
        rtf2 = _rtf(rr.style_cols(t1, cols="A", header_align=al))
        assert f"\\{a}\\li0\\ri0 A\\cell" in _row(rtf2, "A")
        assert "\\qc\\li0\\ri0 1\\cell" in _row(rtf2, "1")
    assert "left" in _err(rr.style_cols, t1, cols=1, align="middle")
    assert "left" in _err(rr.style_cols, t1, cols=1, header_align="middle")


# R: FT-TB6015 [FR-TB418]
def test_style_cols_flags_and_header_flags():
    t1 = rr.rtftable(_tb2())
    body = rr.style_cols(t1, cols="A", bold=True, italic=True, underline=True)
    sp = body.col_spec[1]
    assert sp.bold and sp.italic and sp.underline
    assert not (sp.header_bold is True or sp.header_italic is True)
    rtf = _rtf(body)
    assert "\\b \\i \\ul 1\\ulnone \\i0 \\b0 " in _row(rtf, "1")
    assert "\\b \\i \\ul 2\\ulnone \\i0 \\b0 " in _row(rtf, "2")
    assert "\\qc\\li0\\ri0 A\\cell" in _row(rtf, "A")
    assert "\\ql\\li0\\ri0 Age\\cell" in _row(rtf, "Age")
    hdr = rr.style_cols(t1, cols="A", header_bold=True, header_italic=True)
    assert hdr.col_spec[1].header_bold and hdr.col_spec[1].header_italic
    assert hdr.col_spec[1].bold is not True
    rtf2 = _rtf(hdr)
    assert "\\b \\i A\\i0 \\b0 \\cell" in _row(rtf2, "A")
    assert "\\qc\\li0\\ri0 1\\cell" in _row(rtf2, "1")


# R: FT-TB6016 [FR-TB420]
def test_style_cols_indent_and_color():
    t1 = rr.rtftable(_tb2())
    out = rr.style_cols(t1, cols="A", indent_twips=360, color="#FF0000")
    assert out.col_spec[1].indent_twips == 360
    assert isinstance(out.col_spec[1].indent_twips, int)
    assert out.col_spec[1].color == "#FF0000"
    rtf = _rtf(out)
    i = _cidx(rtf, "#FF0000")
    assert i is not None
    assert f"\\qc\\li360\\ri0 \\cf{i} 1\\cf1 \\cell" in _row(rtf, "1")
    assert f"\\qc\\li360\\ri0 \\cf{i} 2\\cf1 \\cell" in _row(rtf, "2")
    assert "\\qc\\li0\\ri0 A\\cell" in _row(rtf, "A")
    assert "\\ql\\li0\\ri0 Age\\cell" in _row(rtf, "Age")
    assert _row(rtf, "Age").count("\\cf") == 2
    assert not any("\\li360" in ln for ln in _rtf(t1))


# R: FT-TB6017 [FR-TB421]
def test_style_cols_background_and_header_background():
    t1 = rr.rtftable(_tb2())
    assert not any("clcbpat" in ln for ln in _rtf(t1))
    rtf = _rtf(rr.style_cols(t1, cols="A", background="#C0C0C0"))
    i = _cidx(rtf, "#C0C0C0")
    assert i is not None
    assert f"\\clcbpat{i}\\clvertalb" in _row(rtf, "1")
    assert f"\\clcbpat{i}\\clvertalb" in _row(rtf, "2")
    assert "clcbpat" not in _row(rtf, "A")
    assert _row(rtf, "Age").count("clcbpat") == 1
    rtf2 = _rtf(rr.style_cols(t1, cols="A", header_background="#D6E4F0"))
    j = _cidx(rtf2, "#D6E4F0")
    assert j is not None
    assert f"\\clcbpat{j}\\clvertalb" in _row(rtf2, "A")
    assert "clcbpat" not in _row(rtf2, "1")
    assert sum("clcbpat" in ln for ln in rtf2) == 1
    rtf3 = _rtf(rr.style_cols(t1, cols="A", background="#C0C0C0",
                              header_background="#D6E4F0"))
    assert f"\\clcbpat{_cidx(rtf3, '#D6E4F0')}\\clvertalb" in _row(rtf3, "A")
    assert f"\\clcbpat{_cidx(rtf3, '#C0C0C0')}\\clvertalb" in _row(rtf3, "1")
    rtf4 = _rtf(rr.style_cols(t1, cols="A", header_color="#336699"))
    assert f"\\cf{_cidx(rtf4, '#336699')} A\\cf1 " in _row(rtf4, "A")
    assert "\\cf" not in _row(rtf4, "1")

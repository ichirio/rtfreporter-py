"""Port of R tests/testthat/test-tm-thicken-10.R (area TB: the table
builders and verbs -- default_col_widths(), text_width_in(), style_body(),
style_cols(), style_header(), style_zone(), rtf_table_style(), rtf_border(),
rtf_border_line(), col_cell(), rtftable() widths and padding): one test per
R block, named after it.

Python positions are 0-based where R's are 1-based.  R's one-sided formula
``rows = ~ expr`` is a Python function of the body (the R predicate form).
"""

import dataclasses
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
            out.append([b - a for a, b in zip([0] + x[:-1], x, strict=True)])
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
        assert all(abs(a / r[0] - b) < 0.01 for a, b in zip(r, want, strict=True))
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


# ---- style_header(), style_zone() ---------------------------------------------------

def _hdr_tbl(n=True, border=None):
    """R .t10_hdr_tbl(): a spanner "Group" over columns 2-3 (0-based) above the
    leaf labels, and a row of "(N = 9)" between them when `n`."""
    d = {"Item": ["Age", "Sex", "Mean"], "A": ["1", "2", "3"], "B": ["4", "5", "6"],
         "C": ["7", "8", "9"]}
    rows = [[rr.col_cell(0, ""), rr.col_cell(1, ""), rr.col_cell([2, 3], "Group")]]
    if n:
        rows.append([rr.col_cell(0, ""), rr.col_cell(1, ""), rr.col_cell([2, 3], "(N = 9)")])
    hdr = rr.rtf_col_header(*rows, ["Item", "A", "B", "C"])
    if border is None:
        return rr.rtftable(d, col_header=hdr)
    return rr.rtftable(d, col_header=hdr, border=border)


def _count(tbl, pat):
    return [ln.count(pat) for ln in _render(tbl)]


# R: FT-TB6018 [FR-TB426] (row 0 is the top)
def test_style_header_row():
    t3 = _hdr_tbl()

    def bold_rows(x):
        r = _render(x)[:3]
        return ["\\b Group\\b0" in r[0], "\\b (N = 9)\\b0" in r[1], "\\b Item\\b0" in r[2]]
    assert bold_rows(t3) == [False, False, False]
    assert bold_rows(rr.style_header(t3, bold=True)) == [True, True, True]
    assert bold_rows(rr.style_header(t3, row=None, bold=True)) == [True, True, True]
    assert bold_rows(rr.style_header(t3, row=0, bold=True)) == [True, False, False]
    assert bold_rows(rr.style_header(t3, row=1, bold=True)) == [False, True, False]
    assert bold_rows(rr.style_header(t3, row=2, bold=True)) == [False, False, True]
    assert bold_rows(rr.style_header(t3, row=[0, 2], bold=True)) == [True, False, True]
    out = rr.style_header(t3, row=1, bold=True)
    assert all(c.bold is True for c in out.col_header[1].spans)
    assert not any(c.bold is True for c in out.col_header[0].spans)
    assert "`style_header(row=)` must be in 0..2" in _err(rr.style_header, t3, row=3, bold=True)


# R: FT-TB6019 [FR-TB430]
def test_style_header_border_merge():
    t2 = _hdr_tbl()
    assert _count(t2, "\\clbrdrb\\brdrs\\brdrw15")[1] == 1
    b1 = rr.style_header(t2, row=1, cols=2, border=rr.rtf_border(top=True))
    cell = b1.col_header[1].spans[2]
    assert cell.border.top == rr.rtf_border_line("single", 15)
    assert cell.border.bottom is None
    assert ("\\clbrdrt\\brdrs\\brdrw15\\clbrdrb\\brdrs\\brdrw15\\clvertalb\\cellx9360"
            in _render(b1)[1])
    b2 = rr.style_header(rr.style_header(b1, row=1, cols=2, border=rr.rtf_border(bottom="dot")),
                         row=1, cols=2, border=rr.rtf_border(top="double"))
    cell2 = b2.col_header[1].spans[2]
    assert cell2.border.top.style == "double"
    assert cell2.border.bottom.style == "dot"
    assert ("\\clbrdrt\\brdrdb\\brdrw15\\clbrdrb\\brdrdot\\brdrw15\\clvertalb\\cellx9360"
            in _render(b2)[1])
    assert rr.style_header(b2, row=1, cols=2, border=rr.rtf_border(bottom="thick")).col_header[
        1].spans[2].border.top.style == "double"
    gone = rr.style_header(t2, row=1, cols=2, border=rr.rtf_border(bottom="none"))
    assert gone.col_header[1].spans[2].border.bottom.style == "none"
    assert _count(gone, "\\clbrdrb\\brdrs\\brdrw15")[1] == 0
    assert "\\clvertalb\\cellx5200\\clvertalb\\cellx9360" in _render(gone)[1]
    assert _count(gone, "\\clbrdrb\\brdrs\\brdrw15")[2] == 4
    lab = rr.style_header(rr.rtftable(_tb2()), cols=1, border=rr.rtf_border(bottom="double"))
    assert lab.col_header[0].kind == "spanning"
    assert lab.col_header[0].spans[1].border.bottom.style == "double"


# R: FT-TB6020 [FR-TB436]
def test_style_header_without_a_header_of_its_own():
    d = {"Param": ["x", "x"], "Visit": ["V1", "V2"], "A": ["1", "2"]}
    plain = rr.rtftable(d)
    assert not plain.col_header_given
    out = rr.style_header(plain, bold=True)
    assert out.col_header_given
    assert [h.labels for h in out.col_header] == [["Param", "Visit", "A"]]
    assert [s.header_bold for s in out.col_spec] == [True, True, True]
    r1 = _render(out)[0]
    assert "\\b Param\\b0 \\cell" in r1
    assert "\\b A\\b0 \\cell" in r1
    stub = rr.as_rtftables(d, stub=rr.stub_spec(vars=["Param", "Visit"]))[0]
    assert [h.labels for h in rr.style_header(stub, italic=True).col_header] == [
        ["Param / Visit", "A"]]
    assert _err(rr.style_header, rr.rtftable({}), bold=True) == (
        "`style_header()`: this rtftable has no column header.")


# R: FT-TB6021 [FR-TB439 FR-TB440]
def test_style_zone_merges_per_zone():
    t0 = _hdr_tbl(n=False, border="none")
    assert t0.border is None

    def z(**kw):
        return rr.style_zone(t0, **kw)
    h = z(header=rr.rtf_border(bottom="double"))
    assert _count(h, "\\clbrdrb\\brdrdb") == [1, 4, 0, 0, 0]
    s = z(spanning=rr.rtf_border(bottom="dot"))
    assert _count(s, "\\clbrdrb\\brdrdot") == [1, 0, 0, 0, 0]
    b = z(body=rr.rtf_border(bottom="dash"))
    assert _count(b, "\\clbrdrb\\brdrdash") == [0, 0, 0, 0, 4]
    fl = z(first_row=rr.rtf_border(top="thick"), last_row=rr.rtf_border(bottom="double"))
    assert _count(fl, "\\clbrdrt\\brdrth") == [0, 0, 4, 0, 0]
    assert _count(fl, "\\clbrdrb\\brdrdb") == [0, 0, 0, 0, 4]
    zones = ["header", "spanning", "body", "first_row", "last_row"]
    for zn in zones:
        o = rr.style_zone(t0, **{zn: rr.rtf_border(bottom="dot")})
        assert getattr(o.border, zn).bottom.style == "dot"
        for k in zones:
            if k != zn:
                assert getattr(o.border, k) is None
    assert t0.border is None
    assert isinstance(h, rr.RtfTable)
    m = rr.style_zone(h, header=rr.rtf_border(top="dash"))
    assert m.border.header.top.style == "dash"
    assert m.border.header.bottom.style == "double"
    assert rr.style_zone(m, header=rr.rtf_border(bottom=False)).border.header.bottom.style == (
        "none")
    assert rr.style_zone(m, header=rr.rtf_border(top="none")).border.header.top.style == "none"
    assert rr.style_zone(m, header=rr.rtf_border(top="none")).border.header.bottom.style == (
        "double")
    assert vars(rr.style_zone(m)) == vars(m)
    assert vars(rr.style_zone(m, header=None)) == vars(m)
    o2 = rr.style_zone(m, body=rr.rtf_border(bottom="dot", inside_h="none"))
    for k in ("header", "spanning", "first_row", "last_row"):
        assert getattr(o2.border, k) == getattr(m.border, k)


# ---- rtf_table_style() ------------------------------------------------------------

def _style_full():
    return rr.rtf_table_style(
        border_header=rr.rtf_border(bottom="double"),
        border_spanning=rr.rtf_border(bottom="dot"),
        border_body=rr.rtf_border(bottom="dash", inside_h="none"),
        border_first_row=rr.rtf_border(top="thick"),
        border_last_row=rr.rtf_border(bottom="dash"),
        header_bold=True, header_italic=True, align="right", bold=True,
        cell_padding_left_twips=60, cell_padding_right_twips=40)


def _ab():
    return {"Item": ["Age", "Sex"], "A": ["1", "2"]}


# R: FT-TB6023 [FR-TB445]
def test_rtftable_takes_a_snapshot_of_the_style():
    st = _style_full()
    assert isinstance(st, rr.TableStyle)
    d = _ab()
    tbl = rr.rtftable(d, style=st)
    before = _rtf(tbl)
    assert tbl.cell_padding_left_twips == 60
    assert tbl.cell_padding_right_twips == 40
    assert tbl.border.header == st.border_header
    assert tbl.border.last_row == st.border_last_row
    # a TableStyle is frozen: R's changed copy of the style is a replaced one
    st = dataclasses.replace(st, align="left", header_bold=False, bold=False,
                             cell_padding_left_twips=500, border_header=None)
    derived = rr.rtf_table_style_with(st, align="center", header_italic=False)
    assert isinstance(derived, rr.TableStyle)
    assert _rtf(tbl) == before
    assert tbl.cell_padding_left_twips == 60
    assert tbl.border.header.bottom.style == "double"
    assert _rtf(rr.rtftable(d, style=st)) != before
    assert _rtf(rr.rtftable(d, style=derived)) != before
    assert _style_full().align == "right"
    assert rr.rtf_table_style_with(_style_full(), align="center").align == "center"
    assert _style_full().align == "right"


# R: FT-TB6024 [FR-TB449]
def test_rtf_table_style_header_flags():
    assert rr.rtf_table_style().header_bold is False
    assert rr.rtf_table_style().header_italic is False
    assert rr.rtf_table_style(header_bold=True).header_bold is True
    assert rr.rtf_table_style(header_italic=True).header_italic is True
    for v in (False, None, "TRUE", "yes", 1, 0, [True, True], []):
        assert rr.rtf_table_style(header_bold=v).header_bold is False, v
        assert rr.rtf_table_style(header_italic=v).header_italic is False, v
    d = _ab()
    r1 = _render(rr.rtftable(d, style=rr.rtf_table_style(header_bold=True)))
    assert "\\b Item\\b0 \\cell" in r1[0]
    assert "\\i " not in r1[0]
    assert "\\b " not in r1[1]
    r2 = _render(rr.rtftable(d, style=rr.rtf_table_style(header_italic=True)))
    assert "\\i Item\\i0 \\cell" in r2[0]
    assert "\\b " not in r2[0]
    r3 = _render(rr.rtftable(d, style=rr.rtf_table_style(header_bold="yes")))
    assert "\\b " not in r3[0]


# R: FT-TB6025 [FR-TB452]
def test_rtf_table_style_cell_padding():
    d = _ab()
    st = rr.rtf_table_style(cell_padding_left_twips=60, cell_padding_right_twips=40)
    r = _render(rr.rtftable(d, style=st))
    for i in range(3):
        assert r[i].count("\\li60\\ri40") == 2
    left = _render(rr.rtftable(d, style=rr.rtf_table_style(cell_padding_left_twips=90)))
    assert left[1].count("\\li90\\ri0") == 2
    right = _render(rr.rtftable(d, style=rr.rtf_table_style(cell_padding_right_twips=30)))
    assert right[0].count("\\li0\\ri30") == 2
    bare = rr.rtftable(d, style=rr.rtf_table_style())
    assert bare.cell_padding_left_twips is None
    assert bare.cell_padding_right_twips is None
    doc = rr.rtf_config(rr.rtf_tables(rr.rtf_document(), [bare]),
                        style=rr.rtf_style(cell_padding_left_twips=55,
                                           cell_padding_right_twips=35))
    x = [ln for ln in doc.generate_rtfreport().split("\n") if "trowd" in ln]
    assert len(x) == 3
    for row in x:
        assert row.count("\\li55\\ri35") == 2


# R: FT-TB6026 [FR-TB455]
def test_style_as_border_or_style_gives_the_zones():
    st = _style_full()
    d = _ab()
    zones = ["header", "spanning", "body", "first_row", "last_row"]
    as_border = rr.rtftable(d, border=st)
    as_style = rr.rtftable(d, style=st)
    for z in zones:
        assert getattr(as_border.border, z) == getattr(st, f"border_{z}")
        assert getattr(as_style.border, z) == getattr(st, f"border_{z}")
    assert as_style.border == as_border.border
    r = _render(as_style)
    assert "\\clbrdrb\\brdrdb\\brdrw15" in r[0]
    assert "\\clbrdrt\\brdrth\\brdrw15" in r[1]
    assert "\\clbrdrb\\brdrdash\\brdrw15" in r[2]

    def cells_off(x):
        return [re.sub(r"\\q[lcr]\\li.*$", "", ln) for ln in x]
    assert cells_off(_render(as_border)[:3]) == cells_off(r[:3])
    assert rr.rtftable(d).border != as_style.border
    assert rr.rtftable(d, style=st, border="none").border is None


# R: FT-TB6027 [FR-TB456]
def test_rtf_table_style_tfl():
    s = rr.rtf_table_style_tfl()
    assert isinstance(s, rr.TableStyle)
    line = rr.rtf_border_line("single", 15, None)
    assert s.border_header.top == line
    assert s.border_header.bottom == line
    assert s.border_header.left is None
    assert s.border_header.right is None
    for z in ("border_spanning", "border_body", "border_first_row", "border_last_row"):
        assert getattr(s, z) is None
    assert s.header_bold is False
    assert s.header_align is None
    with pytest.raises(dataclasses.FrozenInstanceError):
        s.header_bold = True
    s2 = rr.rtf_table_style_tfl()
    assert s2.header_bold is False
    assert s2.border_header.top == line
    assert s2 == rr.rtf_table_style_tfl()
    r = _render(rr.rtftable(_ab(), style=rr.rtf_table_style_tfl()))
    assert "\\clbrdrt\\brdrs\\brdrw15\\clbrdrb\\brdrs\\brdrw15" in r[0]
    assert not any("clbrdr" in ln for ln in r[1:3])


# ---- rtf_border(), rtf_border_line() ------------------------------------------------

_SLOTS = ["top", "bottom", "left", "right", "inside_h", "inside_v"]


# R: FT-TB6028 [FR-TB473]
def test_rtf_border_six_slots():
    b0 = rr.rtf_border()
    assert isinstance(b0, rr.Border)
    assert [f.name for f in dataclasses.fields(b0)][:6] == _SLOTS
    for s in _SLOTS:
        assert getattr(b0, s) is None
    b1 = rr.rtf_border(top=True, inside_v="dot")
    assert b1.top == rr.rtf_border_line("single", 15)
    assert b1.inside_v == rr.rtf_border_line("dot")
    for s in ("bottom", "left", "right", "inside_h"):
        assert getattr(b1, s) is None
    keep = dataclasses.replace(b1)
    b2 = rr.rtf_border(all="double", inside_h=True)
    b3 = rr.rtf_border(bottom="thick")
    assert b1 == keep
    assert b1 == rr.rtf_border(top=True, inside_v="dot")
    assert b0 == rr.rtf_border()
    assert b3.bottom.style == "thick"
    assert b3.top is None
    assert b2.left.style == "double"


# R: FT-TB6029 [FR-TB474]
def test_rtf_border_side_values():
    for side in ("top", "bottom", "left", "right"):
        def mk(v, side=side):
            return getattr(rr.rtf_border(**{side: v}), side)
        assert mk(True) == rr.rtf_border_line("single", 15, None)
        assert mk(True).style == "single"
        assert mk(True).width == 15
        assert mk(True).color is None
        assert mk(False).style == "none"
        assert mk("none").style == "none"
        for st in ("single", "double", "thick", "dash", "dot"):
            assert mk(st) == rr.rtf_border_line(st, 15, None)
        ln = rr.rtf_border_line("double", 30, "#003366")
        assert mk(ln) == ln
        assert mk(None) is None
    assert rr.rtf_border(top=True).bottom is None
    assert "`top` must be one of" in _err(rr.rtf_border, top="wavy")
    assert "`left` must be True, False, a border style name" in _err(rr.rtf_border, left=3)


# R: FT-TB6030 [FR-TB475]
def test_rtf_border_all():
    a = rr.rtf_border(all="dot")
    for s in ("top", "bottom", "left", "right"):
        assert getattr(a, s) == rr.rtf_border_line("dot")
    assert a.inside_h is None
    assert a.inside_v is None
    w = rr.rtf_border(all=True, bottom="double", left=False)
    assert w.top == rr.rtf_border_line("single")
    assert w.right == rr.rtf_border_line("single")
    assert w.bottom.style == "double"
    assert w.left.style == "none"
    e = rr.rtf_border(all=False)
    for s in ("top", "bottom", "left", "right"):
        assert getattr(e, s).style == "none"
    for s in _SLOTS:
        assert getattr(rr.rtf_border(), s) is None
    base = rr.style_zone(rr.rtftable(_ab(), border="none"), last_row=rr.rtf_border(bottom=True))
    erased = rr.style_zone(base, last_row=rr.rtf_border(all=False))
    kept = rr.style_zone(base, last_row=rr.rtf_border())
    assert erased.border.last_row.bottom.style == "none"
    assert kept.border.last_row.bottom.style == "single"
    assert not any("clbrdrb" in ln for ln in _render(erased))
    assert any("clbrdrb" in ln for ln in _render(kept))


# R: FT-TB6031 [FR-TB476]
def test_rtf_border_inside_rules():
    b = rr.rtf_border(inside_h=True, inside_v="dot")
    assert b.inside_h == rr.rtf_border_line("single", 15)
    assert b.inside_v == rr.rtf_border_line("dot")
    assert rr.rtf_border(inside_h=False).inside_h.style == "none"
    assert rr.rtf_border(inside_v="none").inside_v.style == "none"
    ln = rr.rtf_border_line("thick", 30, "#FF0000")
    assert rr.rtf_border(inside_h=ln, inside_v=ln).inside_v == ln
    assert rr.rtf_border(inside_h=None).inside_h is None
    assert rr.rtf_border().inside_h is None
    assert rr.rtf_border(top=True).inside_v is None
    assert "inside" not in str(rr.rtf_border(top=True))
    assert "inside_h: single, 15 twips" in str(b)
    assert "inside_v: dot, 15 twips" in str(b)
    t0 = rr.rtftable({"Item": ["Age", "Sex", "Mean"], "A": ["1", "2", "3"]}, border="none")
    r = _render(rr.style_zone(t0, body=rr.rtf_border(inside_h=True, inside_v="dot")))
    assert ["\\clbrdrb\\brdrs" in ln for ln in r] == [False, True, True, False]
    assert ["\\clbrdrr\\brdrdot" in ln for ln in r] == [False, True, True, True]
    assert ["\\clbrdrl\\brdrdot" in ln for ln in r] == [False, True, True, True]
    r0 = _render(rr.style_zone(t0, body=rr.rtf_border(top=False, inside_h="none")))
    assert not any("clbrdr" in ln for ln in r0)


# R: FT-TB6034 [FR-TB482] (R's invisible return of print() has no Python form)
def test_print_rtf_border():
    def p(b):
        return str(b).split("\n")
    assert p(rr.rtf_border()) == ["<rtf_border>", "  top     : none", "  bottom  : none",
                                  "  left    : none", "  right   : none"]
    assert p(rr.rtf_border(top=True, bottom=rr.rtf_border_line("double", 30, "#003366"))) == [
        "<rtf_border>", "  top     : single, 15 twips",
        "  bottom  : double, 30 twips, color=#003366", "  left    : none", "  right   : none"]
    assert p(rr.rtf_border(left="dot", inside_h="thick", inside_v=False)) == [
        "<rtf_border>", "  top     : none", "  bottom  : none", "  left    : dot, 15 twips",
        "  right   : none", "  inside_h: thick, 15 twips", "  inside_v: none, 15 twips"]
    assert p(rr.rtf_border(inside_v="dash"))[5] == "  inside_v: dash, 15 twips"
    assert len(p(rr.rtf_border(inside_v="dash"))) == 6


# R: FT-TB6035 [FR-TB489]
def test_rtf_border_line_fields():
    ln = rr.rtf_border_line("double", 30, "#003366")
    assert isinstance(ln, rr.BorderSide)
    assert [f.name for f in dataclasses.fields(ln)] == ["style", "width", "color"]
    assert (ln.style, ln.width, ln.color) == ("double", 30, "#003366")
    d = rr.rtf_border_line()
    assert (d.style, d.width, d.color) == ("single", 15, None)
    b = rr.rtf_border(top=rr.rtf_border_line("double", 30, "#003366"),
                      bottom=rr.rtf_border_line("dot", 10),
                      left=rr.rtf_border_line("thick", 45, "#C9372C"), right="dash")
    assert b.top.style == "double"
    assert b.bottom.style == "dot"
    assert b.left.style == "thick"
    assert [b.top.width, b.bottom.width, b.left.width, b.right.width] == [30, 10, 45, 15]
    assert [b.top.color, b.left.color] == ["#003366", "#C9372C"]
    assert b.bottom.color is None
    one = {"Item": ["Age"], "A": ["1"]}
    r = _rtf(rr.style_zone(rr.rtftable(one, border="none"),
                           first_row=rr.rtf_border(top=b.top, bottom=b.bottom)))
    row = [ln for ln in r if "trowd" in ln][1]
    assert "\\clbrdrt\\brdrdb\\brdrw30\\brdrcf3" in row
    assert "\\clbrdrb\\brdrdot\\brdrw10" in row


# R: FT-TB6036 [FR-TB490]
def test_rtf_border_line_style():
    assert rr.rtf_border_line().style == "single"
    for st in ("single", "double", "thick", "dash", "dot", "none"):
        assert rr.rtf_border_line(st).style == st
    assert "should be one of" in _err(rr.rtf_border_line, "wavy")
    base = rr.style_zone(rr.rtftable(_ab(), border="none"),
                         last_row=rr.rtf_border(bottom=rr.rtf_border_line("double")))
    none = rr.style_zone(base, last_row=rr.rtf_border(bottom=rr.rtf_border_line("none")))
    unset = rr.style_zone(base, last_row=rr.rtf_border(bottom=None))
    assert none.border.last_row.bottom.style == "none"
    assert unset.border.last_row.bottom.style == "double"
    assert any("\\clbrdrb\\brdrdb" in ln for ln in _render(unset))
    assert not any("clbrdrb" in ln for ln in _render(none))


# R: FT-TB6037 [FR-TB492]
def test_rtf_border_line_width():
    assert rr.rtf_border_line().width == 15
    assert rr.rtf_border_line(width=30).width == 30
    assert isinstance(rr.rtf_border_line(width=30.0).width, int)
    assert rr.rtf_border_line(width=12.7).width == 12
    assert rr.rtf_border_line("dot", "20").width == 20
    r = _render(rr.style_zone(rr.rtftable(_ab(), border="none"),
                              last_row=rr.rtf_border(bottom=rr.rtf_border_line("single", 45))))
    assert "\\clbrdrb\\brdrs\\brdrw45" in r[2]
    assert rr.rtf_border_line("none", width=0).style == "none"
    assert "`width` must be a positive integer (twips)" in _err(rr.rtf_border_line, "single",
                                                                width=0)
    r0 = _render(rr.style_zone(rr.rtftable(_ab(), border="none"),
                               last_row=rr.rtf_border(bottom=rr.rtf_border_line("none", 99))))
    assert not any("clbrdr" in ln for ln in r0)


# R: FT-TB6038 [FR-TB494]
def test_rtf_border_line_color():
    assert rr.rtf_border_line().color is None
    assert rr.rtf_border_line(color="#003366").color == "#003366"
    assert rr.rtf_border_line(color="#abcdef").color == "#abcdef"
    for bad in ("003366", "#00336", "#0033666", "red", "#GG0000", ""):
        assert _err(rr.rtf_border_line, color=bad) == (
            '`color` must be None or a 6-digit hex color string (e.g. "#FF0000").')
    assert "6-digit hex color string" in _err(rr.rtf_border_line, color=["#000000", "#FFFFFF"])
    t0 = rr.rtftable(_ab(), border="none")
    plain = _rtf(rr.style_zone(t0, last_row=rr.rtf_border(bottom=rr.rtf_border_line())))
    assert not any("brdrcf" in ln for ln in plain)
    blue = _rtf(rr.style_zone(t0, last_row=rr.rtf_border(
        bottom=rr.rtf_border_line(color="#003366"))))
    i = _cidx(blue, "#003366")
    assert i is not None
    assert any(f"\\clbrdrb\\brdrs\\brdrw15\\brdrcf{i}" in ln for ln in blue)


# ---- col_cell(), col_key() -----------------------------------------------------------

def _g():
    return {"Item": ["a", "b"], "g1": ["1", "2"], "g2": ["3", "4"], "g3": ["5", "6"]}


_LEAF = ["Item", "g1", "g2", "g3"]


def _spans(row):
    return [(s.start, s.end, s.label) for s in row.spans]


# R: FT-TB6039 [FR-TB520] (a Python col_cell() always has every field; one
# not given is at its default)
def test_col_cell_fields_and_positions():
    c0 = rr.col_cell(1, "x")
    assert (c0.pos, c0.label) == (1, "x")
    assert (c0.align, c0.bold, c0.italic, c0.underline, c0.border) == (
        None, False, False, False, None)
    b = rr.rtf_border(bottom=True)
    al = rr.col_cell(1, "x", align="right", bold=True, italic=True, underline=True, border=b)
    assert al.align == "right"
    assert al.border == b
    assert al.bold and al.italic and al.underline
    hdr = rr.rtf_col_header([rr.col_cell([1, 2], "G12"), rr.col_cell(3, "G3")],
                            [rr.col_cell(2, "c3")], _LEAF)
    row2 = rr.rtftable(_g(), col_header=hdr).col_header[1]
    assert _spans(row2) == [(0, 1, ""), (2, 2, "c3"), (3, 3, "")]


# R: FT-TB6040 [FR-TB521] (positions 0-based: at least 0)
def test_col_cell_pos_range():
    assert rr.col_cell(2, "x").pos == 2
    assert list(rr.col_cell([1, 4], "x").pos) == [1, 4]
    assert list(rr.col_cell([2, 2], "x").pos) == [2, 2]
    one = rr.rtftable(_g(), col_header=rr.rtf_col_header(
        [rr.col_cell(0, ""), rr.col_cell([1, 2], "Span"), rr.col_cell(3, "Last")], _LEAF))
    cell = [s for s in one.col_header[0].spans if s.label == "Span"][0]
    assert (cell.start, cell.end) == (1, 2)
    w = _widths(one)
    assert len(w[0]) == 3
    assert len(w[1]) == 4
    assert w[0][1] == w[1][1] + w[1][2]
    assert w[0][2] == w[1][3]
    assert _err(rr.col_cell, [4, 1], "x") == "`pos` start must be <= end."
    for bad in (-1, [-1, 2]):
        assert _err(rr.col_cell, bad, "x") == "`pos` values must be >= 0."


# R: FT-TB6041 [FR-TB525]
def test_col_cell_pos_selector():
    d = _g()

    def mk(f):
        return rr.rtf_col_header([rr.col_cell(0, ""), rr.col_cell(f, "S")], _LEAF)

    def span_of(f):
        cells = rr.rtftable(d, col_header=mk(f)).col_header[0].spans
        z = [c for c in cells if c.label == "S"][0]
        return (z.start, z.end)
    assert span_of(lambda nm: [n in ("g1", "g2") for n in nm]) == (1, 2)
    assert span_of(lambda nm: [1, 2]) == (1, 2)
    assert span_of(lambda nm: ["g1", "g2"]) == (1, 2)
    assert span_of(lambda nm: [i for i, n in enumerate(nm) if n == "g3"]) == (3, 3)
    seen = []

    def sel(nm):
        seen.append(list(nm))
        return [1, 2]
    cell = rr.col_cell(sel, "S")
    mk(sel)
    assert seen == []
    assert callable(cell.pos)
    rr.rtftable(d, col_header=mk(sel))
    assert len(seen) >= 1
    assert seen[-1] == list(d)
    assert ("matched non-adjacent data columns (1, 3); a header cell can only span a "
            "contiguous range.") in _err(rr.rtftable, d, col_header=mk(
                lambda nm: [n in ("g1", "g3") for n in nm]))
    assert "must return a logical, integer or character vector" in _err(
        rr.rtftable, d, col_header=mk(lambda nm: [[1]]))
    assert span_of(rr.col_key("g1")) == (1, 1)


# R: FT-TB6042 [FR-TB530]
def test_col_cell_border():
    d = _g()

    def hdr(**kw):
        return rr.rtf_col_header([rr.col_cell(0, ""), rr.col_cell([1, 2], "Span", **kw),
                                  rr.col_cell(3, "Y")], _LEAF)

    def defs(x, row):
        return re.split(r"\\cellx[0-9]+", _render(x)[row])
    base = rr.rtftable(d, col_header=hdr())
    r1 = defs(base, 0)
    assert r1[1].startswith("\\clbrdrt\\brdrs\\brdrw15\\clbrdrb\\brdrs\\brdrw15\\clvertalb")
    assert "\\clbrdrt\\brdrs\\brdrw15\\clvertalb" in r1[0]
    top = rr.rtftable(d, col_header=hdr(border=rr.rtf_border(top="double")))
    r2 = defs(top, 0)
    assert r2[1].startswith("\\clbrdrt\\brdrdb\\brdrw15")
    assert "\\clbrdrt\\brdrs\\brdrw15\\clvertalb" in r2[0]
    assert r2[2].startswith("\\clbrdrt\\brdrs\\brdrw15\\clvertalb")
    assert _render(top)[0].count("brdrdb") == 1
    gone = rr.rtftable(d, col_header=hdr(border=rr.rtf_border(bottom="none")))
    assert _count(base, "\\clbrdrb\\brdrs\\brdrw15")[0] == 1
    assert _count(gone, "\\clbrdrb\\brdrs\\brdrw15")[0] == 0
    assert _count(gone, "\\clbrdrb\\brdrs\\brdrw15")[1] == 4
    z = rr.style_zone(top, header=rr.rtf_border(top="dot"))
    r3 = defs(z, 0)
    assert r3[1].startswith("\\clbrdrt\\brdrdb")
    assert "\\clbrdrt\\brdrdot" in r3[0]


# R: FT-TB6043 [FR-TB540 FR-TB541] (R's internal .pos_row_to_spans() without
# the column names has no Python form)
def test_col_key_and_selector_errors():
    d = {"Item": ["Age", "Sex"], "P__1": ["1", "2"], "D__1": ["3", "4"], "P__2": ["5", "6"],
         "D__2": ["7", "8"], "P__3": ["1", "1"]}

    def hdr(sel):
        return rr.rtf_col_header([rr.col_cell(sel, "G")], list(d))

    def bad(sel):
        return _err(rr.rtftable, d, col_header=hdr(sel))
    assert bad(rr.col_key("Q", sep="__")) == (
        'col_key("Q") matched no data columns. Available keys: "Item", "P", "D".')
    assert bad(rr.col_key("Plcebo")) == (
        'col_key("Plcebo") matched no data columns. Available keys: "Item", "P__1", "D__1", '
        '"P__2", "D__2", "P__3".')
    assert bad(rr.col_key("P", sep="__")) == (
        'col_key("P") matched non-adjacent data columns (1, 3, 5); a header cell can only '
        "span a contiguous range.")
    assert bad(lambda nm: [True, False]) == (
        "The `pos` selector returned 2 logical values for 6 data columns.")
    assert bad(lambda nm: [9]) == (
        "The `pos` selector matched positions outside the data column range 0..5.")
    assert bad(lambda nm: ["zz"]) == 'The `pos` selector returned unknown column name(s): "zz".'
    assert bad(lambda nm: [[1]]) == (
        "The `pos` selector must return a logical, integer or character vector.")
    assert "matched no data columns" in bad(lambda nm: [])


# R: FT-TB6044 [FR-TB542] (R's AFM cache, emptied to fall back on the average
# width, has no Python form: the widths are built in)
def test_text_width_in_afm_metrics():
    def ar(x, size=24):
        return rr.text_width_in(x, font="Arial", font_size_half_points=size)[0]

    def tr(x, size=24):
        return rr.text_width_in(x, font="Times New Roman", font_size_half_points=size)[0]
    em = 12 / 72
    assert ar("i") == pytest.approx(0.222 * em)
    assert ar("W") == pytest.approx(0.944 * em)
    assert ar("i") < ar("W")
    assert tr("i") == pytest.approx(0.278 * em)
    assert tr("W") == pytest.approx(0.944 * em)
    assert tr("i") < tr("W")
    assert tr("n") == pytest.approx(0.500 * em)
    assert ar("n") == pytest.approx(0.556 * em)
    assert ar("n", 18) == pytest.approx(0.75 * ar("n", 24))
    assert ar("é") == pytest.approx(ar("n"))
    assert tr("é") == pytest.approx(tr("n"))
    assert ar("éi") == pytest.approx(ar("n") + ar("i"))
    assert rr.text_width_in("Total", font="Helvetica", font_size_half_points=24)[0] == ar("Total")
    assert rr.text_width_in("Total", font="times-new-roman",
                            font_size_half_points=24)[0] == tr("Total")


# ---- rtftable() widths and padding ----------------------------------------------------

# R: FT-TB6045 [FR-TB568] (a wrong length stops when the table is built,
# R when it is written)
def test_rtftable_width_arguments():
    d = {"Item": ["x"], "A": ["y"], "B": ["z"]}

    def w(**kw):
        return _widths(rr.rtftable(d, **kw))[1]
    assert w(col_rel_width=[2, 1, 1], table_width_twips=8000) == [4000, 2000, 2000]
    assert sum(w(col_rel_width=[2, 1, 1])) == 9360
    assert w(col_rel_width=[2, 1, 1]) == [4680, 2340, 2340]
    assert w(col_rel_width=[2, 1, 1], column_widths_twips=[3000, 2000, 1000]) == [
        3000, 2000, 1000]
    assert w(column_widths_twips=[3000, 2000, 1000], table_width_twips=9000) == [
        3000, 2000, 1000]
    assert sum(w(table_width_twips=6000)) == 6000
    assert w(table_width_pct=50) == w(table_width_pct_of_writable=0.5)
    assert sum(w(table_width_pct=50)) == 4680
    assert sum(w(table_width_twips=6000, table_width_pct=50,
                 table_width_pct_of_writable=0.9)) == 6000
    assert sum(w(table_width_twips=6000, table_width_pct_of_writable=0.9)) == 6000
    assert sum(w(table_width_pct=50, table_width_pct_of_writable=0.9)) == 4680
    assert "`col_rel_width` length (2) must match ncol (3)" in _err(
        rr.rtftable, d, col_rel_width=[1, 1])
    assert "`column_widths_twips` length (2) must match ncol (3)" in _err(
        rr.rtftable, d, column_widths_twips=[1000, 1000])


# R: FT-TB6046 [FR-TB570]
def test_rtftable_cell_padding_precedence():
    d = {"Item": ["x"], "A": ["y"]}

    def rows_of(doc):
        return [ln for ln in doc.generate_rtfreport().split("\n") if "trowd" in ln]

    def pads(rows, left, right):
        return all(x.count(f"\\li{left}\\ri{right}") == 2 for x in rows)

    def doc(tbl, style=None):
        d0 = rr.rtf_tables(rr.rtf_document(), [tbl])
        return d0 if style is None else rr.rtf_config(d0, style=style)
    assert pads(rows_of(doc(rr.rtftable(d, cell_padding_left_twips=70,
                                        cell_padding_right_twips=30))), 70, 30)
    assert pads(rows_of(doc(rr.rtftable(d, cell_padding_left_twips=70))), 70, 0)
    assert pads(rows_of(doc(rr.rtftable(d, cell_padding_right_twips=30))), 0, 30)
    assert pads(rows_of(doc(rr.rtftable(d))), 0, 0)
    old = rr.rtfreporter_options(cell_padding_left_twips=120, cell_padding_right_twips=110)
    try:
        assert pads(rows_of(doc(rr.rtftable(d))), 120, 110)
        ds = rr.rtf_style(cell_padding_left_twips=90, cell_padding_right_twips=80)
        assert pads(rows_of(doc(rr.rtftable(d), ds)), 90, 80)
        st = rr.rtf_table_style(cell_padding_left_twips=60, cell_padding_right_twips=50)
        assert pads(rows_of(doc(rr.rtftable(d, style=st), ds)), 60, 50)
        assert pads(rows_of(doc(rr.rtftable(d, style=st, cell_padding_left_twips=10,
                                            cell_padding_right_twips=5))), 10, 5)
        assert pads(rows_of(doc(rr.rtftable(d, cell_padding_left_twips=0,
                                            cell_padding_right_twips=0))), 0, 0)
    finally:
        rr.rtfreporter_options(**old)


# R: FT-TB6047 [FR-TB573]
def test_rtftable_one_page_and_help_examples():
    tbl = rr.rtftable({"Subject": ["001", "002"], "Age": [34, 45]})
    assert isinstance(tbl, rr.RtfTable)
    dm = {"Parameter": ["Age (years)", "  Mean (SD)", "  Median"],
          "Placebo": ["", "75.1 (8.2)", "76.0"], "Active": ["", "74.3 (7.9)", "75.0"]}
    tbl2 = rr.rtftable(dm, col_header=[[{"from": 1, "to": 2, "label": "Treatment",
                                          "underline": True}],
                                        ["Parameter", "Placebo", "Active"]],
                       col_spec=[{"col": 0, "align": "left"}], col_rel_width=[2, 1, 1],
                       border="tfl")
    assert isinstance(tbl2, rr.RtfTable)

    def page_breaks(x):
        return sum("\\page" in ln for ln in x)
    one = _rtf(tbl2)
    two = _rtf([tbl2, tbl2])
    assert sum("Age (years)" in ln for ln in one) == 1
    assert sum("Age (years)" in ln for ln in two) == 2
    assert page_breaks(two) > page_breaks(one)
    rows = [ln for ln in one if "trowd" in ln]
    span = [ln for ln in rows if "Treatment" in ln]
    assert len(span) == 1
    w = _widths(tbl2)
    assert len(w[0]) == 2
    assert w[0][1] == w[1][1] + w[1][2]
    assert w[1][0] / w[1][1] == pytest.approx(2, rel=0.01)
    assert "\\ul Treatment\\ulnone" in span[0]
    assert "Subject\\cell" in [ln for ln in _rtf(tbl) if "Subject" in ln][0]


# R: FT-TB6049 [FR-TB591] (positions 0-based; R's removed flat stub_*
# arguments are Python's unexpected keyword arguments)
def test_stub_spec_of_one_column():
    h = {"SOC": ["Gastro", "Gastro", "Nerv"], "PT": ["Nausea", "Vomit", "Headache"],
         "N": ["1", "2", "3"]}

    def col(p, name):
        j = p.column_names.index(name)
        return [r[j] for r in p.rows]
    p0 = rr.as_rtftables(h, stub=rr.stub_spec(vars="SOC"))[0]
    assert p0.column_names == ["SOC", "PT", "N"]
    assert col(p0, "SOC") == h["SOC"]
    assert len(p0.rows) == 3
    p1 = rr.as_rtftables(h, stub=rr.stub_spec(vars="SOC", label="Term"))[0]
    assert p1.column_names == ["Term", "PT", "N"]
    assert col(p1, "Term") == h["SOC"]
    assert col(p1, "PT") == h["PT"]
    p2 = rr.as_rtftables(h, stub=rr.stub_spec(vars=1, label="Event"))[0]
    assert p2.column_names == ["Event", "SOC", "N"]
    assert col(p2, "Event") == h["PT"]
    assert p1.column_names[0] == "Term"
    for kw in ({"stub_vars": "SOC"}, {"stub_label": "Term"}, {"stub_indent": 2},
               {"stub_group_summary": "empty"}):
        with pytest.raises(TypeError, match=f"unexpected keyword argument '{next(iter(kw))}'"):
            rr.as_rtftables(h, **kw)

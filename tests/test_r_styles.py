"""Port of R tests/testthat/test-styles.R: rtf_border and rtf_table_style --
construction, derivation, sharing, and what print() shows.  The R cases
test_border_helpers.py / test_table_style.py did not cover yet.

R's internal .rtf_table_border() / .rtf_border_tfl() /
.plain_list_to_table_border() / .merge_rtf_border() /
.style_to_table_border() are rtfreporter.borders._rtf_table_border /
_rtf_border_tfl / _plain_dict_to_table_border / merge_border and the
TableStyle.border property here.  An R print() is Python's str().

Not ported: the table_plan() lines of "a style that does not say align keeps
each column's default alignment" (no table_plan in 0.8), and the "must be
named" error of rtf_table_style_with() (a Python keyword is always named)."""

import re

import pytest

import rtfreporter as rr
from rtfreporter.borders import (
    Border,
    TableBorder,
    _plain_dict_to_table_border,
    _rtf_border_tfl,
    _rtf_table_border,
    merge_border,
)
from rtfreporter.rtf_table_style import TableStyle

S = rr.rtf_border_line


# R: "rtf_border is a plain S3 list with class 'rtf_border'"
def test_rtf_border_is_a_border():
    b = rr.rtf_border(top=True)
    assert isinstance(b, Border)
    assert b.top is not None
    assert b.bottom is None


# R: "a border is a plain record, so building another leaves it alone"
def test_building_another_leaves_it_alone():
    base = rr.rtf_border(top=True)
    derived = rr.rtf_border(top=True, bottom=S("dot"))
    assert base.bottom is None
    assert derived.bottom.style == "dot"
    assert derived.top.style == "single"


# R: "sides can differ, and a NULL side stays unset"
def test_sides_differ_none_unset():
    two = rr.rtf_border(top=True, bottom=S("double", 20), left=None)
    assert two.top.style == "single"
    assert two.bottom.style == "double"
    assert two.bottom.width == 20
    assert two.left is None


# R: "rtf_border() validates its sides"
def test_rtf_border_validates_sides():
    with pytest.raises(ValueError, match="must be one of"):
        rr.rtf_border(top="not-a-side")
    with pytest.raises(TypeError, match="True, False, a border style"):
        rr.rtf_border(top=[1])


# R: "style values are snapshotted into each rtftable at construction"
def test_style_snapshotted_into_table():
    sty = rr.rtf_table_style_tfl()
    df = {"A": [1, 2], "B": ["x", "y"]}
    t1 = rr.rtftable(df, style=sty)
    t2 = rr.rtftable(df, style=rr.rtf_table_style_with(sty, header_bold=True))
    assert t1.col_spec[0].header_bold is False
    assert t2.col_spec[0].header_bold is True


# R: "col_spec[[j]]$border applies per-column in the header row"
def test_col_spec_border_in_header_row():
    tbl = rr.rtftable(
        {"L": ["x"], "N": [1], "V": [2.5]},
        border=_rtf_table_border(header=rr.rtf_border(top=True)),
        col_spec=[{"col": 1, "border": rr.rtf_border(top=S("double", 20),
                                                       bottom=S("double", 20))}])
    assert isinstance(tbl.col_spec[1].border, Border)
    assert tbl.col_spec[1].border.bottom.style == "double"
    doc = rr.rtf_document().rtf_section(page=1, header=None, footer=None).rtf_tables([tbl])
    assert "\\brdrdb" in doc.generate_rtfreport()


# R: "border = 'tfl' produces an rtf_table_border with header-only zones"
def test_tfl_is_a_table_border():
    tbl = rr.rtftable({"A": [1]}, border="tfl")
    assert isinstance(tbl.border, TableBorder)
    assert isinstance(tbl.border.header, Border)


# -- print methods ---------------------------------------------------------------

# R: "print.rtf_border_line renders style + width + colour"
def test_print_border_line():
    txt = str(S("double", width=20, color="#FF0000"))
    assert "double" in txt and "20 twips" in txt and "#FF0000" in txt
    assert "color" not in str(S("single"))


# R: "print.rtf_border lists all four sides (some none, some set)"
def test_print_border():
    txt = str(rr.rtf_border(top=S("single"), bottom=S("dot", width=10, color="#00FF00")))
    assert "<rtf_border>" in txt
    for pat in (r"top.*single", r"bottom.*dot", "#00FF00", r"left.*none", r"right.*none"):
        assert re.search(pat, txt), pat


# R: "print.rtf_table_border lists each zone"
def test_print_table_border():
    tb = _rtf_table_border(header=rr.rtf_border(top=S("single"), bottom=S("single", color="#123456")),
                           body=rr.rtf_border(top=S("dot")))
    txt = str(tb)
    assert "<rtf_table_border>" in txt
    for pat in (r"header.*single", "#123456", r"body.*dot", r"spanning.*none", r"last_row.*none"):
        assert re.search(pat, txt), pat


# R: "print.rtf_table_style prints every zone and inherited header_align"
def test_print_table_style():
    txt = str(rr.rtf_table_style_tfl())
    assert "<rtf_table_style>" in txt
    for pat in (r"header.*<rtf_border>", r"spanning.*none", r"header_align.*inherit",
                "cell_padding"):
        assert re.search(pat, txt), pat


# R: "print.rtf_table_style shows explicit header_align when set"
def test_print_table_style_header_align():
    sty = rr.rtf_table_style_with(rr.rtf_table_style_tfl(), header_align="center")
    assert "header_align : center" in str(sty)


# -- constructors and presets ---------------------------------------------------------

# R: "a side value carries its own style, weight and colour"
def test_side_value_carries_style_weight_colour():
    bt = rr.rtf_border(top=S("double", 25, "#001122"))
    assert (bt.top.style, bt.top.width, bt.top.color) == ("double", 25, "#001122")
    assert bt.bottom is None
    bb = rr.rtf_border(bottom=S("dash", 5))
    assert bb.bottom.style == "dash" and bb.top is None
    bx = rr.rtf_border(all=S("thick", 40))
    for s in ("top", "bottom", "left", "right"):
        assert getattr(bx, s).style == "thick"
        assert getattr(bx, s).width == 40


# R: "rtfreporter:::.rtf_border_tfl() returns a header-only rtf_table_border"
def test_rtf_border_tfl_args():
    tb = _rtf_border_tfl("double", width=30, color="#abcdef")
    assert isinstance(tb, TableBorder)
    assert isinstance(tb.header, Border)
    assert (tb.header.top.style, tb.header.top.width, tb.header.top.color) == \
        ("double", 30, "#abcdef")
    for z in ("spanning", "body", "first_row", "last_row"):
        assert getattr(tb, z) is None


# R: "the zone map rejects non-rtf_border values in any zone"
def test_zone_map_rejects_non_borders():
    for kw in ({"header": "x"}, {"spanning": {"top": 1}}, {"body": 42},
               {"first_row": True}, {"last_row": float("nan")}):
        with pytest.raises(TypeError, match="rtf_border object"):
            _rtf_table_border(**kw)


# R: ".plain_list_to_table_border accepts legacy plain-list specs"
def test_plain_list_to_table_border():
    out = _plain_dict_to_table_border({
        "header": {"top": "single", "bottom": "double", "width": 20},
        "body": {"top": "none", "bottom": "single"}})
    assert isinstance(out, TableBorder)
    assert out.header.top.style == "single"
    assert out.header.bottom.style == "double"
    assert out.header.bottom.width == 20
    assert out.body.top is None
    assert out.body.bottom.style == "single"


# R: ".merge_rtf_border returns base when over is NULL or empty"
def test_merge_with_empty_over():
    base = rr.rtf_border(top=True)
    assert merge_border(base, Border()) == base


# R: "rtf_table_style() rejects non-rtf_border zone arguments"
def test_rtf_table_style_rejects_non_border_zones():
    for nm, v in (("border_header", "x"), ("border_spanning", 1), ("border_body", True),
                  ("border_first_row", float("nan")), ("border_last_row", [])):
        with pytest.raises(TypeError, match=f"{nm}.*rtf_border"):
            rr.rtf_table_style(**{nm: v})


# R: ".style_to_table_border copies every zone into rtf_table_border"
def test_style_to_table_border():
    tb = rr.rtf_table_style(border_header=rr.rtf_border(top=True),
                            border_body=rr.rtf_border(bottom=True),
                            border_last_row=rr.rtf_border(all=True)).border
    assert isinstance(tb, TableBorder)
    for z in ("header", "body", "last_row"):
        assert isinstance(getattr(tb, z), Border)
    assert tb.spanning is None
    assert tb.first_row is None


# R: "a style that does not say align keeps each column's default alignment"
def test_style_without_align_keeps_column_defaults():
    df = {"Parameter": ["Age", "Sex"], "Value": ["75.1", "53%"]}

    def aligns(t):
        return [c.align for c in t.col_spec]

    sty = rr.rtf_table_style(border_header=rr.rtf_border(top=True, bottom=True))
    assert aligns(rr.rtftable(df, style=sty)) == ["left", "center"]
    assert aligns(rr.rtftable(df, style=rr.rtf_table_style_tfl())) == ["left", "center"]
    assert aligns(rr.as_rtftables(df, read_meta=False, style=sty)[0]) == ["left", "center"]
    assert aligns(rr.rtftable(df, style=rr.rtf_table_style(bold=True))) == ["left", "center"]
    assert aligns(rr.rtftable(df, style=rr.rtf_table_style(align="left"))) == ["left", "left"]
    assert aligns(rr.as_rtftables(df, read_meta=False,
                                  style=rr.rtf_table_style(align="right"))[0]) == \
        ["right", "right"]


# R: "rtf_table_style_with(): NULL resets, unnamed stops (#763)"
def test_style_with_none_resets():
    s = rr.rtf_table_style_with(rr.rtf_table_style_tfl(), align="center", bold=True)
    r = rr.rtf_table_style_with(s, align=None, bold=None)
    assert isinstance(r, TableStyle)
    assert r.align is None
    assert r.bold is False
    assert rr.rtf_table_style_with(r, align="left").align == "left"
    with pytest.raises(ValueError, match="Unknown style field"):
        rr.rtf_table_style_with(s, nope=1)
    with pytest.raises(TypeError, match="rtf_border"):
        rr.rtf_table_style_with(s, border_body=True)


# R: "style messages name the argument that was wrong (#763)"
def test_style_messages_name_the_argument():
    tb = rr.rtftable({"a": ["x"]})
    with pytest.raises(ValueError, match="header_align = "):
        rr.style_cols(tb, 0, header_align="middle")
    with pytest.raises(TypeError, match="body = "):
        rr.style_zone(tb, body=True)


# The print() texts above, line for line with R's (data-raw/xcheck/p5b_formats_r.R).
def test_print_texts_match_r():
    from helpers import p5_json

    r = p5_json("styles", "print")
    py = {
        "line_color": S("double", width=20, color="#FF0000"),
        "line_plain": S("single"),
        "border": rr.rtf_border(top=S("single"), bottom=S("dot", width=10, color="#00FF00")),
        "border_inside": rr.rtf_border(top=True, inside_h="double"),
        "table_border": _rtf_table_border(
            header=rr.rtf_border(top=S("single"), bottom=S("single", color="#123456")),
            body=rr.rtf_border(top=S("dot"))),
        "style_tfl": rr.rtf_table_style_tfl(),
        "style_center": rr.rtf_table_style_with(rr.rtf_table_style_tfl(), header_align="center"),
        "style_pad": rr.rtf_table_style(align="left", bold=True, cell_padding_left_twips=72,
                                        cell_padding_top_twips=20,
                                        border_group=rr.rtf_border(bottom=True)),
    }
    for k, obj in py.items():
        assert str(obj).split("\n") == r[k], k

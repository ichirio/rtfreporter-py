"""Port of R tests/testthat/test-border-inside.R (#342): one border type.
rtf_border() describes a selection; top / bottom / left / right are its outer
edges, inside_h / inside_v the rules inside it.  R's internal
.expand_table_border() / .rtf_table_border() are
rtfreporter.borders.expand_table_border / _rtf_table_border here."""

import re
import warnings

import pytest

import rtfreporter as rr
from rtfreporter.borders import _reset_deprecations, _rtf_table_border, expand_table_border

S = rr.rtf_border_line()
NONE = rr.rtf_border_line("none")


def FRAME(**kw):
    return rr.rtf_border(top=S, bottom=S, left=S, right=S, **kw)


def _df():
    return {"C": ["Age", "  Mean", "Sex", "  Male"], "A": ["", "62.1", "", "45"],
            "B": ["", "61.4", "", "41"]}


def _hdr():
    return rr.rtf_col_header([rr.col_cell(0, ""), rr.col_cell((1, 2), "Treatment Group")],
                             ["Characteristic", "Drug A", "Drug B"])


def _tbl(border):
    return rr.rtftable(_df(), col_header=_hdr(), column_widths_twips=[4320, 2880, 2880],
                       border=border)


def _sides(tbl):
    """Per table row, per cell: the edges it carries, from t/b/l/r ("-": none)."""
    rtf = rr.rtf_document().rtf_tables([tbl]).generate_rtfreport()
    rows = [r for r in rtf.split("\\row") if "trowd" in r]
    out = []
    for r in rows:
        cells = []
        for d in r.split("\\cellx")[:-1]:
            hits = sorted({h[-1] for h in re.findall(r"clbrdr[tblr]", d)})
            cells.append("".join(hits) if hits else "-")
        out.append(cells)
    return out


# -- constructor -------------------------------------------------------------------

# R: "rtf_border() carries inside_h / inside_v, defaulting to no rule"
def test_inside_slots_default_to_none():
    b = rr.rtf_border()
    assert b.inside_h is None and b.inside_v is None
    s = rr.rtf_border_line("double", 30)
    b = rr.rtf_border(inside_h=s, inside_v=s)
    assert b.inside_h == s and b.inside_v == s


# R: "rtf_border() validates the two new slots"
def test_inside_slots_validated():
    with pytest.raises(ValueError, match="inside_h"):
        rr.rtf_border(inside_h="wiggly")
    with pytest.raises(TypeError, match="inside_v"):
        rr.rtf_border(inside_v={"style": "single"})
    assert rr.rtf_border(inside_h=True).inside_h.style == "single"
    assert rr.rtf_border(inside_v="double").inside_v.style == "double"
    assert rr.rtf_border(inside_v=False).inside_v.style == "none"


# R: "inside_h / inside_v take the same values as the edges"
def test_inside_slots_take_edge_values():
    assert rr.rtf_border(inside_v=True).inside_v == rr.rtf_border_line()
    assert rr.rtf_border(inside_h="double").inside_h == rr.rtf_border_line("double")
    assert rr.rtf_border(inside_v=False).inside_v == rr.rtf_border_line("none")
    assert rr.rtf_border(inside_v=S).inside_v == S


# -- the one rule ------------------------------------------------------------------

# R: "a whole-table rtf_border frames the table and nothing else"
def test_whole_table_border_frames_only():
    sides = _sides(_tbl(FRAME()))
    assert "t" in sides[0][0]
    for i in range(1, 5):
        assert sides[i] == ["l", "-", "r"]
    assert sides[5] == ["bl", "b", "br"]


# R: "inside_h adds the rules between rows"
def test_inside_h_rules_between_rows():
    sides = _sides(_tbl(FRAME(inside_h=S)))
    for i in range(1, 6):
        assert sides[i] == ["bl", "b", "br"]


# R: "inside_v adds the rules between cells"
def test_inside_v_rules_between_cells():
    sides = _sides(_tbl(FRAME(inside_h=S, inside_v=S)))
    for i in range(1, 6):
        assert sides[i] == ["blr", "blr", "blr"]


# R: "edges are outer-only whether or not inside_* is named"
def test_edges_outer_only_either_way():
    assert _sides(_tbl(FRAME())) == _sides(_tbl(FRAME(inside_v=NONE)))


# R: "inside_v lands on cell boundaries, not column boundaries"
def test_inside_v_on_cell_boundaries():
    sides = _sides(_tbl(FRAME(inside_v=S)))
    assert len(sides[0]) == 2
    assert "l" in sides[0][0]
    assert "r" in sides[0][0]


# R: "a zone border reads the same way, scoped to that row kind"
def test_zone_border_scoped_to_row_kind():
    s1 = _sides(rr.style_zone(_tbl("none"), body=rr.rtf_border(bottom=S, inside_h=NONE)))
    for i in range(2, 5):
        assert s1[i] == ["-", "-", "-"]
    assert s1[5] == ["b", "b", "b"]
    s2 = _sides(rr.style_zone(_tbl("none"), body=rr.rtf_border(bottom=S, inside_h=S)))
    for i in range(2, 6):
        assert s2[i] == ["b", "b", "b"]


# R: "an interior horizontal rule is emitted once, not as both edges"
def test_interior_rule_emitted_once():
    sides = _sides(rr.style_zone(_tbl("none"), body=rr.rtf_border(inside_h=S)))
    for i in range(2, 5):
        assert sides[i] == ["b", "b", "b"]
    assert sides[5] == ["-", "-", "-"]


# -- expansion ---------------------------------------------------------------------

# R: ".expand_table_border() folds a whole-table border into the zones"
def test_expand_folds_whole_table_border():
    tb = expand_table_border(_rtf_table_border(outer=FRAME(), inside_h=S), has_header=True)
    assert tb.outer is None
    assert tb.inside_h is None
    assert tb.header.top == S
    assert tb.last_row.bottom == S
    assert tb.body.inside_h == S
    assert tb.body.inside_v is None


# R: ".expand_table_border() is a no-op when no shortcut is given"
def test_expand_noop_without_shortcut():
    tb = _rtf_table_border(body=rr.rtf_border(bottom=S))
    assert expand_table_border(tb) == tb


# R: "explicit zone arguments still win over a whole-table border"
def test_explicit_zones_win():
    tb = expand_table_border(_rtf_table_border(outer=FRAME(), inside_h=S,
                                               body=rr.rtf_border(inside_h=NONE)),
                             has_header=True)
    assert tb.body.inside_h.style == "none"
    assert tb.header.top.style == "single"


# R: "with no header, the table's top edge lands on the first data row"
def test_no_header_top_on_first_row():
    tb = expand_table_border(_rtf_table_border(outer=FRAME()), has_header=False)
    assert tb.header is None or tb.header.top is None
    assert tb.first_row.top.style == "single"


# R: "the tfl preset renders exactly as before and never warns"
def test_tfl_preset_renders_and_never_warns():
    _reset_deprecations()
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        sides = _sides(_tbl("tfl"))
    assert sides[0][0] == "t"
    assert sides[1] == ["b", "b", "b"]
    for i in range(2, 6):
        assert sides[i] == ["-", "-", "-"]


# -- building versus layering ---------------------------------------------------------

# R: "a call without `from` builds: unnamed sides are unset"
def test_fresh_call_builds():
    b2 = rr.rtf_border(bottom=True)
    assert b2.top is None
    assert b2.bottom.style == "single"


# R: "sides can differ in weight and colour within one call"
def test_sides_differ_in_one_call():
    b = rr.rtf_border(top=rr.rtf_border_line("single", 30, "#C9372C"),
                      bottom=rr.rtf_border_line("single", 15, "#1F6FEB"),
                      left=rr.rtf_border_line("double", 45, "#1A7F37"),
                      right=rr.rtf_border_line("double", 45, "#1A7F37"))
    assert (b.top.color, b.top.width) == ("#C9372C", 30)
    assert (b.bottom.color, b.bottom.width) == ("#1F6FEB", 15)
    assert b.left.style == "double"
    assert b.right.color == "#1A7F37"
    assert b.inside_h is None


# R: "layering happens where the border is attached, side by side"
def test_layering_where_attached():
    tbl = rr.style_zone(_tbl("none"),
                        header=rr.rtf_border(top=rr.rtf_border_line(color="#C9372C")))
    tbl = rr.style_zone(tbl, header=rr.rtf_border(bottom=rr.rtf_border_line(color="#1F6FEB")))
    h = tbl.border.header
    assert h.top.color == "#C9372C"
    assert h.bottom.color == "#1F6FEB"
    tbl = rr.style_zone(tbl, header=rr.rtf_border(top=False))
    assert tbl.border.header.top.style == "none"
    assert tbl.border.header.bottom.color == "#1F6FEB"


# R: "unset and erased are different states"
def test_unset_vs_erased():
    assert rr.rtf_border().top is None
    assert rr.rtf_border(all=False).top.style == "none"


# R: "FALSE and \"none\" are interchangeable"
def test_false_and_none_interchangeable():
    assert rr.rtf_border(top=True, bottom=False) == rr.rtf_border(top="single", bottom="none")
    assert rr.rtf_border(all=False) == rr.rtf_border(all="none")


# R: "a style name alone means that style at the default weight and colour"
def test_style_name_alone():
    b = rr.rtf_border(top="double", bottom="none")
    assert b.top == rr.rtf_border_line("double")
    assert b.top.width == 15
    assert b.top.color is None
    assert b.bottom.style == "none"

"""Port of R tests/testthat/test-element-style.R (#292, #299, #496): per-element
font size, row height, markup and alignment.  The R cases
test_num_format_rules.py / test_rtf_style.py did not cover yet ("a document with no per-element style
renders byte-identically" builds the same document twice in R, so it has
nothing to port).  R's
.resolve_element_metrics() / .default_row_height_twips() / .render_rtftable()
are rtfreporter.element_style / rtfreporter._commands / rtfreporter.render
here."""

import re

import pytest

import rtfreporter as rr
from rtfreporter import element_style as es
from rtfreporter._commands import default_row_height_twips as drh
from rtfreporter.render import render_rtftable

W = 9360


def _df():
    return {"a": ["x", "y"], "b": ["1", "2"]}


def _uniq(pattern, lines):
    seen = []
    for h in lines:
        for m in re.findall(pattern, h):
            if m not in seen:
                seen.append(m)
    return seen


def _lines(doc):
    return doc.generate_rtfreport().replace("\r\n", "\n").split("\n")


def _peek(doc, text):
    h = [ln for ln in _lines(doc) if text in ln]
    return {"fs": _uniq(r"\\fs[0-9]+", h), "trrh": _uniq(r"\\trrh-?[0-9]+", h),
            "align": _uniq(r"\\q[lrc]", h), "super": any("\\super" in ln for ln in h)}


# -- the resolver ------------------------------------------------------------------

# R: "an element font size drags the row height with it" and "a document row
# height does NOT survive an element font size"
def test_element_size_drags_height():
    assert es.resolve_element_metrics(24, None, 18, None) == (24, drh(24))
    assert es.resolve_element_metrics(24, None, 18, 500) == (24, drh(24))


# -- the table body ----------------------------------------------------------------

def _tbl_metrics(tbl, doc_fs=18, doc_rh=None):
    o = render_rtftable(tbl, W, font_half_points=doc_fs, doc_row_height=doc_rh)
    return {"fs": _uniq(r"\\fs[0-9]+", o), "trrh": _uniq(r"\\trrh-?[0-9]+", o)}


# R: "a table with no font size renders exactly as before"
def test_table_without_size():
    m = _tbl_metrics(rr.rtftable(_df(), border="none"))
    assert m["fs"] == []
    assert m["trrh"] == ["\\trrh230"]


# R: "rtftable(font_size_half_points = ) sets size and height"
def test_table_size_sets_height():
    m = _tbl_metrics(rr.rtftable(_df(), border="none", font_size_half_points=24))
    assert m["fs"] == ["\\fs24"]
    assert m["trrh"] == [f"\\trrh{drh(24)}"]


# R: "an explicit table row height beats the font-implied one"
def test_table_explicit_height():
    m = _tbl_metrics(rr.rtftable(_df(), border="none", font_size_half_points=24,
                                 row_height_twips=400))
    assert m["trrh"] == ["\\trrh400"]


# R: "the document row height is dropped when the table sets a size"
def test_table_size_drops_document_height():
    m = _tbl_metrics(rr.rtftable(_df(), border="none", font_size_half_points=24), doc_rh=500)
    assert m["trrh"] == [f"\\trrh{drh(24)}"]


# R: "row_height_twips = 0 still means automatic"
def test_row_height_zero_is_automatic():
    assert _tbl_metrics(rr.rtftable(_df(), border="none", row_height_twips=0))["trrh"] == []


# R: "rtftable() validates the font size" / "rtftable() validates them like
# everything else"
def test_rtftable_validates_font_and_size():
    with pytest.raises(ValueError, match="positive"):
        rr.rtftable(_df(), font_size_half_points=0)
    with pytest.raises((TypeError, ValueError), match="font family"):
        rr.rtftable(_df(), font=1)


# The table-body cases above, byte for byte with R's .render_rtftable()
# (data-raw/xcheck/p5b_formats_r.R).
def test_table_rows_match_r():
    from helpers import p5_json

    r = p5_json("element_style", "rows")
    t = rr.rtftable(_df(), border="none")
    t24 = rr.rtftable(_df(), border="none", font_size_half_points=24)
    assert render_rtftable(t, W) == r["plain"]
    assert render_rtftable(t24, W) == r["fs24"]
    assert render_rtftable(rr.rtftable(_df(), border="none", font_size_half_points=24,
                                       row_height_twips=400), W) == r["fs24_rh400"]
    assert render_rtftable(t24, W, doc_row_height=500) == r["fs24_docrh500"]
    assert render_rtftable(rr.rtftable(_df(), border="none", row_height_twips=0), W) == r["rh0"]


# -- the title / footnote blocks ------------------------------------------------------

def _doc(**kw):
    d = rr.rtf_document(style=rr.rtf_style(title_format="table"))
    d = rr.rtf_tables(d, rr.rtftable(_df(), border="tfl"))
    return rr.rtf_titles(d, ["MYTITLE"], **kw)


# R: "the blocks are unchanged when nothing is set"
def test_blocks_unchanged_by_default():
    d = rr.rtf_footnotes(_doc(), ["MYFOOT"])
    p = _peek(d, "MYTITLE")
    assert p["fs"] == []
    assert p["align"] == ["\\qc"]
    assert _peek(d, "MYFOOT")["align"] == ["\\ql"]


# R: "rtf_titles(font_size_half_points = ) sizes the block and its rows"
def test_title_size_sizes_block():
    p = _peek(rr.rtf_footnotes(_doc(font_size_half_points=28), ["MYFOOT"]), "MYTITLE")
    assert p["fs"] == ["\\fs28"]
    assert p["trrh"] == [f"\\trrh{drh(28)}"]


# R: "an explicit block row height wins there too"
def test_title_explicit_height():
    d = rr.rtf_footnotes(_doc(font_size_half_points=28, row_height_twips=500), ["MYFOOT"])
    assert _peek(d, "MYTITLE")["trrh"] == ["\\trrh500"]


# R: "rtf_footnotes() takes the same arguments"
def test_footnotes_take_same_arguments():
    q = _peek(rr.rtf_footnotes(_doc(), ["MYFOOT"], font_size_half_points=14, align="center"),
              "MYFOOT")
    assert q["fs"] == ["\\fs14"]
    assert q["align"] == ["\\qc"]
    assert q["trrh"] == [f"\\trrh{drh(14)}"]


# R: "align changes only the block asked for"
def test_align_changes_only_its_block():
    d = rr.rtf_footnotes(_doc(), ["MYFOOT"], align="right")
    assert _peek(d, "MYFOOT")["align"] == ["\\qr"]
    assert _peek(d, "MYTITLE")["align"] == ["\\qc"]


# R: "a row's own l / c / r slot beats the block default"
def test_row_slot_beats_block_align():
    d = rr.rtf_footnotes(_doc(), [[{"r": "MYFOOT"}]], align="center")
    assert _peek(d, "MYFOOT")["align"] == ["\\qr"]


# R: "markup can be turned on for one block only"
def test_markup_for_one_block():
    d = rr.rtf_document(style=rr.rtf_style(markup="none"))
    d = rr.rtf_tables(d, rr.rtftable(_df(), border="tfl"))
    d = rr.rtf_footnotes(d, ["^{a} MYFOOT"], markup="script")
    assert _peek(d, "MYFOOT")["super"]


# R: "the block style survives the text (paragraph) form"
def test_block_style_in_text_form():
    d = rr.rtf_document(style=rr.rtf_style(footnote_format="text"))
    d = rr.rtf_tables(d, rr.rtftable(_df(), border="tfl"))
    d = rr.rtf_footnotes(d, ["MYFOOT"], font_size_half_points=14, align="center")
    p = _peek(d, "MYFOOT")
    assert p["fs"] == ["\\fs14"]
    assert p["align"] == ["\\qc"]


# R: "rtf_titles() / rtf_footnotes() validate their style"
def test_blocks_validate_style():
    d = rr.rtf_tables(rr.rtf_document(), rr.rtftable(_df()))
    with pytest.raises(ValueError, match="positive"):
        rr.rtf_titles(d, ["t"], font_size_half_points=-1)
    with pytest.raises(ValueError, match="left"):
        rr.rtf_footnotes(d, ["f"], align="middle")


# -- the header / footer band ------------------------------------------------------------

def _hdr(**kw):
    d = rr.rtf_document().rtf_section(page=1, header=rr.rtf_header([{"l": "MYHDR"}], **kw))
    return _peek(rr.rtf_tables(d, rr.rtftable(_df(), border="tfl")), "MYHDR")


# R: "the band takes a font size, and its height follows"
def test_band_font_size_and_height():
    p = _hdr(font_size_half_points=28)
    assert "\\fs28" in p["fs"]
    assert p["trrh"] == [f"\\trrh{drh(28)}"]


# R: "an explicit band row height wins"
def test_band_explicit_height():
    assert _hdr(font_size_half_points=28, row_height_twips=450)["trrh"] == ["\\trrh450"]


# R: "rtf_footer() carries the same fields"
def test_footer_carries_fields():
    ft = rr.rtf_footer([{"l": "x"}], font_size_half_points=20, markup="none")
    assert ft.font_size_half_points == 20
    assert not ft.markup  # "none" resolves to no tokens


# -- the table's typography reaches the rendered rows (#299) ----------------------------------

def _ov(content):
    h = [ln for ln in _lines(rr.rtf_tables(rr.rtf_document(), content)) if "Mean" in ln]
    return {"f": _uniq(r"\\f[0-9]+(?![a-z0-9])", h), "fs": _uniq(r"\\fs[0-9]+", h),
            "trrh": _uniq(r"\\trrh-?[0-9]+", h)}


def _ovdf():
    return {"Parameter": ["Age", "  Mean"], "A": ["", "45.2"]}


# R: "rtftable(font_size_half_points = ) reaches the table"
def test_table_size_reaches_rows():
    o = _ov(rr.rtftable(_ovdf(), border="tfl", font_size_half_points=14))
    assert o["fs"] == ["\\fs14"]
    assert o["trrh"] == [f"\\trrh{drh(14)}"]


# R: "rtftable(font = ) reaches the table"
def test_table_font_reaches_rows():
    assert _ov(rr.rtftable(_ovdf(), border="tfl", font="Arial"))["f"] == ["\\f1"]


# R: "the table's own value survives when nothing overrides it"
def test_table_own_size_survives():
    assert _ov(rr.rtftable(_ovdf(), border="tfl", font_size_half_points=24))["fs"] == ["\\fs24"]


# R: "an explicit row height still wins over the font size's default"
def test_table_explicit_height_with_size():
    o = _ov(rr.rtftable(_ovdf(), border="tfl", font_size_half_points=14, row_height_twips=300))
    assert o["fs"] == ["\\fs14"]
    assert o["trrh"] == ["\\trrh300"]


# R: "the font size reaches every page of an as_rtftables() list"
def test_size_reaches_every_page():
    pages = rr.as_rtftables(_ovdf(), border="tfl", font_size_half_points=14)
    assert all(p.font_size_half_points == 14 for p in pages)


# R: "a block size without a font registers no font named after it (#496)"
def test_block_size_registers_no_font():
    df = {"A": ["x", "y"], "B": [1, 2]}
    doc = rr.rtf_tables(rr.rtf_document(), rr.as_rtftables(df))
    doc = rr.rtf_titles(doc, [["Title"]], font_size_half_points=22)
    doc = rr.rtf_footnotes(doc, [["Note a", "Note b"]], font_size_half_points=16)
    lines = _lines(doc)
    assert not any("fcharset0 16;" in ln or "fcharset0 22;" in ln for ln in lines)
    assert not any(re.search(r"\\f1\b", ln) for ln in lines)
    assert any("\\fs16 " in ln for ln in lines)
    assert any("\\fs22 " in ln for ln in lines)

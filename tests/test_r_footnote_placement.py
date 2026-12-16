"""Port of R tests/testthat/test-footnote-placement.R: the footnote block
follows its content's placement as the title block does (R #968) -- a centred
figure or table has its footnote rows centred (\\trqc) under it, a
right-aligned one \\trqr, a left one nothing -- and the characters of a report
(\\uN? escapes, sub- and superscripts, a Japanese line in the east_asian
slot).  The documents are compared byte for byte with R's
(data-raw/xcheck/p5b_assemble_r.R; the picture is R's fixture
validation/dot.png)."""

import re
from pathlib import Path

import rtfreporter as rr

D = Path(__file__).parent / "xcheck_golden" / "p5b_assemble" / "footnote_placement"
PNG = str(D / "dot.png")


def _golden(id):
    return (D / f"{id}.rtf").read_bytes().decode("ascii").replace("\r\n", "\n")


def _render(doc):
    return doc.generate_rtfreport().replace("\r\n", "\n")


def _same(doc, id):
    txt = _render(doc)
    assert txt == _golden(id)
    return txt


def _doc_fig(align, style=None):
    return (rr.rtf_document(style=style).rtf_section(page=1, header=None, footer=None)
            .rtf_figures([rr.rtfplot(PNG, width_twips=4320, height_twips=2880, align=align)],
                         titles="Figure 14.2.1", footnotes=[["Note A", "Note B"]]))


def _doc_tbl(align, style=None):
    tb = rr.rtftable({"A": [1], "B": ["x"]}, table_align=align)
    return (rr.rtf_document(style=style).rtf_section(page=1, header=None, footer=None)
            .rtf_tables([tb], titles=[["Table 14.1.1", "Summary"]],
                        footnotes=[["Note A", "Note B"]]))


def _rows(txt, text):
    return [r for r in re.findall(r"\\trowd[^\n]*", txt) if text in r]


def _fn(txt):
    return _rows(txt, "Note ")


def _last_cellx(rows):
    return [int(re.findall(r"cellx([0-9]+)", r)[-1]) for r in rows]


# R: FT-PL4001 [FR-DC383]
def test_centred_figure_footnote_rows_are_centred():
    fn = _fn(_same(_doc_fig("center"), "fig_center"))
    assert len(fn) == 2
    assert all("\\trqc" in r for r in fn)
    assert not any("\\trqr" in r for r in fn)


# R: FT-PL4002 [FR-DC383]
def test_right_figure_footnote_rows_are_right():
    fn = _fn(_same(_doc_fig("right"), "fig_right"))
    assert len(fn) == 2
    assert all("\\trqr" in r for r in fn)
    assert not any("\\trqc" in r for r in fn)


# R: FT-PL4003 [FR-DC383]
def test_left_figure_footnote_rows_carry_neither():
    fn = _fn(_same(_doc_fig("left"), "fig_left"))
    assert len(fn) == 2
    assert not any("\\trqc" in r or "\\trqr" in r for r in fn)


# R: FT-PL4004 [FR-DC383]
def test_table_footnote_rows_follow_table_align():
    fc = _fn(_same(_doc_tbl("center"), "tbl_center"))
    fr = _fn(_same(_doc_tbl("right"), "tbl_right"))
    fl = _fn(_same(_doc_tbl("left"), "tbl_left"))
    assert len(fc) == 2
    assert all("\\trqc" in r for r in fc)
    assert all("\\trqr" in r for r in fr)
    assert not any(re.search(r"\\trq[cr]", r) for r in fl)


# R: FT-PL4005 [FR-DC383]
def test_footnote_width_page_keeps_the_placement():
    fc = _fn(_same(_doc_fig("center", rr.rtf_style(footnote_width="page")), "fig_center_page"))
    assert len(fc) == 2
    assert all("\\trqc" in r for r in fc)
    assert all("\\cellx13680" in r for r in fc)
    fl = _fn(_same(_doc_fig("left", rr.rtf_style(footnote_width="page")), "fig_left_page"))
    assert not any(re.search(r"\\trq[cr]", r) for r in fl)


# R: FT-PL4006 [FR-DC383]
def test_title_keeps_its_placement_bands_stay_at_the_margin():
    txt = _same(_doc_tbl("center", rr.rtf_style(title_format="table")), "tbl_title_table")
    ti = _rows(txt, "Table 14.1.1")
    assert len(ti) == 1
    assert all("\\trqc" in r for r in ti)
    doc = (rr.rtf_document()
           .rtf_section(page=1, header=rr.rtf_header([{"l": "HDR"}]),
                        footer=rr.rtf_footer([{"l": "FTR"}]))
           .rtf_figures([rr.rtfplot(PNG, width_twips=4320, height_twips=2880)],
                        footnotes="Note A"))
    txt = _same(doc, "fig_bands")
    assert all("\\trqc" in r for r in _rows(txt, "Note A"))
    assert not any(re.search(r"\\trq[cr]", r) for r in _rows(txt, "HDR"))
    assert not any(re.search(r"\\trq[cr]", r) for r in _rows(txt, "FTR"))


# R: FT-PL4007 [FR-DC383]
def test_text_footnotes_have_no_table_placement():
    txt = _same(_doc_fig("center", rr.rtf_style(footnote_format="text")), "fig_center_text")
    assert not any(re.search(r"\\trq[cr]", r) for r in _rows(txt, "Note A"))
    assert "Note A" in txt


def _doc_narrow(align):
    tb = rr.rtftable({"A": [1], "B": ["x"]}, table_align=align, table_width_twips=6000)
    return (rr.rtf_document().rtf_section(page=1, header=None, footer=None)
            .rtf_tables([tb], footnotes=[["Note A", "Note B"]]))


# R: FT-PL4008 [FR-DC383]
def test_footnote_as_wide_as_a_narrow_table():
    for al in ("center", "left"):
        txt = _same(_doc_narrow(al), f"narrow_{al}")
        assert all(w == 6000 for w in _last_cellx(_rows(txt, "x")))
        assert _last_cellx(_fn(txt)) == [6000, 6000]
    fn = _fn(_render(_doc_narrow("center")))
    assert all("\\trqc" in r for r in fn)


# R: FT-PL4009 [FR-DC383]
def test_figure_footnote_as_wide_as_the_picture():
    fn = _fn(_render(_doc_fig("center")))
    assert _last_cellx(fn) == [4320, 4320]
    assert all("\\trqc" in r for r in fn)


# R: FT-PL4010 [FR-DC383]
def test_footnote_width_page_under_a_narrow_table():
    doc = (rr.rtf_document(style=rr.rtf_style(footnote_width="page"))
           .rtf_section(page=1, header=None, footer=None)
           .rtf_tables([rr.rtftable({"A": [1], "B": ["x"]}, table_width_twips=6000)],
                       footnotes=[["Note A", "Note B"]]))
    assert _last_cellx(_fn(_same(doc, "narrow_page"))) == [13680, 13680]


def _wc_doc():
    df = {"a": ["n", "Mean"], "b": ["24", "1.0"]}
    return (rr.rtf_document(page=rr.rtf_page(orientation="landscape"),
                            font_table=[{"name": {"latin": "Courier New",
                                                  "east_asian": "MS Gothic"}}],
                            font_lang={"east_asian": "ja"},
                            watermark=rr.rtf_watermark("DRAFT"))
            .rtf_tables(rr.rtftable(df, border="tfl", col_header=[
                "A", "Plasma (ng/mL); \u03bb_{z} = 0.18 h^{-1}, t\u00bd = 3.8 h"]))
            .rtf_footnotes([[
                "C_{max} (\u03bcg/mL); AUC in ng\u00b7h/mL; \u03bb_{z}; t\u00bd.",
                "Mean \u00b1 SD; \u2264 0.500 ng/mL; \u2265 80%; 25 \u00b0C.",
                "\u6ce8: \u6570\u5024"]]))


# R: FT-PL4011 [FR-DC338 FR-TB558]
def test_report_characters_are_uN_escapes_with_sub_and_superscripts():
    txt = _same(_wc_doc(), "characters")
    assert "\\u955?{\\sub z} = 0.18 h{\\super -1}, t\\u189? = 3.8 h" in txt
    assert "C{\\sub max} (\\u956?g/mL); AUC in ng\\u183?h/mL; \\u955?{\\sub z}; t\\u189?." in txt
    assert "Mean \\u177? SD; \\u8804? 0.500 ng/mL; \\u8805? 80%; 25 \\u176?C." in txt
    assert all(ord(c) <= 127 for c in txt)


# R: FT-PL4012 [FR-DC338 FR-DC339]
def test_japanese_line_in_the_east_asian_font():
    txt = _render(_wc_doc())
    assert "\\f1\\fnil\\fcharset128 MS Gothic;" in txt
    ja = [ln for ln in txt.split("\n") if "\\u27880?: \\u25968?\\u20516?" in ln]
    assert len(ja) == 1
    assert "\\dbch\\af1\\langfe1041\\loch\\f0 \\u27880?" in ja[0]

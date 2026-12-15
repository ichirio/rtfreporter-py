"""The R 0.9.0 style keys rtf_style() sets: top / bottom padding, band colour,
title border (#27).  Byte parity with R is in test_xcheck_vs_r."""

import rtfreporter as rr


def _doc(style=None):
    doc = rr.rtf_document(style=style, font_table=None)
    return rr.rtf_tables(doc, [rr.rtftable({"A": ["x"], "B": [1]})],
                         titles=[["T"]], footnotes=[["F"]])


def test_top_bottom_padding_reaches_the_table_and_the_bands():
    st = rr.rtf_style(cell_padding_top_twips=60, cell_padding_bottom_twips=40,
                      title_format="table")
    doc = rr.rtf_section(_doc(st), header=rr.rtf_header(["H"]),
                         footer=rr.rtf_footer(["Ft"]))
    rtf = doc.generate_rtfreport()
    assert "\\clpadl60\\clpadfl3\\clpadb40\\clpadfb3\\cellx" in rtf
    assert rtf.count("\\clpadl60") >= 4  # table, title, footnote, bands


def test_the_tables_own_padding_wins():
    st = rr.rtf_style(cell_padding_top_twips=60)
    doc = rr.rtf_tables(rr.rtf_document(style=st), [
        rr.rtftable({"A": [1]}, cell_padding_top_twips=7)])
    rtf = doc.generate_rtfreport()
    assert "\\clpadl7\\clpadfl3" in rtf and "\\clpadl60" not in rtf


def test_no_padding_writes_nothing():
    assert "\\clpad" not in _doc().generate_rtfreport()


def test_band_color():
    hdr = rr.rtf_header(["H"], color="#c00000")
    doc = rr.rtf_section(_doc(rr.rtf_style(color="#7f7f7f")), header=hdr,
                         footer=rr.rtf_footer(["Ft"]))
    rtf = doc.generate_rtfreport()
    assert "\\red192\\green0\\blue0;" in rtf and "\\red127\\green127\\blue127;" in rtf
    assert "\\cf3 H\\cf1 " in rtf and "\\cf4 Ft\\cf1 " in rtf


def test_title_border_in_the_table_form():
    b = rr.rtf_border(top=True, bottom=True)
    rtf = rr.rtf_titles(
        _doc(rr.rtf_style(title_format="table")), [["T"]], border=b
    ).generate_rtfreport()
    assert "\\clbrdrt\\brdrs\\brdrw15\\clbrdrb\\brdrs\\brdrw15\\clvertalt" in rtf


def test_title_border_through_rtf_style():
    st = rr.rtf_style(title_format="table", titles={"border": rr.rtf_border(bottom=True)})
    assert "\\clbrdrb\\brdrs\\brdrw15\\clvertalt" in _doc(st).generate_rtfreport()

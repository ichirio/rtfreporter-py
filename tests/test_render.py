"""Tests for the renderer output structure and the document driver."""

from helpers import assert_valid_rtf
from rtfreporter import (
    Page,
    RtfDocument,
    col_cell,
    rtf_footer,
    rtf_header,
    rtf_style,
    rtftable,
)
from rtfreporter.render import compute_cellx


def _simple_doc():
    return RtfDocument().rtf_tables(
        {"A": [1, 2], "B": ["x", "y"]}, titles=[["T"]], footnotes=[["F"]]
    )


def test_document_header_tokens():
    rtf = _simple_doc().generate_rtfreport()
    assert rtf.startswith("{\\rtf1\\ansi\\ansicpg1252")
    assert r"{\fonttbl{\f0\fnil\fcharset0 Courier New;}}" in rtf
    assert r"\colortbl" in rtf


def test_landscape_letter_geometry():
    rtf = _simple_doc().generate_rtfreport()
    # 11 x 8.5 in landscape = 15840 x 12240 twips; 0.75" margins = 1080 twips.
    assert r"\paperw15840\paperh12240\landscape" in rtf
    assert r"\margl1080\margr1080\margt1080\margb1080" in rtf


def test_portrait_a4_geometry():
    doc = RtfDocument(page=Page(paper_size="a4", orientation="portrait")).rtf_tables({"A": [1]})
    rtf = doc.generate_rtfreport()
    assert r"\landscape" not in rtf.split(r"\sectd")[0]
    # A4 portrait ~ 11905 x 16838 twips.
    assert r"\paperw11905\paperh16838" in rtf


def test_table_rows_and_cells_balanced():
    rtf = _simple_doc().generate_rtfreport()
    assert_valid_rtf(rtf)
    # header row + 2 data rows = 3 \trowd for the table (plus maybe title/footnote)
    assert rtf.count(r"\trowd") >= 3


def test_data_row_values_present():
    rtf = _simple_doc().generate_rtfreport()
    assert r"x\cell" in rtf and r"y\cell" in rtf


def test_header_footer_bands():
    doc = (
        RtfDocument()
        .rtf_section(
            header=rtf_header([{"l": "Proto", "r": "Page {AUTO_PAGE}"}]),
            footer=rtf_footer([{"c": "CONF"}]),
        )
        .rtf_tables({"A": [1]})
    )
    rtf = doc.generate_rtfreport()
    assert r"{\header " in rtf and r"{\footer " in rtf
    assert r"\chpgn" in rtf
    assert "CONF" in rtf


def test_pagination_multiple_pages_page_break():
    doc = RtfDocument().rtf_tables([rtftable({"A": [1]}), rtftable({"A": [2]})])
    rtf = doc.generate_rtfreport()
    assert r"\page" in rtf  # page break between the two pages


def test_sections_use_section_break():
    doc = (
        RtfDocument()
        .rtf_section(header=rtf_header([{"c": "Sec1"}]), page=1)
        .rtf_tables({"A": [1]})
        .rtf_section(header=rtf_header([{"c": "Sec2"}]), page=2)
        .rtf_tables({"A": [2]})
    )
    rtf = doc.generate_rtfreport()
    assert r"\sect" in rtf
    assert "Sec1" in rtf and "Sec2" in rtf


def test_static_page_token_promotes_to_sections():
    doc = (
        RtfDocument()
        .rtf_section(header=rtf_header([{"r": "Page {PAGE}"}]))
        .rtf_tables([rtftable({"A": [1]}), rtftable({"A": [2]})])
    )
    rtf = doc.generate_rtfreport()
    # Each sub-page gets its own section so {PAGE} bakes a distinct number.
    assert "Page 1" in rtf and "Page 2" in rtf


def test_compute_cellx_relative_widths():
    tbl = rtftable({"A": [1], "B": [1], "C": [1]}, col_rel_width=[2, 1, 1], table_width_twips=8000)
    cellx = compute_cellx(3, 10000, tbl)
    assert cellx[-1] == 8000  # last absorbs rounding drift
    assert cellx[0] == 4000


def test_compute_cellx_absolute_widths():
    tbl = rtftable({"A": [1], "B": [1]}, column_widths_twips=[2880, 1440])
    assert compute_cellx(2, 10000, tbl) == [2880, 4320]


def test_font_size_style():
    doc = RtfDocument(style=rtf_style(font_size_half_points=20)).rtf_tables({"A": [1]})
    rtf = doc.generate_rtfreport()
    assert r"\fs20" in rtf


def test_spanning_header_group_underline():
    tbl = rtftable(
        {"Base": ["Low"], "A1": [1], "A2": [2], "B1": [3], "B2": [4]},
        col_header=[
            [col_cell((1, 2), "Grp A"), col_cell((3, 4), "Grp B")],
            ["Base", "n", "pct", "n", "pct"],
        ],
        border="tfl",
    )
    rtf = RtfDocument().rtf_tables(tbl).generate_rtfreport()
    # The multi-column spanning cell gets a bottom rule (group underline).
    assert "Grp A" in rtf
    assert r"\clbrdrb\brdrs" in rtf
    assert_valid_rtf(rtf)


def test_none_border_document():
    rtf = RtfDocument().rtf_tables(rtftable({"A": [1]}, border="none")).generate_rtfreport()
    assert_valid_rtf(rtf)
    # No cell borders drawn anywhere in the body.
    body = rtf.split(r"\sectd")[-1]
    assert r"\clbrdr" not in body

"""Document assembly and RTF generation (document-rendering, rtf-generation)."""

from helpers import assert_valid_rtf
from rtfreporter import (
    Page,
    RtfDocument,
    rtf_footer,
    rtf_header,
    rtf_style,
    rtftable,
)


def _doc():
    return RtfDocument().rtf_tables(
        {"A": [1, 2], "B": ["x", "y"]}, titles=[["T"]], footnotes=[["F"]]
    )


# -- header / preamble --------------------------------------------------------

def test_rtf_header_open():
    assert _doc().generate_rtfreport().startswith("{\\rtf1\\ansi\\ansicpg1252")


def test_font_table_courier():
    assert "{\\fonttbl{\\f0\\fnil\\fcharset0 Courier New;}}" in _doc().generate_rtfreport()


def test_color_table_present():
    assert "\\colortbl" in _doc().generate_rtfreport()


def test_landscape_letter_geometry():
    rtf = _doc().generate_rtfreport()
    assert "\\paperw15840\\paperh12240\\landscape" in rtf
    assert "\\margl1080\\margr1080\\margt1080\\margb1080" in rtf


def test_portrait_no_landscape_in_preamble():
    rtf = RtfDocument(page=Page(orientation="portrait")).rtf_tables({"A": [1]}).generate_rtfreport()
    assert "\\landscape" not in rtf.split("\\sectd")[0]


def test_custom_font_family():
    doc = RtfDocument(style=rtf_style(font="Arial")).rtf_tables({"A": [1]})
    assert "Arial;" in doc.generate_rtfreport()


def test_font_size_command():
    doc = RtfDocument(style=rtf_style(font_size_half_points=20)).rtf_tables({"A": [1]})
    assert "\\fs20" in doc.generate_rtfreport()


def test_document_closes_with_brace():
    assert _doc().generate_rtfreport().rstrip().endswith("}")


# -- data content -------------------------------------------------------------

def test_data_values_present():
    rtf = _doc().generate_rtfreport()
    assert "x\\cell" in rtf and "y\\cell" in rtf


def test_row_counts_balanced():
    assert_valid_rtf(_doc().generate_rtfreport())


def test_ascii_safe_unicode_escaped():
    rtf = RtfDocument().rtf_tables({"A": ["café ±"]}).generate_rtfreport()
    assert all(ord(c) < 128 for c in rtf)
    assert "\\u177?" in rtf


# -- sections and page breaks -------------------------------------------------

def test_two_pages_page_break():
    rtf = (
        RtfDocument().rtf_tables([rtftable({"A": [1]}), rtftable({"A": [2]})]).generate_rtfreport()
    )
    assert "\\page" in rtf


def test_header_and_footer_bands():
    doc = (
        RtfDocument()
        .rtf_section(
            header=rtf_header([{"l": "P", "r": "Page {AUTO_PAGE}"}]),
            footer=rtf_footer([{"c": "CONF"}]),
        )
        .rtf_tables({"A": [1]})
    )
    rtf = doc.generate_rtfreport()
    assert "{\\header " in rtf and "{\\footer " in rtf
    assert "\\chpgn" in rtf
    assert "CONF" in rtf


def test_static_page_token_bakes_numbers():
    doc = (
        RtfDocument()
        .rtf_section(header=rtf_header([{"r": "Page {PAGE}"}]))
        .rtf_tables([rtftable({"A": [1]}), rtftable({"A": [2]})])
    )
    rtf = doc.generate_rtfreport()
    assert "Page 1" in rtf and "Page 2" in rtf


def test_section_inherits_previous_header():
    doc = (
        RtfDocument()
        .rtf_section(header=rtf_header([{"c": "Hdr"}]), page=1)
        .rtf_tables({"A": [1]})
        .rtf_section(page=2)  # header=None -> inherit
        .rtf_tables({"A": [2]})
    )
    rtf = doc.generate_rtfreport()
    assert rtf.count("Hdr") >= 2


def test_two_sections_distinct_headers():
    doc = (
        RtfDocument()
        .rtf_section(header=rtf_header([{"c": "Sec1"}]), page=1)
        .rtf_tables({"A": [1]})
        .rtf_section(header=rtf_header([{"c": "Sec2"}]), page=2)
        .rtf_tables({"A": [2]})
    )
    rtf = doc.generate_rtfreport()
    assert "Sec1" in rtf and "Sec2" in rtf


def test_empty_document_valid():
    rtf = RtfDocument().generate_rtfreport()
    assert rtf.startswith("{\\rtf1") and rtf.rstrip().endswith("}")


# -- functional layer ---------------------------------------------------------

def test_save_no_overwrite_raises(tmp_path):
    import pytest

    p = tmp_path / "out.rtf"
    p.write_text("existing")
    with pytest.raises(FileExistsError):
        RtfDocument().rtf_tables({"A": [1]}).generate_rtfreport(str(p), overwrite=False)


def test_add_figure_and_table_mixed(tmp_path):
    doc = RtfDocument().rtf_tables({"A": [1]}).rtf_tables({"B": [2]})
    assert_valid_rtf(doc.generate_rtfreport())


def test_add_table_with_rtftable_object():
    t = rtftable({"A": [1]}, border="none")
    rtf = RtfDocument().rtf_tables(t).generate_rtfreport()
    assert_valid_rtf(rtf)


def test_color_table_registers_custom():
    from rtfreporter import style_body

    doc = RtfDocument().rtf_tables(style_body(rtftable({"A": [1]}), color="#123456"))
    assert "\\red18\\green52\\blue86" in doc.generate_rtfreport()


def test_rtf_tables_named_pages_of_dicts_of_columns():
    # R: rtf_tables(doc, list(Demographics = df1, Vitals = df2)) -- a dict
    # whose values are dicts of columns is named pages, as with DataFrames
    import pandas as pd

    import rtfreporter as rr

    pages = {"Demographics": {"a": ["x", "y"], "b": [1, 2]}, "Vitals": {"a": ["z"], "b": [3]}}
    want = rr.rtf_document().rtf_tables(
        {k: pd.DataFrame(v) for k, v in pages.items()}).generate_rtfreport()
    assert rr.rtf_document().rtf_tables(pages).generate_rtfreport() == want

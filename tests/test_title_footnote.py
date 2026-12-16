"""Title and footnote rendering (title-footnote)."""

import pytest

from helpers import assert_valid_rtf
from rtfreporter import RtfDocument, rtf_style, rtftable


def test_title_text_centered_paragraph():
    rtf = RtfDocument().rtf_tables({"A": [1]}, titles=[["My Title"]]).generate_rtfreport()
    assert "\\pard\\qc" in rtf
    assert "My Title" in rtf


def test_title_multiple_lines():
    rtf = RtfDocument().rtf_tables({"A": [1]}, titles=[["L1", "L2", "L3"]]).generate_rtfreport()
    assert "L1" in rtf and "L2" in rtf and "L3" in rtf


def test_title_blank_line_kept():
    rtf = RtfDocument().rtf_tables({"A": [1]}, titles=[["A", "", "B"]]).generate_rtfreport()
    # blank title line -> an empty paragraph
    assert rtf.count("\\par") >= 3


def test_footnote_table_has_no_rule_by_default():
    # R test-tm-gaps-g4.R FT-TB3039 [FR-TB173]: the footnote row is left-aligned
    # and carries no border control words by default
    rtf = RtfDocument().rtf_tables({"A": [1]}, footnotes=[["Source: X"]]).generate_rtfreport()
    assert "\\trowd\\trrh230\\cellx13680\\ql\\li0\\ri0 Source: X\\cell\\row" in rtf


def test_footnote_default_form_is_table():
    # footnote renders as a bordered content-width table cell/row
    rtf = RtfDocument().rtf_tables({"A": [1]}, footnotes=[["note text"]]).generate_rtfreport()
    assert "note text\\cell" in rtf


def test_title_as_string():
    rtf = RtfDocument().rtf_tables({"A": [1]}, titles=["Solo"]).generate_rtfreport()
    assert "Solo" in rtf


def test_footnote_text_format_option():
    doc = RtfDocument(style=rtf_style(footnote_format="text")).rtf_tables(
        {"A": [1]}, footnotes=[["note"]]
    )
    rtf = doc.generate_rtfreport()
    assert "note" in rtf


def test_title_table_format_option():
    doc = RtfDocument(style=rtf_style(title_format="table")).rtf_tables(
        {"A": [1]}, titles=[["Titled"]]
    )
    rtf = doc.generate_rtfreport()
    assert "Titled" in rtf


def test_title_dict_row_bold_default():
    rtf = RtfDocument().rtf_tables({"A": [1]}, titles=[[{"text": "Bold?"}]]).generate_rtfreport()
    assert "\\b Bold?\\b0" in rtf


def test_title_dict_align_left():
    rtf = (
        RtfDocument()
        .rtf_tables({"A": [1]}, titles=[[{"text": "Left", "align": "left"}]])
        .generate_rtfreport()
    )
    assert "\\pard\\ql" in rtf


def test_footnote_per_row_styling_is_gone():
    # R #296: the footnote uses the page footer's row model; per-row styling
    # lists are an error pointing at the block-level arguments.
    doc = RtfDocument().rtf_tables({"A": [1]}, footnotes=[[{"text": "u", "underline": True}]])
    with pytest.raises(ValueError, match="Per-row styling"):
        doc.generate_rtfreport()


def test_footnote_row_left_and_right_cells():
    # A footnote row is c(l = , c = , r = ), as rtf_footer() takes it, so
    # "Source" on the left and a run date on the right fit on one line.
    doc = RtfDocument().rtf_tables({"A": [1]}, footnotes=[[{"l": "Source: ADSL", "r": "Run 1"}]])
    rtf = doc.generate_rtfreport()
    fn = rtf.split("{\\pard\\fs2\\par}")[-1]
    assert "\\ql\\li0\\ri0 Source: ADSL\\cell" in fn
    assert "\\qr\\li0\\ri0 Run 1\\cell" in fn


def test_footnote_named_row_needs_table_form():
    doc = RtfDocument(style=rtf_style(footnote_format="text")).rtf_tables(
        {"A": [1]}, footnotes=[[{"l": "a", "r": "b"}]]
    )
    with pytest.raises(ValueError, match="table form"):
        doc.generate_rtfreport()


def test_title_and_footnote_valid_rtf():
    rtf = (
        RtfDocument()
        .rtf_tables({"A": [1]}, titles=[["T", "", "T2"]], footnotes=[["F1", "F2"]])
        .generate_rtfreport()
    )
    assert_valid_rtf(rtf)


def test_no_title_no_footnote_still_valid():
    assert_valid_rtf(RtfDocument().rtf_tables({"A": [1]}).generate_rtfreport())


def test_title_special_chars_escaped():
    rtf = RtfDocument().rtf_tables({"A": [1]}, titles=[["a{b}"]]).generate_rtfreport()
    assert "a\\{b\\}" in rtf


def test_table_titles_attribute_used_as_default():
    t = rtftable({"A": [1]})
    t.titles = ["FromTable"]
    rtf = RtfDocument().rtf_tables(t).generate_rtfreport()
    assert "FromTable" in rtf

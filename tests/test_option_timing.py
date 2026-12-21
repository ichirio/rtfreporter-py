"""The options are read when R reads them.

R reads the page options and ``rtfreporter.font_lang`` in ``rtf_document()``:
an option set only around making the document still sets the page and the
language.  ``fit_listing_widths()`` with no page takes the margin options.
The expected lines are R's (rtfreporter origin/next, 2026-12-17): set the
option, make the document, clear the option, render."""

import pytest

import rtfreporter as rr
from rtfreporter.listing import _writable_twips


def _made_with(**opt):
    old = rr.rtfreporter_options(**opt)
    try:
        doc = rr.rtf_document().rtf_tables({"A": ["年"]})
    finally:
        rr.rtfreporter_options(**old)
    return doc.generate_rtfreport().replace("\r\n", "\n").split("\n")


@pytest.mark.parametrize("name,value,line", [
    ("page.paper_size", "a4", "\\paperw16838\\paperh11905\\landscape\\margl1080\\margr1080"
     "\\margt1080\\margb1080\\headery1080\\footery1080\\widowctrl\\fs18"),
    ("page.orientation", "portrait", "\\paperw12240\\paperh15840\\margl1080\\margr1080"
     "\\margt1080\\margb1080\\headery1080\\footery1080\\widowctrl\\fs18"),
    ("page.margin_top_in", 1, "\\paperw15840\\paperh12240\\landscape\\margl1080\\margr1080"
     "\\margt1440\\margb1080\\headery1440\\footery1080\\widowctrl\\fs18"),
    ("page.margin_bottom_in", 1, "\\paperw15840\\paperh12240\\landscape\\margl1080\\margr1080"
     "\\margt1080\\margb1440\\headery1080\\footery1440\\widowctrl\\fs18"),
    ("page.margin_left_in", 1.5, "\\paperw15840\\paperh12240\\landscape\\margl2160"
     "\\margr1080\\margt1080\\margb1080\\headery1080\\footery1080\\widowctrl\\fs18"),
    ("page.margin_right_in", 1.5, "\\paperw15840\\paperh12240\\landscape\\margl1080"
     "\\margr2160\\margt1080\\margb1080\\headery1080\\footery1080\\widowctrl\\fs18"),
])
def test_page_option_read_when_the_document_is_made(name, value, line):
    assert line in _made_with(**{name: value})


def test_font_lang_option_read_when_the_document_is_made():
    x = _made_with(font_lang={"east_asian": "ja"})
    assert x[0] == ("{\\rtf1\\ansi\\ansicpg1252\\deff0\\deflang1033"
                    "\\adeff0\\stshfdbch0\\stshfloch0\\stshfhich0\\stshfbi0\\deflangfe1041\\uc1")


def test_listing_width_with_no_page_takes_the_margin_options():
    # R .listing_writable_twips(NULL): Letter landscape (the paper options are
    # not read there), less the margin options
    assert _writable_twips(None) == 13680
    old = rr.rtfreporter_options(**{"page.paper_size": "a4", "page.orientation": "portrait",
                                    "page.margin_left_in": 0.75})
    try:
        assert _writable_twips(None) == 13680
        rr.rtfreporter_options(**{"page.margin_left_in": 2})
        assert _writable_twips(None) == 11880
    finally:
        rr.rtfreporter_options(**old)

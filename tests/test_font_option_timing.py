"""The font option is read when the document is made, as R reads it: R's
``options(rtfreporter.font = "Arial")`` set around ``rtf_document()`` alone
writes Arial in the font table, R giving ``{\\fonttbl{\\f0\\fnil\\fcharset0
Arial;}}`` (rtfreporter origin/next, 2026-12-16)."""

import rtfreporter as rr


def test_font_option_read_when_the_document_is_made():
    old = rr.rtfreporter_options(font="Arial")
    try:
        doc = rr.rtf_document().rtf_tables({"A": [1]})
    finally:
        rr.rtfreporter_options(**old)
    rtf = doc.generate_rtfreport()
    assert "{\\fonttbl{\\f0\\fnil\\fcharset0 Arial;}}" in rtf

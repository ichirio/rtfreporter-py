"""R tests/testthat/test-cov-report-misc.R, ported (P5d batch a).

A page orientation option that is not valid, a font_table entry given as a
bare slot mapping, and a font name no East Asian code page writes.  The
print() blocks of an rtfreport / an rtf_block are not ported: Python's report
and blocks are internal, with no print().
"""

import os

import pandas as pd
import pytest

import rtfreporter as rr


@pytest.fixture(autouse=True)
def _reset_options():
    rr.rtfreporter_reset_defaults()
    yield
    rr.rtfreporter_reset_defaults()


# R: "generate_rtfreport() refuses an orientation option that is not landscape / portrait"
def test_orientation_option_not_landscape_or_portrait_is_refused(tmp_path):
    rr.rtfreporter_options(**{"page.orientation": "sideways"})
    # (Python checks the page where it reads the option, in rtf_document();
    # R checks it at generate_rtfreport(): the same message either way)
    with pytest.raises(ValueError) as e:
        doc = rr.rtf_tables(rr.rtf_document(page={"paper_size": "a4"}),
                            rr.as_rtftables(pd.DataFrame({"A": [1]})))
        rr.generate_rtfreport(doc, os.path.join(tmp_path, "t.rtf"))
    assert '`orientation` must be "landscape" or "portrait".' in str(e.value)


# R: "rtf_document() checks a font_table entry given as a bare slot vector"
def test_font_table_entry_as_bare_slot_mapping():
    doc = rr.rtf_document(font_table=[{"east_asian": "MS Mincho", "latin": "Arial"}])
    # checked as any font = is: put in slot order, latin first
    ft = doc.font_table[0]
    assert ft == {"latin": "Arial", "east_asian": "MS Mincho"}
    assert list(ft) == ["latin", "east_asian"]
    with pytest.raises(ValueError, match="must name a `latin` font"):
        rr.rtf_document(font_table=[{"east_asian": "MS Mincho"}])


# R: "a font name with a Han character outside every CJK code page keeps charset 0"
def test_han_font_name_outside_every_cjk_code_page_keeps_charset_0(tmp_path):
    f = os.path.join(tmp_path, "t.rtf")
    # U+20000 (CJK Extension B) is in none of CP932 / CP936 / CP950 / CP949
    doc = rr.rtf_tables(rr.rtf_document(font_table=[{"name": "\U00020000Sans"}]),
                        rr.as_rtftables(pd.DataFrame({"A": [1]})))
    rr.generate_rtfreport(doc, f)
    with open(f, encoding="utf-8") as fh:
        out = fh.read()
    # written as \uN? (a UTF-16 surrogate pair), not as code page bytes
    assert "{\\fonttbl{\\f0\\fnil\\fcharset0 \\u-10176?\\u-9216?Sans;}}" in out

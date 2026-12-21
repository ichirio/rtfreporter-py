"""P4a of the parity plan, byte for byte with R
(``data-raw/xcheck/parity_p4a_r.R`` writes ``tests/xcheck_golden/parity_p4a/``):
a named contents dict in rtf_tables(), the ``{PAGE_HEADING}`` title row,
rtf_section() with a page list, four option keys, and a block of titles
for every page."""

import inspect
import json
from pathlib import Path

import pytest

import rtfreporter as rr

GOLDEN = Path(__file__).parent / "xcheck_golden" / "parity_p4a"
ERRORS = json.loads((GOLDEN / "errors.json").read_text(encoding="utf-8"))


def _golden(name):
    return (GOLDEN / f"{name}.rtf").read_text(encoding="ascii").replace("\r\n", "\n")


def _out(doc):
    return doc.generate_rtfreport().replace("\r\n", "\n")


t1 = rr.rtftable({"Visit": ["Week 1", "Week 2"], "Mean": ["1.2", "3.4"]})
t2 = rr.rtftable({"Visit": ["Week 1", "Week 2"], "Mean": ["0.8", "2.9"]})
hdr = rr.rtf_header([{"l": "Study XYZ", "r": "Page {PAGE} of {TOTAL_PAGES}"}])
ph = ["Table 14.2.1", {"text": "{PAGE_HEADING}", "align": "left", "bold": False},
      "<Safety Analysis Set>"]


def test_named_contents_auto_title():
    doc = rr.rtf_document().rtf_tables({"Drug A": t1, "Drug B": t2}, auto_title=True,
                                       titles=[["Table 14.2.1", "Mean by Visit"]])
    assert _out(doc) == _golden("named_auto_title")


def test_named_contents_auto_section():
    doc = (rr.rtf_document().rtf_section(header=hdr)
           .rtf_tables({"Drug A": t1, "Drug B": t2}, auto_section=True))
    assert _out(doc) == _golden("named_auto_section")


def test_page_heading_takes_the_name():
    doc = rr.rtf_document().rtf_tables({"Drug A": t1, "Drug B": t2}, auto_title=True,
                                       titles=[ph])
    assert _out(doc) == _golden("page_heading_named")


def test_page_heading_dropped_without_a_name():
    doc = rr.rtf_document().rtf_tables([t1, t2], titles=[ph])
    assert _out(doc) == _golden("page_heading_unnamed")


def test_page_heading_kept_by_rtf_titles():
    doc = (rr.rtf_document().rtf_tables({"Drug A": t1, "Drug B": t2}, auto_title=True)
           .rtf_titles([ph]))
    assert _out(doc) == _golden("page_heading_rtf_titles")


def test_section_page_list():
    h1 = rr.rtf_header([{"l": "Part 1"}])
    h2 = rr.rtf_header([{"l": "Part 2"}])
    doc = rr.rtf_document().rtf_tables([t1, t2]).rtf_section(page=[1, 2], header=[h1, h2])
    assert _out(doc) == _golden("section_vector")


def test_option_keys_widths_and_band_distances():
    old = rr.rtfreporter_options(**{"page.header_dist_in": 0.3, "page.footer_dist_in": 0.4,
                                    "title_width": "page", "footnote_width": 0.5})
    try:
        doc = (rr.rtf_document().rtf_section(header=hdr)
               .rtf_tables(t1, titles=[["Table 1"]], footnotes=[["A note."]]))
        assert _out(doc) == _golden("options_widths_dist")
    finally:
        rr.rtfreporter_options(**old)


def test_titles_block_for_every_page():
    # R's character vector c("a", "b") is one block for every page: [["a", "b"]]
    doc = rr.rtf_document().rtf_tables([t1, t2]).rtf_titles([["Table 14.2.1", "Mean by Visit"]])
    assert _out(doc) == _golden("titles_vector")


@pytest.mark.parametrize("case,call", [
    ("page_heading_twice",
     lambda: rr.rtf_document().rtf_tables(t1, titles=[["{PAGE_HEADING}", "{PAGE_HEADING}"]])),
    ("page_heading_with_text",
     lambda: rr.rtf_document().rtf_tables(t1, titles=[["Table {PAGE_HEADING}"]])),
    ("page_heading_titles_twice",
     lambda: rr.rtf_document().rtf_tables(t1).rtf_titles([["{PAGE_HEADING}",
                                                            "{PAGE_HEADING}"]])),
])
def test_page_heading_errors_match_r(case, call):
    with pytest.raises(ValueError) as e:
        call()
    assert str(e.value) == ERRORS[case]


def test_row_height_exact_shows_false():
    sig = inspect.signature(rr.rtftable)
    assert repr(sig.parameters["row_height_exact"].default) == "False"
    assert "row_height_exact=False" in str(sig)

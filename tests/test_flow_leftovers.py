"""Flow placement, the rest of R 0.9.0: page values (``{<column>}`` tokens), a
content's own title / footnote block border, and the print of a document.  The
rendering is checked against R byte for byte in ``test_xcheck_vs_r.py`` (the
``page_values_*``, ``block_border_*`` and ``by_value_stub_*`` cases)."""

from __future__ import annotations

import rtfreporter as rr

DATA = {"PARAM": ["ALT", "ALT", "AST"], "N": [1, 2, 3]}


def test_a_value_split_page_knows_its_column_value():
    pages = rr.as_rtftables(DATA, split="by_value", group_col="PARAM")
    assert [p.page_values for p in pages] == [{"PARAM": "ALT"}, {"PARAM": "AST"}]
    lay = rr.rtf_layout(rr.rtf_tables(rr.rtf_document(), pages))
    assert [p["values"] for p in lay.pages] == [{"PARAM": "ALT"}, {"PARAM": "AST"}]
    assert lay.pages[1]["segments"][0]["values"] == {"PARAM": "AST"}


def test_a_column_token_is_filled_from_the_pages_value():
    pages = rr.as_rtftables(DATA, split="by_value", group_col="PARAM")
    doc = rr.rtf_tables(rr.rtf_document(), pages, titles=[["Table of {PARAM}"]])
    rtf = rr.generate_rtfreport(doc)
    assert "Table of ALT" in rtf and "Table of AST" in rtf and "{PARAM}" not in rtf


def test_a_content_border_rides_on_its_layout_segment():
    pages = rr.as_rtftables(DATA)
    border = rr.rtf_border(bottom=True)
    pages[0].titles_border = border
    lay = rr.rtf_layout(rr.rtf_tables(rr.rtf_document(), pages))
    seg = lay.pages[0]["segments"][0]
    assert seg["title_border"] is border and "footnote_border" not in seg


def test_print_of_a_document_is_its_layout():
    assert repr(rr.rtf_document()) == "rtf_document: no contents yet (letter landscape, 9 pt)"
    doc = rr.rtf_tables(rr.rtf_document(), DATA, titles=["Table 1"])
    assert str(doc).splitlines()[0] == "rtf_document: 1 block on 1 page (letter landscape, 9 pt)"

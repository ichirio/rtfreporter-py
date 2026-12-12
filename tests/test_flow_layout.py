"""Flow placement (R 0.9.0): ``rtf_tables(page_break=, first_rows=, space_before=,
cont_title=)`` and ``rtf_layout()``.  The rendering is checked against R byte for
byte in ``test_xcheck_vs_r.py`` (the ``flow_*`` cases); this checks the layout."""

from __future__ import annotations

import rtfreporter as rr


def _df(n):
    return {"Item": [f"Row {i:02d}" for i in range(1, n + 1)], "N": list(range(1, n + 1))}


def test_rtf_layout_shows_the_blocks_as_pages():
    doc = rr.rtf_document()
    doc = rr.rtf_tables(doc, _df(8), titles=["Table 1"])
    doc = rr.rtf_tables(doc, _df(12), titles=["Listing 1"], page_break=False, space_before=1)
    doc = rr.rtf_tables(doc, _df(5), titles=["Table 2"])
    lay = rr.rtf_layout(doc)

    assert lay.n_blocks == 3
    assert [p["number"] for p in lay.pages] == [1, 2]
    assert [[s["block"] for s in p["segments"]] for p in lay.pages] == [[1, 2], [3]]
    first = lay.pages[0]
    assert first["section"] == 1 and first["section_start"] is True
    assert first["segments"][1]["space_before"] == 1
    assert first["segments"][0]["content"].nrows == 8
    assert lay.paper == "letter landscape, 9 pt"
    assert str(lay).splitlines()[0] == "rtf_pages: 3 blocks on 2 pages (letter landscape, 9 pt)"


def test_first_rows_and_cont_title_make_the_later_page():
    doc = rr.rtf_tables(rr.rtf_document(), _df(10), page_break=False, first_rows=3,
                        cont_title="(continued)", titles=["Table 1"])
    pages = rr.rtf_layout(doc).pages
    assert [p["segments"][0]["content"].nrows for p in pages] == [3, 7]
    assert [p["segments"][0]["page_in_group"] for p in pages] == [1, 2]
    assert pages[0]["segments"][0]["title"] == "Table 1"
    assert pages[1]["segments"][0]["title"] == ["Table 1", {"text": "(continued)", "align": "left"}]

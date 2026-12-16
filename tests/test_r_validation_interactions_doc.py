"""R tests/testthat/test-validation-interactions.R, ported (P5d batch d):
the blocks FT-IX019, FT-IX020 and FT-IX021 (the others are another part's
or build their tables with table_plan()).

R's attr(page, "rtf_titles") / attr(page, "rtf_footnotes") are a page's
.titles / .footnotes; R's options(rtfreporter.font = ) is
rtfreporter_options(font=).
"""

import rtfreporter as rr


def _render(doc):
    """The lines the document writes (R's vi_render())."""
    return rr.generate_rtfreport(doc).replace("\r\n", "\n").split("\n")


def _first(lines, what):
    return next(x for x in lines if what in x)


# R: FT-IX019 [FR-IX264]
def test_auto_section_pages_cut_by_the_row_budget_keep_their_carried_titles():
    g = {"G": ["Cohort A"] * 5 + ["Cohort B"], "S": ["n", "Mean", "SD", "Min", "Max", "n"],
         "V": [str(i) for i in range(1, 7)]}
    pages = rr.as_rtftables(g, split="by_value", group_col="G", max_rows=3, border="tfl")
    # (R's list names "Cohort A...1", "Cohort A...2", "Cohort B": a page's base name)
    assert [p.name for p in pages] == ["Cohort A", "Cohort A", "Cohort B"]
    for i, p in enumerate(pages, start=1):
        p.titles = f"Title of page {i}"
        p.footnotes = f"Footnote of page {i}"
    doc = rr.rtf_tables(rr.rtf_document(), pages, auto_section=True)
    # two sections (the cohorts), three pages
    lay = rr.rtf_layout(doc)
    assert len(lay.pages) == 3
    assert [p["section_start"] for p in lay.pages] == [True, False, True]
    assert [p["section"] for p in lay.pages] == [1, 1, 2]
    out = _render(doc)
    for i in (1, 2, 3):
        assert sum(f"Title of page {i}" in x for x in out) == 1
        assert sum(f"Footnote of page {i}" in x for x in out) == 1
    # the section's heading once (its header), then the cells and the continuation row
    assert sum("Cohort A" in x for x in out) == 1 + 5 + 1
    assert sum("Cohort B" in x for x in out) == 1 + 1


# R: FT-IX020 [FR-IX265]
def test_a_later_contents_font_and_colour_come_after_the_documents_own():
    def df(n):
        return {"Item": [f"Row {i:02d}" for i in range(1, n + 1)], "N": list(range(1, n + 1))}
    first = rr.rtf_tables(rr.rtf_document(), [rr.rtftable(
        df(2), font="Times New Roman", col_spec=[{"col": 1, "color": "#0000FF"}])], titles="T1")
    both = rr.rtf_tables(first, [rr.rtftable(
        df(2), font="Arial", col_spec=[{"col": 1, "color": "#FF0000"}])],
        titles="T2", page_break=False)
    l1, l2 = _render(first), _render(both)
    # the first document's tables are a prefix of the second's
    f1, f2 = _first(l1, "fonttbl"), _first(l2, "fonttbl")
    c1, c2 = _first(l1, "colortbl"), _first(l2, "colortbl")
    assert f2[:len(f1) - 1] == f1[:-1]
    assert c2[:len(c1) - 1] == c1[:-1]
    assert "Arial" in f2 and "Arial" not in f1
    assert "\\red255\\green0\\blue0;" in c2
    # the first content's rows are written the same in both documents
    assert _first(l2, "Row 01") == _first(l1, "Row 01")


# R: FT-IX021 [FR-IX266] (completes
# tests/test_xcheck_vs_r.py::test_matches_r_byte_for_byte[header_and_footer_bands])
def test_a_footer_like_a_header_starts_in_the_documents_font():
    df = {"a": ["x", "y"], "b": ["1", "2"]}

    def doc():
        d = rr.rtf_section(rr.rtf_document(), page=1,
                           header=rr.rtf_header([{"l": "MYHDR"}]),
                           footer=rr.rtf_footer([{"l": "MYFTR"}]))
        return rr.rtf_tables(d, rr.rtftable(df, border="tfl"))
    lines = _render(doc())
    assert _first(lines, "MYFTR").startswith("{\\footer \\f0\\fs")
    assert _first(lines, "MYHDR").startswith("{\\header \\f0\\fs")
    # a band with its own font: the document's first, then its own on the cells
    own = rr.rtf_tables(rr.rtf_section(rr.rtf_document(), page=1, footer=rr.rtf_footer(
        [{"l": "MYFTR"}], font="Arial")), rr.rtftable(df, border="tfl"))
    ftr = _first(_render(own), "MYFTR")
    assert ftr.startswith("{\\footer \\f0\\fs")
    assert "\\f1 MYFTR" in ftr
    # a document whose default font has slots: the slots' default command
    old = rr.rtfreporter_options(font={"latin": "Arial", "east_asian": "MS Mincho"})
    try:
        ls = _render(doc())
    finally:
        rr.rtfreporter_options(**old)
    for what, band in (("MYFTR", "footer"), ("MYHDR", "header")):
        assert _first(ls, what).startswith(
            "{\\" + band + " \\rtlch\\af0\\ltrch\\hich\\af0\\dbch\\af1\\loch\\f0\\fs")

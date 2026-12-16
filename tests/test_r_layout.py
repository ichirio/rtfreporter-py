"""Port of R tests/testthat/test-layout.R: the blocks of a document and
rtf_layout(), its contents as printed pages -- the cases
tests/test_flow_layout.py and tests/test_flow_leftovers.py did not have.
R's ``doc$contents`` and its internal ``.rtf_content()`` /
``.content_split()`` have no Python form: what they hold is read here off
rtf_layout()'s segments, which carry each block's fields.  The expected
values are R's (its test states them); blocks are counted from 1, as in R."""

import warnings

import pytest

import rtfreporter as rr

pd = pytest.importorskip("pandas")


def _df(n, prefix="Row"):
    return pd.DataFrame({"Item": [f"{prefix} {i:02d}" for i in range(1, n + 1)],
                         "N": list(range(1, n + 1))})


def _segs(doc):
    return [s for p in rr.rtf_layout(doc).pages for s in p["segments"]]


@pytest.fixture
def png(tmp_path):
    """A 300 x 150 pixel PNG, as R's .ly_png() draws."""
    plt = pytest.importorskip("matplotlib.pyplot")
    f = tmp_path / "p.png"
    fig = plt.figure(figsize=(3, 1.5), dpi=100)
    fig.savefig(f, dpi=100)
    plt.close(fig)
    return str(f)


# R: "each content is a block with its own title, footnote and placement"
def test_each_content_is_a_block_of_its_own():
    doc = rr.rtf_tables(rr.rtf_document(), {"A": _df(3), "B": _df(4)},
                        titles=["T1", "T2"], footnotes="F")
    doc = rr.rtf_tables(doc, [_df(2)], page_break=False, space_before=2)
    lay = rr.rtf_layout(doc)
    assert lay.n_blocks == 3
    s = _segs(doc)
    assert isinstance(s[1]["content"], rr.RtfTable)
    assert (s[1]["title"], s[1]["footnote"]) == ("T2", "F")
    assert [x["name"] for x in s] == ["A", "B", None]          # R: "A", "B", ""
    # page_break: TRUE, TRUE, FALSE -- the third block goes on the second's page
    assert [[x["block"] for x in p["segments"]] for p in lay.pages] == [[1], [2, 3]]
    assert [x["space_before"] for x in s] == [0, 0, 2]
    assert [x["group"] for x in s] == [1, 2, 3]


# R: "rtf_titles() / rtf_footnotes() write every block's, NULL included"
def test_rtf_titles_and_footnotes_write_every_blocks():
    doc = rr.rtf_tables(rr.rtf_document(), [_df(3), _df(3)], titles="T", footnotes="F")
    doc = rr.rtf_footnotes(rr.rtf_titles(doc, [["New 1"], None]), "G")
    assert [(x["title"], x["footnote"]) for x in _segs(doc)] == [(["New 1"], "G"), (None, "G")]
    with pytest.raises(ValueError, match="has 3 blocks"):
        rr.rtf_titles(doc, [["a"], ["b"], ["c"]])


# R: "rtf_layout(): a block begins a page unless it goes on the one before"
def test_a_block_begins_a_page_unless_it_goes_on_the_one_before():
    pages = rr.as_rtftables(_df(30), split="rows", split_rows=[10])
    doc = rr.rtf_tables(rr.rtf_document(), {"Summary": _df(5)}, titles="Table 1")
    doc = rr.rtf_tables(doc, pages, page_break=False)
    doc = rr.rtf_tables(doc, [_df(4)], page_break=False, space_before=1)
    doc = rr.rtf_tables(doc, [_df(2)])
    lay = rr.rtf_layout(doc)
    assert lay.n_blocks == 5
    assert [[x["block"] for x in p["segments"]] for p in lay.pages] == [[1, 2], [3, 4], [5]]
    assert [p["number"] for p in lay.pages] == [1, 2, 3]
    s = lay.pages[0]["segments"][0]
    assert (s["name"], s["title"]) == ("Summary", "Table 1")
    assert lay.pages[1]["segments"][1]["space_before"] == 1
    assert [x["page_in_group"] for x in lay.pages[1]["segments"]] == [2, 1]
    # a document's first content begins its first page, whatever it says
    first = rr.rtf_tables(rr.rtf_document(), [_df(2)], page_break=False)
    assert len(rr.rtf_layout(first).pages) == 1
    assert len(rr.rtf_layout(rr.rtf_document()).pages) == 0
    with pytest.raises(TypeError, match="`doc` must be an rtf_document object"):
        rr.rtf_layout([])


# R: "rtf_layout(): the sections the pages are in" -- R's list with the name
# "Part A" twice is pages named by .name here (a dict cannot repeat a key)
def test_the_sections_the_pages_are_in():
    doc = rr.rtf_tables(rr.rtf_section(rr.rtf_document(), header=rr.rtf_header("All")),
                        [_df(2)])
    parts = [rr.rtftable(_df(2)) for _ in range(3)]
    for p, name in zip(parts, ["Part A", "Part A", "Part B"], strict=True):
        p.name = name
    doc = rr.rtf_tables(doc, parts, auto_section=True)
    doc = rr.rtf_section(doc, page=4, header=rr.rtf_header("Own"))
    lay = rr.rtf_layout(doc)
    assert [p["section_start"] for p in lay.pages] == [True, True, False, True]
    assert [p["section"] for p in lay.pages] == [1, 2, 2, 3]
    # an explicit section on the page wins over the auto one (#548)
    assert [p["section_label"] for p in lay.pages] == [None, "Part A", None, None]
    assert [x["section"] for x in _segs(doc)] == [
        None, {"label": "Part A", "align": "left"}, None, {"label": "Part B", "align": "left"}]


# R: "rtf_layout(): a page's section is the first block on it with one (12.3)"
def test_a_pages_section_is_its_first_block_with_one():
    def sec(lay):
        return [p["section_label"] for p in lay.pages]

    def a(doc, x, **kw):
        return rr.rtf_tables(doc, x, auto_section=True, **kw)

    d1 = rr.rtf_tables(a(rr.rtf_document(), {"A": _df(2)}), [_df(2)], page_break=False)
    assert sec(rr.rtf_layout(d1)) == ["A"]
    d2 = a(rr.rtf_tables(rr.rtf_document(), [_df(2)]), {"B": _df(2)}, page_break=False)
    assert sec(rr.rtf_layout(d2)) == ["B"]
    d3 = a(a(a(rr.rtf_document(), {"A": _df(2)}), {"B": _df(2)}, page_break=False),
           {"C": _df(2)}, page_break=False)
    with pytest.warns(UserWarning, match="page 1 holds the auto_section headings 'A' and 'B'"):
        lay3 = rr.rtf_layout(d3)
    assert len(lay3.pages) == 1 and sec(lay3) == ["A"]
    d3b = a(a(rr.rtf_document(), {"A": _df(2)}), {"A": _df(2)}, page_break=False)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        rr.rtf_layout(d3b)
    d4 = rr.rtf_tables(a(rr.rtf_document(), {"A": _df(2)}), [_df(2)])
    assert [p["section"] for p in rr.rtf_layout(d4).pages] == [1, 1]
    d5 = rr.rtf_section(d2, page=1, header=rr.rtf_header("Own"))
    assert sec(rr.rtf_layout(d5)) == [None]
    # print() shows the layout without the warning
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        str(d3)


# R: ".rtf_content(): pages that know which table they are a page of"
def test_pages_know_which_table_they_are_a_page_of(png):
    pages = rr.as_rtftables(_df(30), split="rows", split_rows=[10, 20])
    doc = rr.rtf_tables(rr.rtf_document(), [rr.rtftable(_df(2)), *pages, rr.rtftable(_df(3))])
    s = _segs(doc)
    assert len(s) == 5
    assert [x["group"] for x in s] == [1, 2, 2, 2, 3]
    assert [x["page_in_group"] for x in s] == [1, 1, 2, 3, 1]
    # a later page with nothing before it is still a later page
    assert [x["page_in_group"] for x in _segs(rr.rtf_tables(rr.rtf_document(), pages[1:3]))] == [2, 3]
    # a data frame is a page of rtftable()'s; a figure is drawn
    q = _segs(rr.rtf_tables(rr.rtf_document(), {"a": _df(2), "b": png}))
    assert isinstance(q[0]["content"], rr.RtfTable)
    assert isinstance(q[1]["content"], rr.Figure)
    assert [x["name"] for x in q] == ["a", "b"]
    with pytest.raises(ValueError, match="Item 2"):
        rr.rtf_tables(rr.rtf_document(), [_df(2), 42])


# R: ".content_split(): first_rows on a plan, a data frame, an rtftable, a list of one"
def test_first_rows_on_a_data_frame_a_table_and_a_list_of_one():
    def rows(x):
        doc = rr.rtf_tables(rr.rtf_document(), x, page_break=False, first_rows=6)
        return [s["content"].nrows for s in _segs(doc)]

    assert rows(_df(20)) == [6, 14]
    assert rows(rr.rtftable(_df(20))) == [6, 14]
    assert rows([_df(20)]) == [6, 14]
    assert rows(rr.rtftable(_df(4))) == [4]
    with pytest.raises(ValueError, match="takes one table"):
        rows([_df(2), _df(2)])
    s = _segs(rr.rtf_tables(rr.rtf_document(), _df(20), page_break=False, first_rows=6))
    assert [x["group"] for x in s] == [1, 1]
    assert [x["page_in_group"] for x in s] == [1, 2]


# R: "print() shows each page's tables (rows) and figures (size)"
def test_print_shows_each_pages_tables_and_figures(png):
    pages = rr.as_rtftables(_df(30), split="rows", split_rows=[10])
    doc = rr.rtf_tables(rr.rtf_document(), {"Demog": _df(12)}, titles=[["Table 1", "Safety"]],
                        footnotes="Source")
    doc = rr.rtf_tables(doc, pages, titles="Listing 1", page_break=False, space_before=1)
    doc = rr.rtf_figures(doc, rr.rtfplot(png, width_twips=4320), titles="Figure 1")
    out = str(doc).splitlines()
    assert out == [
        "rtf_document: 4 blocks on 3 pages (letter landscape, 9 pt)",
        " page 1  [sec 1]  Demog  rtftable 12 rows        title 2  foot 1",
        "      +                  rtftable 10 rows (1/2)  title 1  space 1",
        " page 2                  rtftable 20 rows (2/2)  title 1",
        " page 3                  rtfplot 3.0 x 1.5 in    title 1"]
    lay = str(rr.rtf_layout(doc)).splitlines()
    assert lay[1:] == out[1:]
    assert lay[0].startswith("rtf_pages: 4 blocks")


# R: "a document whose blocks all break writes what each block alone would"
def test_blocks_that_all_break_are_a_page_each():
    one = rr.rtf_tables(rr.rtf_document(), [_df(3)], titles="A")
    two = rr.rtf_tables(one, [_df(4)], titles="B")
    lay = rr.rtf_layout(two)
    assert len(lay.pages) == 2
    assert [len(p["segments"]) for p in lay.pages] == [1, 1]
    assert lay.pages[1]["segments"][0]["title"] == "B"

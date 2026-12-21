"""Port of R tests/testthat/test-pipe-validation.R: the pipe verbs' argument
checks, with R's messages.  Only what tests/test_r_api.py does not cover.

R's `"rtf_document"` in a `doc` message is Python's class name, RtfDocument;
the other messages are R's, with Python's terms (None for NULL, a string for a
character vector)."""

import re

import pytest

import rtfreporter as rr

# a 1 x 1 PNG (R test-pipe-validation.R, from test-rtfplot.R)
PNG = bytes([
    0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A,
    0x00, 0x00, 0x00, 0x0D, 0x49, 0x48, 0x44, 0x52,
    0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x01,
    0x08, 0x02, 0x00, 0x00, 0x00, 0x90, 0x77, 0x53, 0xDE,
    0x00, 0x00, 0x00, 0x0C, 0x49, 0x44, 0x41, 0x54,
    0x08, 0x99, 0x63, 0xF8, 0xFF, 0xFF, 0xFF, 0x3F,
    0x00, 0x05, 0xFE, 0x02, 0xFE, 0xDC, 0xCC, 0x59, 0xE7,
    0x00, 0x00, 0x00, 0x00, 0x49, 0x45, 0x4E, 0x44,
    0xAE, 0x42, 0x60, 0x82])


def _t(v):
    return rr.rtftable({"A": [v]})


def _titles(doc):
    return [p["title"] for p in doc._pages]


# R: "rtf_config rejects non-rtf_document `doc`"
def test_rtf_config_rejects_a_non_document():
    with pytest.raises(TypeError, match="RtfDocument"):
        rr.rtf_config("oops")


# R: "rtf_config updates only supplied fields, NULLs are no-op"
def test_rtf_config_updates_only_the_fields_given():
    d = rr.rtf_config(rr.rtf_document(), font_table=[{"name": "Arial"}],
                      color_table=["#FF0000"], page={"orientation": "portrait"},
                      style=rr.rtf_style(font_size_half_points=22))
    assert d.font_table == ["Arial"]
    assert d.color_table == ["#FF0000"]
    assert d.page.orientation == "portrait"
    assert d.style.shared["font_size_half_points"] == 22


# R: "rtf_tables rejects non-rtf_document `doc`"
def test_rtf_tables_rejects_a_non_document():
    with pytest.raises(TypeError, match="RtfDocument"):
        rr.rtf_tables("nope", [_t(1)])


# R: "rtf_tables auto-wraps a single content item and rejects invalid types"
def test_rtf_tables_takes_a_string_as_a_figure_path():
    with pytest.raises(FileNotFoundError, match="^Image file not found: not-a-list$"):
        rr.rtf_tables(rr.rtf_document(), "not-a-list")


# R: "rtf_tables rejects a non-content item"
def test_rtf_tables_names_the_bad_item():
    with pytest.raises(FileNotFoundError, match="^Item 2: Image file not found: broken$"):
        rr.rtf_tables(rr.rtf_document(), [_t(1), "broken"])


# R: "rtf_tables rejects `titles` / `footnotes` of wrong shape"
def test_rtf_tables_titles_and_footnotes_shape():
    d = rr.rtf_document()
    assert _titles(rr.rtf_tables(d, [_t(1)], titles="x")) == ["x"]
    with pytest.raises(TypeError, match=r"^`titles` must be a list \(or None\)\.$"):
        rr.rtf_tables(d, [_t(1)], titles=1)
    with pytest.raises(ValueError, match=(
            r"^`titles` has 2 blocks but there is 1 page: give one block per page, "
            r"or one block \(a list of length 1\) for every page\.$")):
        rr.rtf_tables(d, [_t(1)], titles=[["a"], ["b"]])
    with pytest.raises(TypeError, match=r"^`footnotes` must be a list \(or None\)\.$"):
        rr.rtf_tables(d, [_t(1)], footnotes=42)


# R: "rtf_tables auto_section gives each named item's block its section"
def test_rtf_tables_auto_section_from_named_items():
    d = rr.rtf_tables(rr.rtf_document(), {"Demo": _t(1), "AE": _t(2)}, auto_section=True)
    assert [p["section"]["label"] for p in d._pages] == ["Demo", "AE"]
    assert all(isinstance(p["content"], rr.RtfTable) for p in d._pages)


# R: "rtf_tables auto_section ignores items without names"
def test_rtf_tables_auto_section_ignores_unnamed_items():
    d = rr.rtf_tables(rr.rtf_document(), [_t(1), _t(2)], auto_section=True)
    assert [p["section"] for p in d._pages] == [None, None]
    assert isinstance(d._pages[0]["content"], rr.RtfTable)


# R: "rtf_figures takes one figure as it is, and refuses what draws nothing"
def test_rtf_figures_one_figure_and_what_draws_nothing():
    d = rr.rtf_document()
    with pytest.raises(FileNotFoundError, match="^Item 1: Image file not found: x$"):
        rr.rtf_figures(d, "x")
    with pytest.raises(ValueError, match=(
            r"^`figures` must be a figure or a list of file paths, plot objects or "
            r"rtfplot\(\) objects$")):
        rr.rtf_figures(d, 42)


# R: "rtf_figures rejects elements that are neither rtfplot nor a path"
def test_rtf_figures_names_an_item_that_is_no_figure():
    with pytest.raises(ValueError, match="^Item 1: A figure is one file path"):
        rr.rtf_figures(rr.rtf_document(), [42])


# R: "rtf_figures(doc, plot): one plot object without list() (#589)"
def test_rtf_figures_one_plot_object_without_a_list():
    mpl = pytest.importorskip("matplotlib")
    mpl.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots()
    ax.plot([1, 2, 3], [1, 2, 3], "o")
    one = rr.rtf_figures(rr.rtf_document(), fig)
    two = rr.rtf_figures(rr.rtf_document(), [fig])
    assert len(one._pages) == 1
    assert isinstance(one._pages[0]["content"], rr.Figure)
    # the same page as in a list (the drawn file aside)
    a, b = one._pages[0]["content"], two._pages[0]["content"]
    assert (a.img_width, a.img_height, a.width_twips, a.align) == \
        (b.img_width, b.img_height, b.width_twips, b.align)
    # an rtfplot, as it is
    assert rr.rtf_figures(rr.rtf_document(), b)._pages[0]["content"] is b
    # a list of plots is still several figures
    assert len(rr.rtf_figures(rr.rtf_document(), [fig, fig])._pages) == 2
    plt.close(fig)


# R: "rtf_figures validates `titles` and `footnotes` shape"
def test_rtf_figures_titles_and_footnotes_shape(tmp_path):
    png = tmp_path / "one.png"
    png.write_bytes(PNG)
    d = rr.rtf_document()
    assert _titles(rr.rtf_figures(d, [str(png)], titles="x")) == ["x"]
    with pytest.raises(TypeError, match=r"^`titles` must be a list \(or None\)\.$"):
        rr.rtf_figures(d, [str(png)], titles=1)
    with pytest.raises(ValueError, match=(
            r"^`titles` has 2 blocks but there is 1 figure: give one block per figure, "
            r"or one block for every figure\.$")):
        rr.rtf_figures(d, [str(png)], titles=[["a"], ["b"]])
    with pytest.raises(TypeError, match=r"^`footnotes` must be a list \(or None\)\.$"):
        rr.rtf_figures(d, [str(png)], footnotes=1)


# R: "rtf_titles / rtf_footnotes reject non-rtf_document"
def test_rtf_titles_and_footnotes_reject_a_non_document():
    with pytest.raises(TypeError, match="RtfDocument"):
        rr.rtf_titles("x", [])
    with pytest.raises(TypeError, match="RtfDocument"):
        rr.rtf_footnotes("x", [])


# R: "rtf_titles / rtf_footnotes error before content is added"
def test_rtf_titles_and_footnotes_before_any_content():
    d = rr.rtf_document()
    with pytest.raises(ValueError, match=(
            r"^Cannot set titles before any content has been added\.  Call rtf_titles\(\) "
            r"after rtf_tables\(\) / rtf_figures\(\): it sets the titles of the pages "
            r"already added \(one block per page, or one for all\)\.  Or pass `titles =` "
            r"to rtf_tables\(\) / rtf_figures\(\)\.$")):
        rr.rtf_titles(d, ["A"])
    with pytest.raises(ValueError, match="^Cannot set footnotes before any content"):
        rr.rtf_footnotes(d, ["A"])


# R: "rtf_titles rejects non-list / wrong-length input"
def test_rtf_titles_rejects_a_non_list_or_the_wrong_length():
    d = rr.rtf_tables(rr.rtf_document(), [_t(1), _t(2)])
    three = (r"has 3 blocks but the document has 2 pages: give one block per page, "
             r"or one block \(a list of length 1\) for every page\.$")
    with pytest.raises(TypeError, match=(
            r"^`titles` must be a list \(one block per page\) or a string "
            r"\(one block for every page\)\.$")):
        rr.rtf_titles(d, 1)
    with pytest.raises(ValueError, match="^`titles` " + three):
        rr.rtf_titles(d, ["a", "b", "c"])
    with pytest.raises(TypeError, match=r"^`footnotes` must be a list"):
        rr.rtf_footnotes(d, 1)
    with pytest.raises(ValueError, match="^`footnotes` " + three):
        rr.rtf_footnotes(d, ["a", "b", "c"])
    # length 1 is accepted (common to all pages)
    assert len(_titles(rr.rtf_titles(d, ["common"]))) == 2


# R: "rtf_titles / rtf_footnotes successfully attach lists of length n"
def test_rtf_titles_and_footnotes_one_block_per_page():
    d = (rr.rtf_tables(rr.rtf_document(), [_t(1), _t(2)])
         .rtf_titles(["T1", "T2"]).rtf_footnotes(["F1", "F2"]))
    assert d._pages[0]["title"] == "T1"
    assert d._pages[1]["footnote"] == "F2"


# R: "rtf_section rejects non-rtf_document `doc`"
def test_rtf_section_rejects_a_non_document():
    with pytest.raises(TypeError, match="RtfDocument"):
        rr.rtf_section("x")


# R: "rtf_section(page = NULL) stores a _default template"
def test_rtf_section_without_a_page_is_the_running_one():
    d = rr.rtf_section(rr.rtf_document(), header=None, footer=None)
    assert d._sections[-1]["explicit"] is False


# R: "rtf_section(page = single, secinfo bare list) stores it"
def test_rtf_section_on_one_page():
    d = rr.rtf_section(rr.rtf_document(), page=1, header=None)
    assert [s["from_page"] for s in d._sections if s["explicit"]] == [1]


# R: "rtf_section(page = vector, secinfo per-page) maps each entry"
def test_rtf_section_on_several_pages():
    d = rr.rtf_section(rr.rtf_document(), page=[1, 3], header=[None, None])
    assert {s["from_page"] for s in d._sections if s["explicit"]} == {1, 3}


# R: "rtf_section(page = vector) errors on length mismatch"
def test_rtf_section_page_and_band_lengths_must_match():
    with pytest.raises(ValueError, match="must match"):
        rr.rtf_section(rr.rtf_document(), page=[1, 2], header=[None])


# R: "rtf_section(page = vector, scalar secinfo) errors": a secinfo that is
# no list has no Python form (the section is keyword arguments).  A string
# header with a page vector is one band for every page named, as in R
# (FT-DC3011, tests/test_r_tm_gaps_g2.py); a value that is no band stops.
def test_rtf_section_page_vector_needs_section_objects():
    with pytest.raises(TypeError, match=r"`header` must be an rtf_header\(\) or None"):
        rr.rtf_section(rr.rtf_document(), page=[1, 2], header=42)


# A header given as a list of rows, with several pages: R reads it as its list
# of section objects (docs/r-differences.md); Python's list is one band per
# page, so each row is the band of its page, and a list of another length stops
def test_rtf_section_list_of_rows_with_a_page_vector_is_one_band_per_page():
    doc = rr.rtf_tables(rr.rtf_document(), [rr.rtftable({"a": [str(i)]}) for i in range(3)])
    rtf = rr.rtf_section(doc, page=[1, 3], header=[{"l": "A"}, {"l": "B"}]) \
        .generate_rtfreport()
    heads = re.findall(r"\{\\header .*?\\ql\\li0\\ri0 (\w)\\cell", rtf)
    assert heads == ["A", "B"]
    with pytest.raises(ValueError, match=r"^Length of page \(2\) must match length of "
                                         r"header \(3\)\.$"):
        rr.rtf_section(doc, page=[1, 3], header=[{"l": "A"}, {"l": "B"}, {"l": "C"}])

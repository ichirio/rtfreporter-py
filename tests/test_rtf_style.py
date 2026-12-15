"""rtf_style(): one style object for every module (R #804, test-rtf-style.R).

The order, highest first: the module's own argument > the rtf_style() section
> the rtf_style() shared level > the rtfreporter.* option > the baseline.
"""

import pytest

import rtfreporter as rr
from rtfreporter.rtf_style import doc_defaults


@pytest.fixture(autouse=True)
def _reset_options():
    yield
    rr.rtfreporter_reset_defaults()


def _doc(style=None, table=None):
    doc = rr.rtf_document(style=style)
    doc = rr.rtf_tables(doc, [table or rr.rtftable({"A": ["x"], "B": [1]})],
                        titles=[["T"]], footnotes=[["F"]])
    return doc


def _table(doc):
    return doc._report().pages[0]["content"]


def test_rtf_style_is_an_object_the_document_keeps():
    st = rr.rtf_style(font="Arial", table={"cell_valign": "center"})
    assert isinstance(st, rr.RtfStyle)
    assert rr.rtf_document(style=st).style is st
    assert rr.rtf_document().style is None


def test_the_shared_level_is_the_document_default():
    rtf = _doc(
        rr.rtf_style(font_size_half_points=20, row_height_twips=300, cell_padding_left_twips=25)
    ).generate_rtfreport()
    assert "\\fs20" in rtf and "\\trrh300" in rtf and "\\li25" in rtf


def test_the_shared_font_reaches_every_module():
    doc = _doc(rr.rtf_style(font="Arial"))
    doc = rr.rtf_section(doc, header=rr.rtf_header(["H"]), footer=rr.rtf_footer(["Ft"]))
    rep = doc._report()
    assert rep.pages[0]["content"].font == "Arial"
    assert rep.title_style["font"] == "Arial"
    assert rep.footnote_style["font"] == "Arial"
    assert rep.sections[0]["header"].font == "Arial"
    assert rep.sections[0]["footer"].font == "Arial"
    assert "Arial;" in doc.generate_rtfreport()


def test_a_section_beats_the_shared_level():
    st = rr.rtf_style(font="Arial", font_size_half_points=20,
                      table={"font": "Verdana"}, titles={"font_size_half_points": 16})
    rep = _doc(st)._report()
    assert rep.pages[0]["content"].font == "Verdana"
    assert rep.title_style["font"] == "Arial"
    assert rep.title_style["font_size_half_points"] == 16
    assert rep.doc_defaults.font_size_half_points == 20


def test_a_section_reaches_its_module_only():
    rep = _doc(rr.rtf_style(table={"cell_valign": "center"},
                            footnotes={"font_size_half_points": 14}))._report()
    assert rep.pages[0]["content"].cell_valign == "center"
    assert "font_size_half_points" not in rep.title_style
    assert rep.footnote_style["font_size_half_points"] == 14


def test_the_module_argument_beats_the_section():
    st = rr.rtf_style(table={"font": "Verdana", "cell_valign": "center",
                             "table_align": "right"},
                      titles={"font_size_half_points": 16})
    tbl = rr.rtftable({"A": [1]}, font="Georgia", cell_valign="bottom")
    doc = rr.rtf_document(style=st)
    doc = rr.rtf_tables(doc, [tbl], titles=[["T"]])
    doc = rr.rtf_titles(doc, [["T"]], font_size_half_points=14)
    rep = doc._report()
    t = rep.pages[0]["content"]
    assert t.font == "Georgia"
    assert t.cell_valign == "bottom"      # passed, though it is the default
    assert t.table_align == "right"       # left at its default: the section's
    assert rep.title_style["font_size_half_points"] == 14


def test_an_own_font_size_takes_no_row_height_from_the_style():
    st = rr.rtf_style(table={"row_height_twips": 400})
    own = rr.rtftable({"A": [1]}, font_size_half_points=14)
    plain = rr.rtftable({"A": [1]})
    assert _table(_doc(st, own)).row_height_twips is None
    assert _table(_doc(st, plain)).row_height_twips == 400


def test_a_band_border_left_at_its_default_is_the_sections():
    rule = rr.rtf_border(bottom=True)
    st = rr.rtf_style(header={"border": rule}, footer={"border": rule})
    doc = _doc(st)
    doc = rr.rtf_section(doc, header=rr.rtf_header(["H"]), footer=rr.rtf_footer(["Ft"]))
    sec = doc._report().sections[0]
    assert sec["header"].border is rule and sec["footer"].border is rule
    doc = rr.rtf_section(_doc(st), header=rr.rtf_header(["H"], border=None),
                         footer=rr.rtf_footer(["Ft"], border=None))
    sec = doc._report().sections[0]
    assert sec["header"].border is None and sec["footer"].border is None


def test_the_document_and_its_elements_are_not_changed():
    doc = _doc(rr.rtf_style(font="Arial"))
    doc._report()
    assert doc._pages[0]["content"].font is None
    assert doc.title_style == {}


def test_styles_through_rtf_config_merge_key_by_key():
    doc = rr.rtf_document(style=rr.rtf_style(
        font_size_half_points=20, table={"cell_valign": "top", "table_align": "center"}))
    doc = rr.rtf_config(doc, style=rr.rtf_style(
        row_height_twips=300, table={"cell_valign": "center"}))
    sh = doc.style.shared
    assert sh == {"font_size_half_points": 20, "row_height_twips": 300}
    assert doc.style.table == {"cell_valign": "center", "table_align": "center"}


def test_the_option_sits_under_the_shared_level():
    rr.rtfreporter_options(font_size_half_points=16, markup="all")
    assert doc_defaults(None).font_size_half_points == 16
    st = rr.rtf_style(font_size_half_points=22)
    assert doc_defaults(st).font_size_half_points == 22
    assert doc_defaults(st).markup == "all"
    assert "\\fs16" in _doc().generate_rtfreport()

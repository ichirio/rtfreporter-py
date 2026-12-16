"""Page geometry, orientation, and text width (rtf-page, page-orientation, text-width)."""

import functools

import pytest

from rtfreporter import Page, rtftable
from rtfreporter.render import compute_cellx, content_width_twips

# -- geometry -----------------------------------------------------------------

def test_letter_landscape_default():
    g = Page().geometry()
    assert g["orientation"] == "landscape"
    assert g["width_twips"] == 15840 and g["height_twips"] == 12240


def test_letter_portrait():
    g = Page(orientation="portrait").geometry()
    assert g["orientation"] == "portrait"
    assert g["width_twips"] == 12240 and g["height_twips"] == 15840


def test_legal_landscape():
    g = Page(paper_size="legal").geometry()
    assert g["width_twips"] == 20160  # 14in


def test_a4_portrait():
    g = Page(paper_size="a4", orientation="portrait").geometry()
    assert g["width_twips"] == 11905 and g["height_twips"] == 16838


def test_a3_dimensions():
    g = Page(paper_size="a3", orientation="portrait").geometry()
    assert g["height_twips"] == pytest.approx(23811, abs=2)


def test_default_margins_075in():
    g = Page().geometry()
    assert g["margin_left_twips"] == 1080
    assert g["margin_top_twips"] == 1080


def test_custom_margins():
    g = Page(margin_left_in=1.0, margin_right_in=0.5).geometry()
    assert g["margin_left_twips"] == 1440
    assert g["margin_right_twips"] == 720


def test_explicit_width_height_infers_landscape():
    g = Page(width_in=11.0, height_in=8.5).geometry()
    assert g["orientation"] == "landscape"


def test_explicit_width_height_infers_portrait():
    g = Page(width_in=8.5, height_in=11.0).geometry()
    assert g["orientation"] == "portrait"


def test_header_footer_distance_defaults_to_margin():
    g = Page().geometry()
    assert g["header_dist_twips"] == g["margin_top_twips"]
    assert g["footer_dist_twips"] == g["margin_bottom_twips"]


def test_explicit_header_dist():
    g = Page(header_dist_in=0.5).geometry()
    assert g["header_dist_twips"] == 720


def test_bad_orientation_raises():
    with pytest.raises(ValueError):
        Page(orientation="sideways")


def test_unknown_paper_size_raises():
    with pytest.raises(ValueError):
        Page(paper_size="tabloid").geometry()


# -- column widths / text width -----------------------------------------------

def test_default_widths_split():
    # the widths R 0.9.0 gives this table (rtfreporter:::.compute_cellx())
    t = rtftable({"A": [1], "B": [1]})
    assert compute_cellx(2, 10000, t) == [6000, 10000]


def test_last_column_absorbs_rounding():
    t = rtftable({"A": [1], "B": [1], "C": [1]})
    cx = compute_cellx(3, 10000, t)
    assert cx[-1] == 10000


def test_relative_widths():
    t = rtftable({"A": [1], "B": [1], "C": [1]}, col_rel_width=[2, 1, 1], table_width_twips=8000)
    cx = compute_cellx(3, 10000, t)
    assert cx[0] == 4000 and cx[-1] == 8000


def test_absolute_widths():
    t = rtftable({"A": [1], "B": [1]}, column_widths_twips=[2880, 1440])
    assert compute_cellx(2, 10000, t) == [2880, 4320]


def test_table_width_pct():
    t = rtftable({"A": [1], "B": [1]}, table_width_pct=50)
    cx = compute_cellx(2, 10000, t)
    assert cx[-1] == 5000


def test_content_width_of_table():
    t = rtftable({"A": [1], "B": [1]}, table_width_twips=6000)
    assert content_width_twips(t, 10000) == 6000


def test_content_width_default_full_writable():
    t = rtftable({"A": [1]})
    assert content_width_twips(t, 9000) == 9000


def test_rel_width_must_be_positive():
    t = rtftable({"A": [1], "B": [1]}, col_rel_width=[1, 1])
    t.col_rel_width = [1.0, -1.0]
    with pytest.raises(ValueError):
        compute_cellx(2, 10000, t)


# -- rtf_document(page = <named list>), R's input-checks: a dict of rtf_page() settings --

def test_rtf_document_page_dict_is_rtf_page_of_it():
    """R: rtf_document(page = list(paper_size = "letter", orientation = "landscape"))
    (the showcase articles' page); the dict writes what rtf_page() of it writes."""
    import rtfreporter as rr

    as_dict = rr.rtf_document(page={"paper_size": "letter", "orientation": "portrait"})
    as_page = rr.rtf_document(page=rr.rtf_page(paper_size="letter", orientation="portrait"))
    assert as_dict.page == as_page.page
    t = rr.as_rtftable({"A": ["1"]})
    assert (as_dict.rtf_tables(t).generate_rtfreport()
            == as_page.rtf_tables(t).generate_rtfreport())
    assert rr.rtf_document(page={}).page == rr.rtf_document().page


def test_rtf_document_page_not_a_page_or_dict():
    import rtfreporter as rr

    with pytest.raises(ValueError, match=r'rtf_page\(paper_size="A4"\)'):
        rr.rtf_document(page="A4")
    with pytest.raises(ValueError, match="does not know: papersize"):
        rr.rtf_document(page={"papersize": "A4"})
    with pytest.raises(ValueError, match="positive number of inches"):
        rr.rtf_document(page={"margin_top_in": -1})


def test_rtf_document_page_dict_type_error_of_a_value_is_kept(monkeypatch):
    # a TypeError with every setting known is the value's own error, not
    # "a setting rtf_page() does not know"
    import rtfreporter as rr
    from rtfreporter import document

    real = document.rtf_page

    @functools.wraps(real)
    def typed(**kw):
        if "width_in" in kw:
            raise TypeError("width_in: not a number")
        return real(**kw)

    monkeypatch.setattr(document, "rtf_page", typed)
    with pytest.raises(TypeError, match="width_in: not a number"):
        rr.rtf_document(page={"width_in": "x"})

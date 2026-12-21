"""Port of R tests/testthat/test-block-width.R (#291): the width of the title
and footnote blocks and of the header / footer band, rendered.  The
resolver's own cases are in tests/test_num_format_rules.py; each document
here is compared byte for byte with R's (data-raw/xcheck/p5b_headers_r.R)."""

import pytest

import rtfreporter as rr
from helpers import p5_golden, p5_out

N = "block_width"


def _tbl():
    return rr.rtftable({"Stat": ["n", "Mean"], "A": ["24", "45.2"]},
                       border="tfl", column_widths_twips=[1500, 1200])


def _block(fmt=None):
    doc = rr.rtf_document(page=rr.rtf_page(orientation="landscape"),
                          style=fmt if fmt is not None else rr.rtf_style())
    doc = rr.rtf_tables(doc, _tbl())
    doc = rr.rtf_titles(doc, [["A title"]])
    return rr.rtf_footnotes(doc, [["Footnote line 1", "line 2"]])


def _hdr(h):
    doc = rr.rtf_document(page=rr.rtf_page(orientation="landscape"))
    return rr.rtf_tables(rr.rtf_section(doc, page=1, header=h), _tbl())


# R: "the default is unchanged -- the footnote follows the content"
def test_the_footnote_block_follows_the_content_by_default():
    assert p5_out(_block()) == p5_golden(N, "default")


# R: "footnote_width = 'page' widens the block"
def test_footnote_width_page():
    assert p5_out(_block(rr.rtf_style(footnote_width="page"))) == p5_golden(N, "fn_page")


# R: "a fraction and an absolute value both work"
def test_footnote_width_fraction_and_twips():
    assert p5_out(_block(rr.rtf_style(footnote_width=0.5))) == p5_golden(N, "fn_half")
    assert p5_out(_block(rr.rtf_style(footnote_width=8000))) == p5_golden(N, "fn_8000")


# R: "footnote_width = 'content' is the default spelled out"
def test_footnote_width_content_is_the_default():
    assert p5_out(_block(rr.rtf_style(footnote_width="content"))) == p5_golden(N, "fn_content")


# R: "the title block takes the same vocabulary"
def test_the_title_block_takes_the_same_widths():
    assert p5_out(_block(rr.rtf_style(title_format="table", title_width="page"))) == \
        p5_golden(N, "title_page")
    assert p5_out(_block(rr.rtf_style(title_format="table"))) == p5_golden(N, "title_default")


# R: "rtf_style() validates the widths"
def test_rtf_style_checks_the_widths():
    with pytest.raises(ValueError, match="content"):
        rr.rtf_style(footnote_width="wide")
    with pytest.raises(ValueError, match="content"):
        rr.rtf_style(title_width=-1)


# R: "rtf_style() carries the fields" (R's fmt$title_width is the shared
# settings here; a width not given is not held)
def test_rtf_style_carries_the_widths():
    fmt = rr.rtf_style(title_width="page", footnote_width=0.6)
    assert (fmt.shared["title_width"], fmt.shared["footnote_width"]) == ("page", 0.6)
    assert "title_width" not in rr.rtf_style().shared
    assert "footnote_width" not in rr.rtf_style().shared


# R: "the rtfreporter.* options are honoured"
def test_the_footnote_width_option_is_read_at_render_time():
    old = rr.rtfreporter_options(footnote_width="page")
    try:
        assert "footnote_width" not in rr.rtf_style().shared
        assert p5_out(_block()) == p5_golden(N, "fn_option")
    finally:
        rr.rtfreporter_options(**old)


# R: "a header with no width still spans the writable width"
def test_a_header_with_no_width_spans_the_writable_width():
    assert p5_out(_hdr(rr.rtf_header([{"l": "L", "r": "R"}]))) == p5_golden(N, "hdr_none")


# R: "the header takes 'page', a fraction and twips"
@pytest.mark.parametrize(("width", "golden"), [("page", "hdr_page"), (0.5, "hdr_half"),
                                               (6000, "hdr_6000")])
def test_the_header_width(width, golden):
    h = rr.rtf_header([{"l": "L", "r": "R"}], width=width)
    assert p5_out(_hdr(h)) == p5_golden(N, golden)


# R: "the legacy width_twips still wins"
def test_width_twips_wins_over_width():
    h = rr.rtf_header([{"l": "L", "r": "R"}], width_twips=5000, width="page")
    assert p5_out(_hdr(h)) == p5_golden(N, "hdr_legacy")


# R: "rtf_footer() takes the same argument"
def test_rtf_footer_takes_the_width():
    assert rr.rtf_footer([{"l": "x"}], width=0.5).width == 0.5
    with pytest.raises(ValueError, match="content"):
        rr.rtf_footer([{"l": "x"}], width="wide")


# R: "output is byte-identical when no width is given"
def test_content_spelled_out_writes_the_same_bytes():
    spelled = rr.rtf_style(title_width="content", footnote_width="content")
    assert p5_out(_block(spelled)) == p5_out(_block()) == p5_golden(N, "both_content")

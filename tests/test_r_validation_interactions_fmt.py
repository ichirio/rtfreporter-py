"""R tests/testthat/test-validation-interactions.R, ported (P5d batch d).

The listing blocks FT-IX027 and FT-IX028 only; the file's other blocks are
ported elsewhere.
"""

import rtfreporter as rr


def _vi_ae():
    return {"USUBJID": [f"XP-01-{i:03d}" for i in range(1, 7)],
            "AEDECOD": ["HEADACHE", "NAUSEA", "DIZZINESS"] * 2}


def _vi_lspec(**kw):
    return rr.listing_spec([rr.listing_col("USUBJID"), rr.listing_col("AEDECOD")], **kw)


# R: FT-IX027 [FR-IX353]
def test_caller_blank_row_first_wins_over_listing_spec_in_both_orders():
    def blanks(spec, **kw):
        pages = rr.as_rtftables(_vi_ae(), listing=spec, max_rows=3, **kw)
        out = []
        for p in pages:
            if p.blank_rows not in out:
                out.append(p.blank_rows)
        return out

    # the spec alone decides
    assert blanks(_vi_lspec()) == [[0]]
    assert blanks(_vi_lspec(blank_row_first=False)) == [[]]
    # the caller's False over the spec's True, and the caller's True over False
    assert blanks(_vi_lspec(), blank_row_first=False) == [[]]
    assert blanks(_vi_lspec(blank_row_first=False), blank_row_first=True) == [[0]]


def _state(spec):
    return ([(c.width, c.rel_width, c.label) for c in spec.cols], spec.fit)


# R: FT-IX028 [FR-IX354]
def test_fit_total_width_wins_over_page_font_and_size_which_are_not_read():
    d = _vi_ae()
    given = rr.fit_listing_widths(d, _vi_lspec(), total_width=40)
    assert given.fit["total_width"] == 40
    assert sum(c.width for c in given.cols) + 1 == 40
    # another page, font and size change nothing
    assert _state(rr.fit_listing_widths(d, _vi_lspec(), total_width=40,
                                        page=rr.rtf_page(paper_size="A4"), font="Arial",
                                        font_size_half_points=30)) == _state(given)
    # not even values that would stop without it
    assert _state(rr.fit_listing_widths(d, _vi_lspec(), total_width=40,
                                        page={"margin_left_in": 6, "margin_right_in": 6},
                                        font_size_half_points=0)) == _state(given)
    # without it, the page and the font decide
    assert rr.fit_listing_widths(d, _vi_lspec()).fit["total_width"] != 40

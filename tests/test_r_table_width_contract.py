"""Port of R tests/testthat/test-table-width-contract.R (#382): the table-width
vocabulary (column_widths_twips, col_rel_width, table_width_twips,
table_width_pct, nothing), and that as_rtftables() speaks it.  The widths are
read off the rendered file as R's test reads them; where R's test states no
number they are R's (data-raw/xcheck/p5b_headers_r.R)."""

import re

import rtfreporter as rr
from helpers import p5_json

R = p5_json("table_width_contract", "widths")
WRITABLE = int((11 - 1.5) * 1440)   # landscape Letter, 0.75in margins


def _wdf():
    return {"A": ["aaaa", "bb"], "B": ["cccccccc", "d"], "C": ["ee", "ffff"]}


def _widths(tbl):
    """The per-column widths of the widest table row in the rendered file."""
    doc = rr.rtf_document(page=rr.rtf_page(orientation="landscape"))
    doc = rr.rtf_section(doc, header=rr.rtf_header([["T"]]))
    txt = rr.generate_rtfreport(rr.rtf_tables(doc, [tbl]))
    cand = [[int(x) for x in re.findall(r"\\cellx(\d+)", r)] for r in txt.split("\\trowd")]
    n = max(cand, key=len)
    return [b - a for a, b in zip([0] + n[:-1], n, strict=True)]


def _one(**kw):
    return rr.as_rtftables(_wdf(), **kw)[0]


# R: "nothing given fills the writable width, by default_col_widths()"
def test_nothing_given_fills_the_writable_width():
    w = _widths(rr.rtftable(_wdf()))
    assert sum(w) == WRITABLE
    assert w == R["nothing"]


# R: "col_rel_width apportions the total"
def test_col_rel_width_apportions_the_total():
    assert _widths(rr.rtftable(_wdf(), col_rel_width=[3, 2, 1])) == [6840, 4560, 2280]


# R: "column_widths_twips is absolute and sets the total itself"
def test_column_widths_twips_is_absolute():
    assert _widths(rr.rtftable(_wdf(), column_widths_twips=[1000, 2000, 3000])) == [1000, 2000, 3000]


# R: "table_width_twips is the total, absolute"
def test_table_width_twips_is_the_total():
    assert _widths(rr.rtftable(_wdf(), table_width_twips=6000)) == R["twips"]
    assert _widths(rr.rtftable(_wdf(), table_width_twips=6000,
                               col_rel_width=[3, 2, 1])) == [3000, 2000, 1000]


# R: "table_width_pct is the total, as a share of the writable width"
def test_table_width_pct_is_a_share_of_the_writable_width():
    w = _widths(rr.rtftable(_wdf(), table_width_pct=50))
    assert sum(w) == WRITABLE // 2 and w == R["pct"]
    assert _widths(rr.rtftable(_wdf(), table_width_pct=50,
                               col_rel_width=[3, 2, 1])) == [3420, 2280, 1140]


# R: "the absolute total wins over the percentage"
def test_the_twips_win_over_the_percentage():
    assert _widths(rr.rtftable(_wdf(), table_width_twips=6000, table_width_pct=50,
                               col_rel_width=[3, 2, 1])) == [3000, 2000, 1000]


# R: "as_rtftables() honours an absolute total width"
def test_as_rtftables_honours_the_twips():
    assert _widths(_one(table_width_twips=6000)) == R["one_twips"]
    assert _widths(_one(table_width_twips=6000, col_rel_width=[3, 2, 1])) == [3000, 2000, 1000]


# R: "as_rtftables() matches rtftable() on every spelling"
def test_as_rtftables_matches_rtftable_on_every_spelling():
    for kw in [{"col_rel_width": [3, 2, 1]},
               {"column_widths_twips": [1000, 2000, 3000]},
               {"table_width_twips": 6000},
               {"table_width_twips": 6000, "col_rel_width": [3, 2, 1]},
               {"table_width_pct": 50, "col_rel_width": [3, 2, 1]},
               {"table_width_twips": 6000, "table_width_pct": 50, "col_rel_width": [3, 2, 1]}]:
        assert _widths(_one(**kw)) == _widths(rr.rtftable(_wdf(), **kw)), kw


# R: "auto_width sizes the columns within the total it is given"
def test_auto_width_sizes_within_the_total():
    bare = _widths(_one(auto_width=True))
    assert sum(bare) < WRITABLE and bare == R["auto"]
    assert _widths(_one(auto_width=True, table_width_twips=6000)) == R["auto_twips"]
    assert _widths(_one(auto_width=True, table_width_pct=50)) == R["auto_pct"]
    assert _widths(_one(auto_width=True, table_width_pct_of_writable=0.5)) == R["auto_frac"]
    assert sum(R["auto_pct"]) == WRITABLE // 2


# R: "an explicit per-column width still beats auto_width"
def test_explicit_widths_beat_auto_width():
    assert _widths(_one(auto_width=True, column_widths_twips=[1000, 2000, 3000])) == \
        [1000, 2000, 3000]
    assert _widths(_one(auto_width=True, col_rel_width=[3, 2, 1])) == [6840, 4560, 2280]


# R: "a listing reaches the same contract"
def test_a_listing_reaches_the_same_contract():
    d = {"USUBJID": ["01-701-1015", "01-701-1023"], "AEDECOD": ["HYPERGLYCAEMIA", "SKIN ULCER"]}
    spec = rr.listing_spec([rr.listing_col("USUBJID", width=11),
                            rr.listing_col("AEDECOD", width=16)], spacer=False)
    w = _widths(rr.as_rtftables(d, listing=spec, table_width_twips=6000)[0])
    assert sum(w) == 6000 and w == R["listing"]


# R: "FT-TB992 [FR-TB628]: as_rtftables() and rtftable(): given both
# percentages, table_width_pct wins" (FR-TB568 for rtftable())
def test_ft_tb992_table_width_pct_wins_over_the_fraction():
    want = round(WRITABLE * 0.5)
    assert sum(_widths(rr.rtftable(_wdf(), table_width_pct=50,
                                   table_width_pct_of_writable=0.8))) == want
    assert _widths(rr.rtftable(_wdf(), table_width_pct=50,
                               table_width_pct_of_writable=0.8)) == R["both_pct"]
    assert _widths(_one(table_width_pct=50, table_width_pct_of_writable=0.8)) == R["one_both_pct"]
    assert _widths(_one(auto_width=True, table_width_pct=50,
                        table_width_pct_of_writable=0.8)) == R["auto_both_pct"]
    # the order the two are written in does not matter
    assert sum(_widths(_one(auto_width=True, table_width_pct_of_writable=0.8,
                            table_width_pct=50))) == want

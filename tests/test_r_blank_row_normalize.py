"""Port of R tests/testthat/test-blank-row-normalize.R: rtftable(
blank_row_normalize=) -- "detect" turns an all-empty data row into one
full-width blank row, "collapse" merges a run of blank rows.  Output is
compared byte for byte with R (data-raw/xcheck/p5_r.R)."""

import re

import pytest
from helpers import p5_golden, p5_out

import rtfreporter as rr

N = "blank_row_normalize"


def _one(df, **kw):
    return (rr.rtf_document().rtf_section(page=1, header=None, footer=None)
            .rtf_tables(rr.rtftable(df, **kw)))


def _blank_rows(txt):
    return len(re.findall(r"\\trgaph0\\trleft0", txt))


MIX = {"A": ["x", "", "y", "", "", "z"], "B": ["1", "", "2", "", "", "3"]}


def test_stored_resolved_none_disables_bad_token_errors():
    df = {"A": ["x"]}
    assert rr.rtftable(df).blank_row_normalize == {"detect", "collapse"}
    assert rr.rtftable(df, blank_row_normalize="none").blank_row_normalize == set()
    assert rr.rtftable(df, blank_row_normalize=None).blank_row_normalize == set()
    assert rr.rtftable(df, blank_row_normalize=[]).blank_row_normalize == set()
    assert rr.rtftable(df, blank_row_normalize="detect").blank_row_normalize == {"detect"}
    with pytest.raises(ValueError, match="subset of"):
        rr.rtftable(df, blank_row_normalize="bogus")


@pytest.mark.parametrize("id,kw,n", [
    ("mix_detect", {"blank_row_normalize": "detect"}, 3),
    ("mix_none", {"blank_row_normalize": "none"}, 0),
    ("mix_default", {}, 2),
    ("mix_collapse", {"blank_row_normalize": "collapse"}, 0),
])
def test_detect_and_collapse(id, kw, n):
    out = p5_out(_one(MIX, **kw))
    assert out == p5_golden(N, id)
    assert _blank_rows(out) == n


def test_collapse_merges_a_separator_next_to_a_detected_blank():
    out = p5_out(_one({"A": ["x", "", "y"], "B": ["1", "", "2"]}, blank_rows=[1]))
    assert out == p5_golden(N, "separator_next_to_blank")
    assert _blank_rows(out) == 1


def test_nbsp_indented_row_is_not_blank():
    nb = " "
    out = p5_out(_one({"A": ["Group", nb + nb + "Sub", "x"], "B": ["", "", "1"]},
                      blank_row_normalize="detect"))
    assert out == p5_golden(N, "nbsp_indent")
    assert _blank_rows(out) == 0


def test_flows_from_as_rtftables_to_each_page():
    pages = rr.as_rtftables({"grp": ["A", "A", "B", "B"], "val": ["1", "", "2", ""]},
                            split="rows", split_rows=[2])
    for p in pages:
        assert p.blank_row_normalize == {"detect", "collapse"}
    assert p5_out(pages) == p5_golden(N, "paged")

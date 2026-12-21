"""R tests/testthat/test-cov-as-rtftables.R, ported (P5d batch a).

User ``cell_styles`` passed to ``as_rtftables()`` follow their rows through
``sort_by`` and win over a source's own styles; ``border_group`` with
``page_by`` finds the groups inside each page.  The two rlistings blocks are
R-only (rlistings is an R table source).
"""

import pandas as pd
import pytest

import rtfreporter as rr


# R: "user cell_styles in ... follow their rows through sort_by"
def test_user_cell_styles_follow_their_rows_through_sort_by():
    df = pd.DataFrame({"k": ["b", "a", "c"], "v": ["2", "1", "3"]})
    p = rr.as_rtftables(df, sort_by="k", cell_styles=[{"bold": True}, None, None])
    assert [r[0] for r in p[0].rows] == ["a", "b", "c"]
    bold = [bool((cs or {}).get("bold")) for cs in p[0].cell_styles]
    # the bold row was "b" (row 1); after the sort it is row 2
    assert bold == [False, True, False]


# R: "user cell_styles in ... win over none from the source, unsorted"
def test_user_cell_styles_unsorted():
    df = pd.DataFrame({"k": ["b", "a"], "v": ["2", "1"]})
    p = rr.as_rtftables(df, cell_styles=[None, {"italic": True}])
    assert p[0].cell_styles[0] is None
    assert p[0].cell_styles[1]["italic"] is True


# R: "border_group with page_by finds groups inside each page"
def test_border_group_with_page_by_finds_groups_inside_each_page():
    d = pd.DataFrame({
        "PG": ["P1", "P1", "P1", "P1", "P2", "P2", "P2"],
        "Item": ["Age", " Mean", " SD", "Sex", "Age", " Mean", " SD"],
        "V": [str(i) for i in range(1, 8)],
    })
    p = rr.as_rtftables(d, page_by="PG", group_by="indent", group_col="Item",
                        style=rr.rtf_table_style(border_group=rr.rtf_border(bottom=True)))
    assert len(p) == 2

    def has_rule(pg):
        cs = pg.cell_styles or [None] * len(pg.rows)
        return [c is not None and c.get("border") is not None for c in cs]

    # page P1: two groups (Age..SD, Sex): a rule under SD and under Sex
    assert has_rule(p[0]) == [False, False, True, True]
    # page P2 holds one group only, so nothing is ruled there
    assert has_rule(p[1]) == [False, False, False]


# R: "user cell_styles replace a gt table's own styles and follow sort_by"
def test_user_cell_styles_replace_gt_styles_and_follow_sort_by():
    gt = pytest.importorskip("great_tables")
    df = pd.DataFrame({"k": ["b", "a", "c"], "v": ["2", "1", "3"]})
    g = gt.GT(df).tab_style(gt.style.text(weight="bold"),
                            gt.loc.body(columns="v", rows=[0]))
    # the gt style alone is read onto row 1
    assert rr.as_rtftables(g)[0].cell_styles[0]["bold"] == [None, True]
    p = rr.as_rtftables(g, sort_by="k", cell_styles=[{"italic": True}, None, None])
    assert [r[0] for r in p[0].rows] == ["a", "b", "c"]
    cs = p[0].cell_styles
    assert cs[0] is None
    assert cs[1] == {"italic": True}
    assert cs[2] is None


# R: "user cell_styles of the wrong length are refused"
def test_user_cell_styles_of_the_wrong_length_are_refused():
    df = pd.DataFrame({"k": ["b", "a", "c"]})
    with pytest.raises(ValueError, match=r"`cell_styles` length \(1\) must equal the "
                                         r"number of data rows \(3\)\."):
        rr.as_rtftables(df, cell_styles=[{"italic": True}])

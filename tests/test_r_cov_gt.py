"""Port of R tests/testthat/test-cov-gt.R: gt's footnote mark sets, marks on
two-stub and summary cells, summary rows in the body, hand-written mark spans
and row groups.  The same tables are built with great_tables; the rows,
footnote lines and labels are compared with R's
(data-raw/xcheck/p5b4_r.R)."""

import pytest

import rtfreporter as rr
from helpers import p5_json

pd = pytest.importorskip("pandas")
gt = pytest.importorskip("great_tables")
from great_tables import loc, style  # noqa: E402

R = p5_json("cov_gt", "values")
DF = pd.DataFrame({"id": ["a", "b", "c"], "x": [1, 2, 3], "y": [4, 5, 6]})


def _vec(v):
    # jsonlite writes a length-1 vector as a scalar
    return v if isinstance(v, list) else [v]


def _same(t, key):
    r = R[key]
    rows = [["" if v is None else v for v in row] for row in t.rows]
    want = [_vec(row) for row in r["rows"]] if isinstance(r["rows"][0], list) \
        else [[v] for v in r["rows"]]
    assert rows == want
    assert (t.footnotes or []) == _vec(r["footnotes"])
    assert t.col_header[-1].labels == _vec(r["header"])


def _sum(cols):
    return lambda d: d[cols].sum()


# R: "opt_footnote_marks('standard') gives the *, dagger marks"
def test_standard_marks():
    g = (gt.GT(DF, rowname_col="id")
         .tab_footnote("Note one", loc.body(columns="x", rows=[0]))
         .tab_footnote("Note two", loc.stub(rows=[1]))
         .opt_footnote_marks(marks="standard"))
    t = rr.as_rtftable(g)
    assert t.footnotes == ["^{*} Note one", "^{†} Note two"]
    assert t.rows[0][1] == "^{*} 1"
    assert t.rows[1][0] == "b^{†}"
    _same(t, "standard")


# R: "opt_footnote_marks('extended') runs through all six symbols"
def test_extended_marks():
    g = gt.GT(DF, rowname_col="id").opt_footnote_marks("extended")
    for i in range(1, 6):
        g = g.tab_footnote(f"Body note {i}", loc.body(columns="x", rows=[0]))
    t = rr.as_rtftable(g.tab_footnote("Label note", loc.column_labels(columns="y")))
    assert len(t.footnotes) == 6
    assert t.footnotes[0] == "^{*} Label note"
    assert t.footnotes[5] == "^{¶} Body note 5"
    assert t.col_header[-1].labels[2] == "y^{*}"
    _same(t, "extended")


# R: "custom footnote marks double once the set runs out"
def test_custom_marks_double():
    g = (gt.GT(DF)
         .tab_footnote("First", loc.body(columns="x", rows=[0]))
         .tab_footnote("Second", loc.body(columns="x", rows=[1]))
         .tab_footnote("Third", loc.body(columns="x", rows=[2]))
         .opt_footnote_marks(marks=["p", "q"]))
    t = rr.as_rtftable(g)
    assert t.footnotes == ["^{p} First", "^{q} Second", "^{pp} Third"]
    _same(t, "custom")


D2 = pd.DataFrame({"g": ["A", "A", "B"], "id": ["a", "b", "c"], "x": [1, 2, 3]})


# R: "a cells_stub(columns =) footnote on a two-stub gt is numbered by its row"
def test_two_stub_column_notes_numbered_by_row():
    g = (gt.GT(D2, rowname_col=["g", "id"])
         .tab_footnote("On id", loc.stub(rows=[1], columns="id"))
         .tab_footnote("On g", loc.stub(rows=[2], columns="g")))
    t = rr.as_rtftable(g)
    assert t.footnotes == ["^{1} On id", "^{2} On g"]
    _same(t, "two_stub_cols")


# R: "FT-TB1160-1 [FR-TB639]: a cells_stub(columns =) footnote mark shows on
# the two-stub cell"
def test_two_stub_cell_marks():
    g = (gt.GT(D2, rowname_col=["g", "id"])
         .tab_footnote("On id", loc.stub(rows=[1], columns="id"))
         .tab_footnote("On x", loc.body(rows=[2], columns="x")))
    t = rr.as_rtftable(g)
    assert t.rows[1][1] == "b^{1}"
    assert t.rows[2][2] == "^{2} 3"
    _same(t, "two_stub_body")


# R: "summary and grand-summary footnotes are numbered after the body"
def test_summary_footnotes_numbered_after_the_body():
    df = DF.assign(grp=["G1", "G1", "G2"])
    g = (gt.GT(df, rowname_col="id", groupname_col="grp")
         .summary_rows(fns={"sum": _sum(["x", "y"])})
         .tab_footnote("Sum note", loc.summary(groups="G1", columns="x", rows=[0]))
         .grand_summary_rows(fns={"sum": _sum(["x", "y"])})
         .tab_footnote("Grand note", loc.grand_summary(columns="y", rows=[0])))
    t = rr.as_rtftables(g)[0]
    assert t.footnotes == ["^{1} Sum note", "^{2} Grand note"]
    _same(t, "summary_marks")


# R: "FT-TB1160-2 [FR-TB640]: summary_rows() and grand_summary_rows() rows are
# printed in the body"
def test_summary_rows_printed_in_the_body():
    df = pd.DataFrame({"id": ["a", "b", "c"], "x": [1, 2, 3], "grp": ["G1", "G1", "G2"]})
    g = (gt.GT(df, rowname_col="id", groupname_col="grp")
         .summary_rows(fns={"Total": _sum(["x"])})
         .grand_summary_rows(fns={"All": _sum(["x"])}))
    t = rr.as_rtftables(g)[0]
    assert [r[0].strip("  ") for r in t.rows] == \
        ["G1", "a", "b", "Total", "G2", "c", "Total", "All"]
    _same(t, "summary_body")


# R: "a footnote on a spanner whose columns are all hidden is left out"
def test_note_on_a_hidden_spanner_is_left_out():
    df = pd.DataFrame({"id": ["a", "b"], "x": [1, 2]})
    g = (gt.GT(df).tab_spanner("Sp", columns=["x"]).cols_hide("x")
         .tab_footnote("Spanner note", loc.spanner_labels(ids=["Sp"]))
         .tab_footnote("Label note", loc.column_labels(columns="id")))
    t = rr.as_rtftable(g)
    assert t.footnotes == ["^{1} Label note"]
    _same(t, "hidden_spanner")


# R: "a hand-written footnote span with no <sup> keeps its text as the mark"
def test_hand_written_mark_span():
    df = pd.DataFrame({"x": ['A<span class="gt_footnote_marks">7</span>',
                             'B<span class="gt_footnote_marks"> </span>']})
    t = rr.as_rtftable(gt.GT(df).fmt_passthrough("x", escape=False))
    assert [r[0] for r in t.rows] == ["A^{7}", "B"]
    _same(t, "span")


# R: "body styles are skipped with a warning when some rows have no row group"
# (R builds it with gt::tab_row_group(rows = 1:2); great_tables has no
# tab_row_group(), so the third row has no value in groupname_col)
def test_body_styles_skipped_when_some_rows_have_no_group():
    df = DF.assign(grp=["G", "G", None])
    g = gt.GT(df, groupname_col="grp").tab_style(style.text(weight="bold"),
                                                 loc.body(columns="x", rows=[2]))
    with pytest.warns(UserWarning, match=(
            r"gt row-group layout not recognized; body tab_style\(\) styling was skipped")):
        t = rr.as_rtftables(g)
    assert len(t) == 1
    assert [r[0] for r in t[0].rows] == ["G", "  a", "  b", "c"]


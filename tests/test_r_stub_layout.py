"""Port of R tests/testthat/test-stub-layout.R (#312): stub_cols(layout=) and
stub_cols(label_span=).  A rendered table is compared byte for byte with R's
``.render_rtftable()`` (data-raw/xcheck/p5b_headers_r.R); R's ``NA`` is
``None``; R's ``attr(, "rtf_label_rows")`` (1-based) is the result's
``label_rows`` (0-based)."""

import pytest

import rtfreporter as rr
from helpers import p5_json, render

R = p5_json("stub_layout", "rendered")
VARS = ["group", "label"]
NB = " "


def _df():
    return {"group": ["grp1", "grp1", "grp2", "grp2"],
            "label": ["label1", "label2", "label3", "label4"],
            "HOGE": ["1 (1.11)", "2 (2.22)", "3 (3.33)", "4 (4.44)"]}


def _col(fr, name):
    j = fr.column_names.index(name)
    return [r[j] for r in fr.rows]


def _render(fr, widths):
    return render(rr.rtftable(fr, border="tfl", column_widths_twips=widths), 9360)


def _cells(rtf):
    """The cells of each row (R's .cells(), one count per row)."""
    return [r.count("cellx") for r in rtf.split("\\row") if "cellx" in r]


# R: "the hierarchy columns are kept, in their original order"
def test_columns_keeps_the_hierarchy_columns():
    assert rr.stub_cols(_df(), vars=VARS, layout="columns").column_names == ["group", "label", "HOGE"]


# R: "a group value gets its own row and is blank on member rows"
def test_a_group_value_gets_its_own_row():
    out = rr.stub_cols(_df(), vars=VARS, layout="columns", indent=0)
    assert _col(out, "group") == ["grp1", None, None, "grp2", None, None]
    assert _col(out, "label") == [None, "label1", "label2", None, "label3", "label4"]
    assert _col(out, "HOGE") == [None, "1 (1.11)", "2 (2.22)", None, "3 (3.33)", "4 (4.44)"]


# R: "the leaf is indented in its own column"
def test_the_leaf_is_indented_in_its_own_column():
    out = rr.stub_cols(_df(), vars=VARS, layout="columns")
    assert _col(out, "label")[1] == NB * 4 + "label1"
    assert _col(out, "group")[0] == "grp1"


# R: "indent = 0 leaves the leaf unpadded"
def test_indent_0_leaves_the_leaf_unpadded():
    assert _col(rr.stub_cols(_df(), vars=VARS, layout="columns", indent=0), "label")[1] == "label1"


# R: "the row count grows by one per group"
def test_one_row_more_per_group():
    assert len(rr.stub_cols(_df(), vars=VARS, layout="columns").rows) == 6


# R: "a column label attribute survives" -- a column's label is
# df.attrs["labels"] here (docs/r-differences.md), and it heads the column
def test_a_column_label_survives():
    pd = pytest.importorskip("pandas")
    d = pd.DataFrame(_df())
    d.attrs["labels"] = {"group": "Group"}
    pg = rr.as_rtftables(d, stub=rr.stub_spec(VARS, layout="columns"))
    assert pg[0].col_header[0].labels == ["Group", "label", "HOGE"]   # R's header


# R: "nothing is merged: every row keeps the full cell count"
def test_columns_merges_nothing():
    out = _render(rr.stub_cols(_df(), vars=VARS, layout="columns"), [2000, 3000, 4000])
    assert out == R["columns"]
    assert set(_cells(out)) == {3}


# R: "label_span with layout = columns is an error"
def test_label_span_with_columns_is_an_error():
    with pytest.raises(ValueError, match='applies to layout = "merged" only'):
        rr.stub_cols(_df(), vars=VARS, layout="columns", label_span=True)


# R: "label with layout = columns is an error"
def test_label_with_columns_is_an_error():
    with pytest.raises(ValueError, match="does not create"):
        rr.stub_cols(_df(), vars=VARS, layout="columns", label="Group / Label")


# R: "label_span is validated"
def test_label_span_is_checked():
    for bad in ("yes", None):
        with pytest.raises(ValueError, match="must be True or False"):
            rr.stub_cols(_df(), vars=VARS, label_span=bad)


# R: "an unknown layout is rejected"
def test_an_unknown_layout_is_rejected():
    with pytest.raises(ValueError):
        rr.stub_cols(_df(), vars=VARS, layout="nope")


# R: "the spanned rows are recorded on the result" -- R's c(1, 4)
def test_the_spanned_rows_are_recorded():
    assert list(rr.stub_cols(_df(), vars=VARS, label_span=True).label_rows) == [0, 3]


# R: "the default records nothing"
def test_the_default_records_nothing():
    assert not rr.stub_cols(_df(), vars=VARS).label_rows


# R: "a group row renders as one cell and the rest do not"
def test_a_group_row_is_one_cell():
    out = _render(rr.stub_cols(_df(), vars=VARS, indent=0, label_span=True), [4000, 5000])
    assert out == R["span"]
    n = _cells(out)
    assert (n[0], n[1], n[2], n[4]) == (2, 1, 2, 1)


# R: "without label_span every row keeps the full cell count"
def test_without_label_span_nothing_is_merged():
    out = _render(rr.stub_cols(_df(), vars=VARS, indent=0), [4000, 5000])
    assert out == R["no_span"]
    assert set(_cells(out)) == {2}


# R: "the merged cell runs to the table's right edge"
def test_the_merged_cell_runs_to_the_right_edge():
    out = _render(rr.stub_cols(_df(), vars=VARS, indent=0, label_span=True), [4000, 5000])
    grp = [r for r in out.split("\\row") if "grp1" in r]
    assert len(grp) == 1 and "cellx9000" in grp[0]


# R: "a folded group-summary row is NOT spanned"
def test_a_folded_summary_row_is_not_spanned():
    d = {"group": ["grp1"] * 3, "label": [None, "label1", "label2"],
         "HOGE": ["9 (9.99)", "1 (1.11)", "2 (2.22)"]}
    out = rr.stub_cols(d, vars=VARS, label_span=True)
    assert _col(out, "HOGE")[0] == "9 (9.99)"
    assert not out.label_rows


# R: "the span survives paginate_cols() with no re-indexing"
def test_the_span_survives_paginate_cols():
    st = rr.stub_cols(_df(), vars=VARS, indent=0, label_span=True)
    data = {n: _col(st, n) for n in st.column_names}
    data["EXTRA"] = ["a", "b", "c", "d", "e", "f"]
    fr = rr.stub_cols(_df(), vars=VARS, indent=0, label_span=True)
    fr.column_names = list(data)
    fr.rows = [list(r) for r in zip(*data.values(), strict=True)]
    tbl = rr.rtftable(fr, border="tfl", column_widths_twips=[3000, 3000, 3000])
    pg = rr.paginate_cols(tbl, at=2, keep=0)
    assert len(pg) == 2
    assert [render(p, 9360) for p in pg] == R["split"]
    for p in pg:
        assert _cells(render(p, 9360))[1] == 1


# R: "a spanned row is never decimal-split"
def test_a_spanned_row_is_never_decimal_split():
    d = {"group": ["grp1", "grp1"], "label": ["label1", "label2"], "V": ["1.5", "2.25"]}
    out = rr.stub_cols(d, vars=VARS, indent=0, label_span=True)
    tbl = rr.set_decimal_split(rr.rtftable(out, border="none", column_widths_twips=[3000, 3000]),
                               cols=1)
    rtf = render(tbl, 9360)
    assert rtf == R["decimal"]
    n = _cells(rtf)
    assert (n[1], n[2]) == (1, 3)


# R: "the merged layout is unchanged when neither option is given"
def test_the_merged_layout_is_the_default():
    a = rr.stub_cols(_df(), vars=VARS)
    assert a.column_names == ["group / label", "HOGE"]
    assert len(a.rows) == 6
    assert _col(a, "HOGE")[0] is None

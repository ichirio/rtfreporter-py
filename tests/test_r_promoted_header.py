"""Port of R tests/testthat/test-promoted-header.R (R #1041): a gt labels
row promoted to cells (a column label with a tab_style() border) and the
verbs that address the labels row by column -- as_rtftables(stub=
stub_spec(label=)), style_header() and a named set_col_header().  Each
document is compared byte for byte with R's (data-raw/xcheck/p5_r.R)."""

import pytest

gt = pytest.importorskip("great_tables")
pd = pytest.importorskip("pandas")

from great_tables import loc, style  # noqa: E402

import rtfreporter as rr  # noqa: E402
from helpers import p5_golden, p5_out  # noqa: E402

N = "promoted_header"
DF = pd.DataFrame({"stat": ["n", "Mean"], "lbl": ["Age", "Age"],
                   "Placebo": ["10", "2.5"], "Active": ["12", "3.1"]})


def _gt(border=True):
    g = gt.GT(DF, rowname_col="stat")
    if border:
        g = g.tab_style(style.borders(sides="bottom"), loc.column_labels(columns="Placebo"))
    return g


def _pages():
    return rr.as_rtftables(_gt(), border="none")


def _labels(row):
    return [c.label for c in row.spans]


def _spans(row):
    return [(c.start, c.end) for c in row.spans]


def _bottoms(rtf, label):
    line = next(x for x in rtf.split("\n") if f"{label}\\cell" in x)
    defs = line.split("\\cellx")[:-1]
    return ["\\clbrdrb" in d for d in defs]


def test_the_gt_stub_column_is_named_rowname_as_in_r():
    assert _pages()[0].column_names == ["rowname", "lbl", "Placebo", "Active"]


def test_stub_label_heads_the_stub_on_a_promoted_row():
    d = {"soc": ["Cardiac", "Cardiac"], "pt": ["AF", "MI"], "n": ["1", "2"]}
    assert rr.stub_cols(d, vars=["soc", "pt"]).column_names[0] == "soc / pt"
    assert rr.stub_cols(d, vars=["soc", "pt"], label="Term").column_names[0] == "Term"
    st = rr.stub_spec(["rowname", "lbl"], label="Parameter")
    plain = rr.as_rtftables(_gt(False), stub=st)
    assert p5_out(plain) == p5_golden(N, "stub_plain")
    pages = rr.as_rtftables(_gt(), stub=st, border="none")
    row = pages[0].col_header[0]
    assert len(pages[0].col_header) == 1
    assert _labels(row) == ["Parameter", "Placebo", "Active"]
    assert _spans(row) == [(0, 0), (1, 1), (2, 2)]
    assert all(c.promoted for c in row.spans)
    assert row.spans[1].border.bottom.style == "single"
    rtf = p5_out(pages)
    assert rtf == p5_golden(N, "stub")
    assert _bottoms(rtf, "Parameter") == [False, True, False]


def test_style_header_patches_a_promoted_row():
    pages = _pages()
    assert p5_out(pages) == p5_golden(N, "plain")
    out = rr.style_header(pages, bold=True)
    row = out[0].col_header[0]
    assert all(c.bold for c in row.spans)
    assert not any(c.bold for c in pages[0].col_header[0].spans)   # a copy
    assert _labels(row) == ["", "lbl", "Placebo", "Active"]
    assert row.spans[2].border.bottom.style == "single"
    rtf = p5_out(out)
    assert rtf == p5_golden(N, "bold")
    assert _bottoms(rtf, "\\b Placebo\\b0 ") == [False, False, True, False]
    one = rr.style_header(pages, cols="Placebo", italic=True)
    assert [c.italic for c in one[0].col_header[0].spans] == [False, False, True, False]
    assert p5_out(one) == p5_golden(N, "italic_placebo")


def _tb():
    pc = lambda f, t, lab: rr.SpanCell(f, t, lab, promoted=True)  # noqa: E731
    return rr.rtftable(DF, border="none", col_header=[
        ["", "", "Arm A", "Arm B"],
        [pc(0, 1, "Parameter"), pc(2, 2, "Placebo"), pc(3, 3, "Active")]])


def test_style_header_reaches_a_spanning_promoted_cell():
    tb = _tb()
    s2 = rr.style_header(tb, row=1, cols="lbl", underline=True)
    assert s2.col_header[0] == tb.col_header[0]
    assert [c.underline for c in s2.col_header[1].spans] == [True, False, False]
    assert _spans(s2.col_header[1]) == [(0, 1), (2, 2), (3, 3)]
    assert p5_out(s2) == p5_golden(N, "span_u")
    s1 = rr.style_header(tb, row=0, cols="lbl", bold=True)
    assert s1.col_spec[1].header_bold
    assert [c.bold for c in s1.col_header[1].spans] == [True, False, False]
    assert p5_out(s1) == p5_golden(N, "span_b")


def test_a_named_set_col_header_renames_only_the_named_cells():
    tbl = rr.rtftable({"row_label": ["A"], "g1": [1], "g2": [2], "Total": [3]})
    assert rr.set_col_header(tbl, {"g1": "Low"}).col_header[0].labels == \
        ["row_label", "Low", "g2", "Total"]
    out = rr.set_col_header(_pages(), {"Placebo": "PBO"})
    row = out[0].col_header[0]
    assert len(out[0].col_header) == 1
    assert _labels(row) == ["", "lbl", "PBO", "Active"]
    assert _spans(row) == [(0, 0), (1, 1), (2, 2), (3, 3)]
    assert row.spans[2].border.bottom.style == "single"
    assert row.spans[3].border is None
    rtf = p5_out(out)
    assert rtf == p5_golden(N, "pbo")
    assert "rowname\\cell" not in rtf
    assert _bottoms(rtf, "PBO") == [False, False, True, False]
    with pytest.raises(ValueError, match='unknown column.*"Plaecbo"'):
        rr.set_col_header(_pages(), {"Plaecbo": "PBO"})


def test_a_spanning_promoted_cell_keeps_its_span():
    pc = lambda f, t, lab: rr.SpanCell(f, t, lab, promoted=True)  # noqa: E731
    tb = rr.rtftable(DF, col_header=[[pc(0, 1, "Parameter"), pc(2, 2, "Placebo"),
                                      pc(3, 3, "Active")]])
    sp = rr.set_col_header(tb, {"Active": "ACT"}).col_header[0]
    assert _labels(sp) == ["Parameter", "Placebo", "ACT"]
    assert _spans(sp) == [(0, 1), (2, 2), (3, 3)]
    sp = rr.set_col_header(tb, {"lbl": "Term"}).col_header[0]
    assert _labels(sp) == ["Term", "Placebo", "Active"]
    with pytest.raises(ValueError, match='columns 0-1 is targeted twice -- name "stat" '
                                         'and name "lbl"'):
        rr.set_col_header(tb, {"stat": "S", "lbl": "Term"})


def test_the_header_is_replaced_by_the_one_row():
    gs = _gt().tab_spanner("Treatment", columns=["Placebo", "Active"])
    ps = rr.as_rtftables(gs)
    assert len(ps[0].col_header) == 2
    assert p5_out(ps) == p5_golden(N, "spanner")
    out = rr.set_col_header(ps, {"Placebo": "PBO"})
    hs = out[0].col_header
    assert len(hs) == 1
    assert _labels(hs[0]) == ["", "lbl", "PBO", "Active"]
    assert hs[0].spans[2].border.bottom.style == "single"
    assert p5_out(out) == p5_golden(N, "spanner_pbo")

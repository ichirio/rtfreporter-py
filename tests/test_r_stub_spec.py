"""Port of R tests/testthat/test-stub-spec.R (#314): stub_spec(), one
argument for every stub setting, the cases tests/test_stub.py did not have.
A rendered table is compared byte for byte with R's ``.render_rtftable()``
(data-raw/xcheck/p5b_headers_r.R); R's ``NA`` is ``None``."""

import pytest

import rtfreporter as rr
from helpers import p5_json, render

R = p5_json("stub_spec", "rendered")
AE = {"SOC": ["Cardiac", "Cardiac", "GI"], "PT": ["AF", "Brady", "Nausea"],
      "N": ["3 (2.1%)", "1 (0.7%)", "5 (3.5%)"]}


def _cells(rtf):
    return [r.count("cellx") for r in rtf.split("\\row") if "cellx" in r]


def _col(tbl, name):
    j = tbl.column_names.index(name)
    return [r[j] for r in tbl.rows]


# R: "stub_spec() carries every stub_cols() setting"
def test_stub_spec_carries_every_setting():
    sp = rr.stub_spec(["SOC", "PT"], label="S / P", indent=0, layout="columns")
    assert (list(sp.vars), sp.label, sp.indent, sp.layout, sp.label_span) == \
        (["SOC", "PT"], "S / P", 0, "columns", False)


# R: "the defaults match stub_cols()"
def test_the_defaults_match_stub_cols():
    sp = rr.stub_spec(["SOC", "PT"])
    assert (sp.layout, sp.indent, sp.label, sp.label_span) == ("merged", 4, None, False)


# R: "vars is required"
def test_vars_is_required():
    with pytest.raises(TypeError):
        rr.stub_spec()   # a missing argument is Python's own error
    with pytest.raises(ValueError, match="`vars` is required"):
        rr.stub_spec(None)


# R: "an unknown layout is rejected at construction"
def test_an_unknown_layout_is_rejected():
    with pytest.raises(ValueError):
        rr.stub_spec(["SOC", "PT"], layout="nope")


# R: "it prints" (R's print, line for line)
def test_it_prints():
    assert repr(rr.stub_spec(["SOC", "PT"])).splitlines() == [
        "<rtf_stub_spec>", "  vars       : SOC, PT ", "  layout     : merged ",
        "  indent     : 4 "]
    assert repr(rr.stub_spec(["SOC", "PT"], label="S / P", indent=0, layout="columns",
                             label_span=True)).splitlines()[4:] == [
        "  label      : S / P ", "  label_span : TRUE"]


# R: "a bare vector is shorthand for stub_spec(vars)"
def test_a_bare_list_is_stub_spec_of_it():
    a = rr.as_rtftables(AE, stub=["SOC", "PT"])
    b = rr.as_rtftables(AE, stub=rr.stub_spec(["SOC", "PT"]))
    assert a[0].rows == b[0].rows and a[0].column_names == b[0].column_names


# R: "no stub at all is still the default"
def test_no_stub_is_the_default():
    assert rr.as_rtftables(AE)[0].column_names == ["SOC", "PT", "N"]


# R: "layout = columns is now reachable from as_rtftables()"
def test_layout_columns_from_as_rtftables():
    pg = rr.as_rtftables(AE, stub=rr.stub_spec(["SOC", "PT"], layout="columns"))
    assert pg[0].column_names == ["SOC", "PT", "N"]
    assert _col(pg[0], "SOC") == ["Cardiac", None, None, "GI", None]
    assert _col(pg[0], "N") == [None, "3 (2.1%)", "1 (0.7%)", None, "5 (3.5%)"]


# R: "layout = columns keeps the source column widths"
def test_layout_columns_keeps_the_column_widths():
    pg = rr.as_rtftables(AE, stub=rr.stub_spec(["SOC", "PT"], layout="columns"),
                         column_widths_twips=[2000, 3000, 4000])
    assert list(pg[0].column_widths_twips) == [2000, 3000, 4000]


# R: "label_span reaches the renderer through the pipeline"
def test_label_span_reaches_the_renderer():
    pg = rr.as_rtftables(AE, stub=rr.stub_spec(["SOC", "PT"], indent=0, label_span=True),
                         border="tfl", auto_width=True)
    rtf = render(pg[0], 9360)
    assert rtf == R["span"]
    n = _cells(rtf)
    assert (n[1], n[2], n[4]) == (1, 2, 1)


# R: "without label_span nothing is merged"
def test_without_label_span_nothing_is_merged():
    pg = rr.as_rtftables(AE, stub=rr.stub_spec(["SOC", "PT"], indent=0),
                         border="tfl", auto_width=True)
    rtf = render(pg[0], 9360)
    assert rtf == R["no_span"]
    assert set(_cells(rtf)) == {2}


# R: "a group-aware split still works through the spec"
def test_a_group_aware_split_through_the_spec():
    big = {"SOC": [s for s in "ABC" for _ in range(4)],
           "PT": [f"PT{i}" for i in range(1, 13)], "N": [str(i) for i in range(1, 13)]}
    assert len(rr.as_rtftables(big, stub=["SOC", "PT"], split="group_safe", max_rows=6)) > 1


# R: "the spec survives the list-input recursion"
def test_the_spec_survives_a_list_of_tables():
    pd = pytest.importorskip("pandas")
    pages = rr.as_rtftables([pd.DataFrame(AE), pd.DataFrame(AE)], stub=["SOC", "PT"])
    assert len(pages) == 2
    assert all(p.column_names == ["SOC / PT", "N"] for p in pages)


# R: "by_value + a spec splits by group first, then stubs each page"
def test_by_value_then_the_stub():
    df = {"grp": ["G1"] * 3 + ["G2"] * 3, "SOC": ["A", "A", "B"] * 2,
          "PT": [f"PT{i}" for i in range(1, 7)], "N": [str(i) for i in range(1, 7)]}
    assert len(rr.as_rtftables(df, stub=["SOC", "PT"], split="by_value", group_col="grp")) == 2

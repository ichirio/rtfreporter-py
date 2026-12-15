"""great_tables input compared byte-for-byte with the R package's gt input
(``data-raw/xcheck/gt_r.R`` writes ``tests/xcheck_golden/gt/``): the source
column names kept verbatim (R #458), and the table's own metadata --
alignment, widths, cell styles, labels, spanners -- following its columns
through ``drop_cols`` and ``stub``."""

from pathlib import Path

import pandas as pd
import pytest

import rtfreporter as rr

gt = pytest.importorskip("great_tables")
from great_tables import loc, style  # noqa: E402

GOLDEN = Path(__file__).parent / "xcheck_golden" / "gt"
SRC = pd.DataFrame({
    "Characteristic": ["Age, Mean (SD)", "Sex, n (%)", "Weight, kg"],
    "Drug A (N=60)": ["54.2 (11.3)", "31 (51.7)", "70.1"],
    "2024 total": ["112", "58", "69.8"],
})
AE = pd.DataFrame({"SOC": ["Cardiac", "Cardiac", "Skin"],
                   "PT": ["Palpitations", "Tachycardia", "Rash"],
                   "n": ["3", "1", "5"]})


def _rtf(pages):
    return rr.rtf_tables(rr.rtf_document(), pages).to_rtf()


def _golden(name):
    return (GOLDEN / f"{name}.rtf").read_text(encoding="ascii").replace("\r\n", "\n")


def test_names_kept_verbatim_matches_r():
    pages = rr.as_rtftables(gt.GT(SRC))
    names = (GOLDEN / "names_verbatim.txt").read_text(encoding="utf-8").splitlines()
    assert pages[0].column_names == names == list(SRC.columns)
    pages = [rr.set_col_header(p, {"Drug A (N=60)": "Drug A"}) for p in pages]
    assert _rtf(pages) == _golden("names_verbatim")


def test_drop_cols_alignment_and_widths_match_r():
    g = (gt.GT(SRC)
         .cols_align("center", columns="Drug A (N=60)")
         .cols_align("right", columns="2024 total")
         .cols_width({"Characteristic": "50%", "Drug A (N=60)": "30%", "2024 total": "20%"}))
    assert _rtf(rr.as_rtftables(g, drop_cols="Drug A (N=60)")) == _golden("drop_align_width")


def test_drop_cols_styles_and_spanner_match_r():
    g = (gt.GT(SRC)
         .tab_spanner("Treatment", columns=["Drug A (N=60)", "2024 total"])
         .tab_style(style.fill(color="#FFFF00"), loc.body(columns="2024 total", rows=[0]))
         .tab_style(style.text(weight="bold"), loc.body(columns="Characteristic", rows=[1])))
    assert _rtf(rr.as_rtftables(g, drop_cols="Drug A (N=60)")) == _golden("drop_styles_spanner")


def test_stub_labels_and_styles_match_r():
    g = (gt.GT(AE)
         .cols_label(n="Count")
         .cols_align("center", columns="n")
         .tab_style(style.text(style="italic"), loc.body(columns="n", rows=[1])))
    pages = rr.as_rtftables(g, stub=rr.stub_spec(["SOC", "PT"]))
    assert _rtf(pages) == _golden("stub_labels_styles")


def test_stub_and_drop_cols_match_r():
    g = gt.GT(AE.assign(ord=["1", "2", "3"])).cols_align("right", columns="n")
    pages = rr.as_rtftables(g, stub=rr.stub_spec(["SOC", "PT"]), drop_cols="ord")
    assert _rtf(pages) == _golden("stub_and_drop")


def test_by_value_stub_keeps_gt_metadata_matches_r():
    g = (gt.GT(AE)
         .cols_label(n="Count")
         .cols_align("center", columns="n")
         .tab_style(style.text(style="italic"), loc.body(columns="n", rows=[1])))
    pages = rr.as_rtftables(g, split="by_value", group_col="SOC",
                            stub=rr.stub_spec(["SOC", "PT"]))
    assert _rtf(pages) == _golden("by_value_stub")


# -- gt's footnote marks and several stub columns (#68) ------------------------
# R 0.9.0 wrote the goldens (data-raw/xcheck/gt_r.R, cases 7-10).

MARKS_DF = pd.DataFrame({"g": ["A", "A", "B"], "id": ["a", "b", "c"],
                         "x": [1, 2, 3], "y": [4, 5, 6]})


def test_two_stub_columns_match_r():
    """Both stub columns print, in data order (R's slots path)."""
    pages = rr.as_rtftables(gt.GT(MARKS_DF, rowname_col=["g", "id"]))
    assert pages[0].rows == [["A", "a", "1", "4"], ["A", "b", "2", "5"],
                             ["B", "c", "3", "6"]]
    assert _rtf(pages) == _golden("two_stub")


def test_two_stub_marks_match_r():
    """Labels, lines and the two-stub body carry the marks (rtfreporter#1160):
    after a stub cell's text -- every stub column for ``loc.stub(rows=)``, as
    gt resolves it -- and before a right-aligned value."""
    g = (gt.GT(MARKS_DF, rowname_col=["g", "id"]).tab_header("T", "S")
         .tab_spanner("Sp", columns=["x", "y"])
         .tab_footnote("On x", loc.body(columns="x", rows=[1]))
         .tab_footnote("On label", loc.column_labels(columns="x"))
         .tab_footnote("On id", loc.stub(rows=[1]))
         .tab_footnote("General"))
    pages = rr.as_rtftables(g)
    assert pages[0].footnotes == ["General", "^{1} On label", "^{2} On id", "^{3} On x"]
    assert pages[0].rows[1] == ["A^{2}", "b^{2}", "^{3}\u00a02", "5"]
    assert _rtf(pages) == _golden("two_stub_marks")


def test_summary_rows_match_r():
    """summary_rows() at the end of each group, grand_summary_rows() at the end
    of the table, as gt prints them (rtfreporter#1160)."""
    from great_tables import vals

    df = pd.DataFrame({"id": ["a", "b", "c"], "x": [1, 2, 3], "y": [4, 5, 6],
                       "grp": ["G1", "G1", "G2"]})
    g = (gt.GT(df, rowname_col="id", groupname_col="grp")
         .summary_rows(fns={"Total": lambda d: d.sum(numeric_only=True)},
                       fmt=vals.fmt_integer)
         .grand_summary_rows(fns={"All": lambda d: d.sum(numeric_only=True)},
                             fmt=vals.fmt_integer))
    pages = rr.as_rtftables(g)
    assert [r[0].strip("\u00a0") for r in pages[0].rows] == [
        "G1", "a", "b", "Total", "G2", "c", "Total", "All"]
    assert _rtf(pages) == _golden("summary_rows")


def test_footnote_marks_match_r():
    """gt's numbering: title, spanner, stub, body in reading order; one number
    per text; a right-aligned cell's mark before its value."""
    g = (gt.GT(MARKS_DF[["id", "x", "y"]], rowname_col="id").tab_header("T", "S")
         .tab_spanner("Sp", columns=["x", "y"])
         .tab_footnote("On y", loc.body(columns="y", rows=[2]))
         .tab_footnote("On x", loc.body(columns="x", rows=[0]))
         .tab_footnote("On a", loc.stub(rows=[0]))
         .tab_footnote("On Sp", loc.spanner_labels(ids=["Sp"]))
         .tab_footnote("On title", loc.title())
         .tab_footnote("On x", loc.body(columns="y", rows=[1]))
         .tab_footnote("General"))
    t = rr.as_rtftables(g)[0]
    assert t.rows == [["a^{3}", "^{4}\u00a01", "4"], ["b", "2", "^{4}\u00a05"],
                      ["c", "3", "^{5}\u00a06"]]
    assert t.titles == ["T^{1}", "S"]
    assert t.footnotes == ["General", "^{1} On title", "^{2} On Sp", "^{3} On a",
                           "^{4} On x", "^{5} On y"]
    assert _rtf([t]) == _golden("one_stub_marks")


def test_letter_marks_match_r():
    g = (gt.GT(MARKS_DF[["id", "x"]]).opt_footnote_marks("letters")
         .tab_footnote("First", loc.body(columns="x", rows=[1]))
         .tab_footnote("Second", loc.column_labels(columns="id")))
    pages = rr.as_rtftables(g)
    assert pages[0].footnotes == ["^{a} Second", "^{b} First"]
    assert _rtf(pages) == _golden("letter_marks")

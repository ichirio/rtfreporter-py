"""R tests/testthat/test-cov-rtftable.R, ported (P5d batch a).

A shared header for a table of several data frames, the console view of a
spanning row with an uncovered first column, and the summary() / print()
meta lines.  The two internal guards (.check_label_row_length() with no
column names, .normalize_col_header_rows() without ncol_df) are R-only.
"""

import re

import pandas as pd
import pytest

import rtfreporter as rr


def _df():
    return pd.DataFrame({"a": ["x", "y"], "b": [1, 2], "c": [3, 4]})


# R: "multi-df: a list of labels longer than the tables is one shared header"
def test_multi_df_label_list_is_one_shared_header():
    d = _df()
    t = rr.rtftable([d, d], col_header=["Item", "B", "C"])
    hl = t.col_header_list
    assert len(hl) == 2
    assert hl[0] == hl[1]
    assert [r.labels for r in hl[0]] == [["Item", "B", "C"]]


# R: "multi-df: a header list with a non-label element is refused"
def test_multi_df_header_list_with_a_non_label_element_is_refused():
    d = _df()
    with pytest.raises(ValueError, match="Multi-row col_header must contain only "
                                         "character vectors"):
        rr.rtftable([d, d], col_header=["Item", 1])


# R: "format() leaves the uncovered first column blank in a spanning row"
def test_format_leaves_uncovered_first_column_blank():
    t = rr.rtftable(_df(), col_header=[[rr.col_cell((1, 2), "Treat")],
                                       ["Item", "B", "C"]])
    out = t.format()
    span_line = [ln for ln in out if "Treat" in ln]
    assert len(span_line) == 1
    # column 1 ("Item", 4 wide) is padded out before the spanner label
    assert re.match(r"^ {4,}Treat$", span_line[0])
    assert any(re.match(r"^Item +B +C$", ln) for ln in out)


# R: "summary() lists fixed widths, markup and cell styles"
def test_summary_lists_fixed_widths_markup_and_cell_styles():
    t = rr.rtftable(_df(), column_widths_twips=[1000, 2000, 3000], markup="script",
                    cell_styles=[{"bold": True}, None])
    out = t.summary().splitlines()
    assert "  Widths:     fixed (1000, 2000, 3000 twips)" in out
    assert "  Markup:     script" in out
    assert "  Cell styles: set (2 rows)" in out
    assert out[0] == "<rtftable> 2 rows x 3 columns"


# R: "print() ends with the same meta lines for a one-row table"
def test_print_meta_lines_for_a_one_row_table(capsys):
    t = rr.rtftable(pd.DataFrame({"a": ["été"], "b": [1]}),
                    column_widths_twips=[1440, 1440])
    print(t)
    out = capsys.readouterr().out.splitlines()
    assert "<rtftable> 1 row x 2 columns" in out
    assert "  Widths:     fixed (1440, 1440 twips)" in out
    assert not any("Cell styles" in ln for ln in out)

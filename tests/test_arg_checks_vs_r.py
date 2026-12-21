"""The R package's argument checks, with R's messages
(``data-raw/xcheck/arg_checks_r.R`` writes ``tests/xcheck_golden/arg_checks.json``).

Each case is one call with one bad argument.  A case R accepts (``null`` in
the JSON) must run.  Where the message names a column position it is 0-based
here (``POS0``), as every position in the port is.
"""

import json
import re
import tempfile
from pathlib import Path

import pytest

import rtfreporter as rr

R = json.loads((Path(__file__).parent / "xcheck_golden" / "arg_checks.json")
               .read_text(encoding="utf-8"))

df = {"g": ["a", "a", "b"], "x": ["1", "2", "3"]}


def _tb():
    return rr.rtftable(df)


def _doc_with(**kw):
    return rr.rtf_document().rtf_tables(_tb(), **kw).generate_rtfreport()


CASES = {
    "max_rows_negative": lambda: rr.as_rtftables(df, max_rows=-1),
    "max_rows_logical": lambda: rr.as_rtftables(df, max_rows=True),
    "max_rows_fraction": lambda: rr.as_rtftables(df, max_rows=1.5),
    "min_group_rows_neg": lambda: rr.as_rtftables(df, max_rows=2, group_col="g",
                                                  min_group_rows=-1),
    "cont_label_na": lambda: rr.as_rtftables(df, cont_label=float("nan")),
    "cont_label_null": lambda: rr.as_rtftables(df, cont_label=None),
    "blank_row_first_str": lambda: rr.as_rtftables(df, blank_row_first="yes"),
    "blank_row_end_str": lambda: rr.as_rtftables(df, blank_row_end="yes"),
    "count_blank_rows_str": lambda: rr.as_rtftables(df, count_blank_rows="yes"),
    "group_col_logical": lambda: rr.as_rtftables(df, group_col=True),
    "group_col_fraction": lambda: rr.as_rtftables(df, group_col=0.5),
    "group_by_bogus": lambda: rr.as_rtftables(df, group_col="g", group_by="bogus"),
    "na_null": lambda: rr.as_rtftables(df, na=None),
    "read_meta_typo": lambda: rr.as_rtftables(df, read_meta="lables"),
    "split_rows_missing": lambda: rr.as_rtftables(df, split="rows", max_rows=2),
    "split_rows_fraction": lambda: rr.as_rtftables(df, split="rows", split_rows=1.5),
    "row_height_exact_na": lambda: rr.rtftable(df, row_height_exact=None),
    "row_height_exact_num": lambda: rr.rtftable(df, row_height_exact=2),
    "table_width_negative": lambda: rr.rtftable(df, table_width_twips=-1),
    "row_height_fraction": lambda: rr.rtftable(df, row_height_twips=1.5),
    "header_row_height_neg": lambda: rr.rtftable(df, header_row_height_twips=-1),
    "blank_row_height_neg": lambda: rr.rtftable(df, blank_row_height_twips=-1),
    "cell_padding_neg": lambda: rr.rtftable(df, cell_padding_left_twips=-1),
    "font_size_zero": lambda: rr.rtftable(df, font_size_half_points=0),
    "col_header_align_bad": lambda: rr.rtftable(df, col_header_align="middle"),
    "blank_row_normalize_bad": lambda: rr.rtftable(df, blank_row_normalize="foo"),
    "read_attributes_str": lambda: rr.rtftable(df, read_attributes="x"),
    "stub_indent_fraction": lambda: rr.stub_cols(df, ["g", "x"], indent=1.5),
    "stub_spec_indent_fraction": lambda: rr.stub_spec(["g", "x"], indent=1.5),
    "by_change_group_by_bad": lambda: rr.blank_rows_by_change("g", group_by="bogus"),
    "by_rule_where_bad": lambda: rr.blank_rows_by_rule(col="x", pattern="1",
                                                       where="nowhere"),
    "by_rule_pattern_vec": lambda: rr.blank_rows_by_rule(col="x", pattern=["1", "2"]),
    "by_rule_col_vec": lambda: rr.blank_rows_by_rule(col=["x", "g"], pattern="1"),
    "font_table_empty": lambda: rr.rtf_document(font_table=[]),
    "color_table_string": lambda: rr.rtf_document(color_table="#FF0000"),
    "page_margin_zero": lambda: rr.rtf_page(margin_left_in=0),
    "page_margin_negative": lambda: rr.rtf_page(margin_top_in=-1),
    "page_width_inf": lambda: rr.rtf_page(width_in=float("inf")),
    "paper_size_vector": lambda: rr.rtf_page(paper_size=["A4", "Letter"]),
    "header_width_fraction": lambda: rr.rtf_header(["A"], width=1.5),
    "header_width_inf": lambda: rr.rtf_header(["A"], width=float("inf")),
    "header_width_twips_neg": lambda: rr.rtf_header(["A"], width_twips=-1),
    "footer_row_height_frac": lambda: rr.rtf_footer(["A"], row_height_twips=1.5),
    "footer_padding_neg": lambda: rr.rtf_footer(["A"], cell_padding_left_twips=-1),
    "style_title_width_frac": lambda: rr.rtf_style(title_width=1.5),
    "style_footnote_width_frac": lambda: rr.rtf_style(footnote_width=1.5),
    "table_style_row_height_neg": lambda: rr.rtf_table_style(row_height_twips=-1),
    "table_style_padding_frac": lambda: rr.rtf_table_style(cell_padding_top_twips=1.5),
    "assemble_recursive_str": lambda: rr.assemble_folder(tempfile.gettempdir(),
                                                         recursive="yes"),
    "value_paren_nbsp_null": lambda: rr.fmt_value_paren("1 (2.0)", nbsp=None),
    "col_cell_reversed": lambda: rr.col_cell((1, 0), "A"),
    "col_cell_zero": lambda: rr.col_cell(-1, "A"),
    "col_cell_three": lambda: rr.col_cell((0, 1, 2), "A"),
    "col_cell_na": lambda: rr.col_cell(None, "A"),
    "col_header_ragged": lambda: rr.rtf_col_header(["a", "b"], ["a", "b", "c"]),
    "style_body_color_name": lambda: rr.style_body(_tb(), color="red"),
    "paginate_cols_logical": lambda: rr.paginate_cols(_tb(), at=True),
    "paginate_cols_fraction": lambda: rr.paginate_cols(_tb(), at=1.5),
    "listing_spec_named": lambda: rr.listing_spec({"a": rr.listing_col("x")}),
}

# R's message in Python's terms: positions 0-based, and NULL / TRUE / FALSE
# written None / True / False -- except in the style verbs, whose messages
# are R's own words (as in tests/test_parity_p1_vs_r.py)
_POS = [(r"\(1\.\.2\)", "(0..1)"), (">= 1", ">= 0")]
_LIT = [("NULL", "None"), ("data.frame", "data frame"), (r'list\(list\(name = "Arial"\)\)', '[{"name": "Arial"}]'), ("TRUE or FALSE", "True or False"), (r"not TRUE\.", "not True.")]


def _py_messages(msg):
    for a, b in _POS:
        msg = re.sub(a, b, msg)
    lit = msg
    for a, b in _LIT:
        lit = re.sub(a, b, lit)
    return {msg, lit}


@pytest.mark.parametrize("case", sorted(CASES))
def test_arg_check_matches_r(case, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    want = R[case]
    if want is None:
        CASES[case]()
        return
    with pytest.raises((ValueError, TypeError)) as e:
        CASES[case]()
    got = str(e.value)
    if want.startswith("'arg' should be one of"):
        # match_arg names the argument where R's match.arg() writes 'arg'
        got, want = got.split(" ", 1)[1].rstrip("."), want.split(" ", 1)[1]
    assert got in _py_messages(want)


def test_listing_spec_named_list_takes_the_values():
    spec = rr.listing_spec({"a": rr.listing_col("x", label="X")})
    assert [c.vars for c in spec.cols] == [["x"]]

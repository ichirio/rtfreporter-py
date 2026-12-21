"""The P1 parity fixes, compared byte for byte with the R package
(``data-raw/xcheck/parity_p1_r.R`` writes ``tests/xcheck_golden/parity_p1/``):
``align_count_pct`` names / functions / lists, number and logical cells as
R's ``as.character()``, the ``fmt_*`` helpers on Series / arrays / ``pd.NA``,
``style_cols()`` (``header_color``, positional arguments, page lists) and
``style_zone()`` on page lists, shortened choice values, ``sort_desc=True``
with the missing keys last, and ``rtftable(border=)`` with a table style or a
dict of zones."""

import json
import re
from pathlib import Path

import pytest

import rtfreporter as rr

np = pytest.importorskip("numpy")
pd = pytest.importorskip("pandas")

GOLDEN = Path(__file__).parent / "xcheck_golden" / "parity_p1"
VALUES = json.loads((GOLDEN / "values.json").read_text(encoding="utf-8"))

AE = {
    "Term": ["Any event", "Headache", "Nausea", "Fatigue"],
    "Placebo": ["12 (40.0)", "3 (10.0)", "0", "10 (33.3)"],
    "Drug": ["25 (83.3)", "9 (30.0)", "1 (3.3)", "0"],
}
GRP = {
    "SOC": ["Cardiac"] * 3 + ["Gastro"] * 3,
    "PT": ["AF", "Brady", "Tachy", "Nausea", "Vomiting", "Diarrhoea"],
    "N": ["3", "1", "2", "8", "4", "2"],
}


def _rtf(content):
    if not isinstance(content, list):
        content = [content]
    return rr.rtf_tables(rr.rtf_document(), content).generate_rtfreport()


def _golden(name):
    return (GOLDEN / f"{name}.rtf").read_text(encoding="ascii").replace("\r\n", "\n")


# -- 1. align_count_pct -------------------------------------------------------

@pytest.mark.parametrize("case, value", [
    ("acp_true", True),
    ("acp_count_paren", "count_paren"),
    ("acp_fmt_count_paren", "fmt_count_paren"),
    ("acp_count_paren_bare", "count_paren_bare"),
    ("acp_value_paren", "value_paren"),
    ("acp_right_align", "right_align"),
    ("acp_count_pct", "count_pct"),
    ("acp_function", rr.fmt_count_paren),
    ("acp_list", [None, "count_paren", "right_align"]),
])
def test_align_count_pct_matches_r(case, value):
    assert _rtf(rr.as_rtftables(AE, align_count_pct=value)) == _golden(case)


def test_align_count_pct_errors_match_r():
    with pytest.raises(ValueError) as e:
        rr.as_rtftables(AE, align_count_pct="bogus")
    assert str(e.value) == VALUES["err_acp_bad"]
    with pytest.raises(TypeError) as e:
        rr.as_rtftables(AE, align_count_pct=1)
    assert str(e.value) == VALUES["err_acp_type"]


# -- 2. number and logical cells ---------------------------------------------

def _num_frame():
    return pd.DataFrame({
        "Label": ["a", "b", "c", "d"],
        "Dbl": [1.0, 2.5, 100000.0, 1 / 3],
        "Small": [1e-04, 0.25, -2.0, float("inf")],
        "Big": [123456.0, 1e15, 100000.1, float("nan")],
        "Lgl": pd.array([True, False, None, True], dtype="boolean"),
        "Int": pd.array([1, 100000, None, -3], dtype="Int64"),
    })


def test_number_and_logical_cells_rtftable_match_r():
    assert _rtf(rr.rtftable(_num_frame())) == _golden("cells_rtftable")


def test_number_and_logical_cells_as_rtftables_match_r():
    assert _rtf(rr.as_rtftables(_num_frame())) == _golden("cells_as_rtftables")


# -- 3. the fmt_* helpers on vectors -----------------------------------------

def test_fmt_helpers_on_series_and_arrays_match_r():
    s = pd.Series(["3 (5.0)", "12 (50.0)", pd.NA, "12​(50.0)"], dtype="object")
    assert rr.fmt_count_paren(s) == VALUES["count_paren"]
    assert rr.fmt_count_paren(np.array(["3 (5.0)", "12", None], dtype=object),
                              bare=True) == VALUES["count_paren_bare"]
    assert rr.fmt_right_align(pd.Series([3.0, 12.0, np.nan])) == VALUES["right_align_num"]
    assert rr.fmt_value_paren(pd.Series(["5.1 (1.2)", "10.25 (0.3)", None])) == \
        VALUES["value_paren"]
    assert rr.fmt_count_pct(pd.Series([1, 10, None], dtype="Int64"),
                            np.array([0.1, 0.5, 0.2])) == VALUES["count_pct"]
    out = rr.round_num(pd.Series([0.5, 1.5, 2.5, None], dtype="Float64"))
    assert [None if v is pd.NA else v for v in out] == VALUES["round_num"]


# -- 4. style_cols / style_zone ----------------------------------------------

def _t4():
    return rr.rtftable(AE, col_header=[["", "Treatment", "Treatment"],
                                       ["Term", "Placebo", "Drug"]])


def test_style_cols_header_color_matches_r():
    t = rr.style_cols(_t4(), cols=["Placebo", "Drug"], header_color="#C00000",
                      header_bold=True, color="#1F4E79")
    assert _rtf(t) == _golden("style_cols_header_color")


def test_style_cols_header_color_on_a_promoted_cell_matches_r():
    t = rr.style_header(_t4(), row=1, cols="Drug", border=rr.rtf_border(bottom="double"))
    t = rr.style_cols(t, cols="Drug", header_color="#C00000")
    assert _rtf(t) == _golden("style_cols_header_color_promoted")


def test_style_cols_positional_matches_r():
    assert _rtf(rr.style_cols(_t4(), "Drug", "right", True)) == \
        _golden("style_cols_positional")


def test_style_cols_and_style_zone_on_pages_match_r():
    pages = rr.as_rtftables(AE, split="rows", split_rows=[1])
    assert _rtf(rr.style_cols(pages, cols="Drug", header_color="#7F7F7F", italic=True)) == \
        _golden("style_cols_pages")
    assert _rtf(rr.style_zone(pages, last_row=rr.rtf_border(bottom="double"))) == \
        _golden("style_zone_pages")


def test_style_verb_errors_match_r():
    with pytest.raises(ValueError) as e:
        rr.style_cols(rr.rtftable(AE), color="red")
    assert str(e.value) == VALUES["err_style_cols_color"]
    with pytest.raises(ValueError) as e:
        rr.style_cols(rr.rtftable(AE), bold="yes")
    assert str(e.value) == VALUES["err_style_cols_flag"]
    with pytest.raises(TypeError) as e:
        rr.style_zone([rr.rtftable(AE), "x"], body=rr.rtf_border(bottom=True))
    assert str(e.value).replace("'str'", "'character'") == VALUES["err_style_zone_list"]


# -- 5. shortened choice values ----------------------------------------------

def test_shortened_choices_in_tables_match_r():
    pages = rr.as_rtftables(GRP, split="group_s", group_col="SOC", max_rows=4,
                            group_by="val", blank_rows="between_groups")
    assert _rtf(pages) == _golden("prefix_split_group_by")
    assert _rtf(rr.as_rtftables(GRP, stub=rr.stub_spec(["SOC", "PT"], layout="col"))) == \
        _golden("prefix_stub_layout")
    t = rr.rtftable(GRP, blank_rows=rr.blank_rows_by_rule("PT", "^V", where="aft"))
    t = rr.add_header_row(t, ["", "Term", "n"], position="bot")
    assert _rtf(t) == _golden("prefix_rule_position")
    t = rr.rtftable(GRP, border=rr.rtf_border(bottom=rr.rtf_border_line("dou")))
    assert _rtf(t) == _golden("prefix_border_line")


def test_shortened_choices_in_formatters_match_r():
    assert rr.fmt_count_pct([1, 10], [10, 50], pct_unit="perc") == VALUES["count_pct_perc"]
    assert rr.fmt_signif([0.000123, 12.3456], digits=2, small="fix") == VALUES["signif_fix"]


def _r_arg(msg):
    """R's match.arg() says 'arg'; the port names the argument."""
    return re.sub(r"^`\w+`", "'arg'", msg).rstrip(".")


def test_bad_or_ambiguous_choice_errors_match_r():
    for key, kw in [("err_split", {"split": "g"}), ("err_split_bad", {"split": "zz"}),
                    ("err_group_by_bad", {"group_by": "zz"})]:
        with pytest.raises(ValueError) as e:
            rr.as_rtftables(AE, **kw)
        assert _r_arg(str(e.value)) == VALUES[key]


# -- 6. sort_desc -------------------------------------------------------------

SRT = {"K": ["c", None, "a", "c", None, "b"], "K2": [2, 1, 3, 1, 2, None],
       "V": ["1", "2", "3", "4", "5", "6"]}


def test_sort_desc_true_puts_missing_last_as_r():
    assert _rtf(rr.as_rtftables(SRT, sort_by="K", sort_desc=True)) == _golden("sort_desc_true")


def test_sort_desc_per_key_matches_r():
    pages = rr.as_rtftables(SRT, sort_by=["K", "K2"], sort_desc=[False, True])
    assert _rtf(pages) == _golden("sort_desc_two_keys")


def test_sort_desc_length_error_matches_r():
    with pytest.raises(ValueError) as e:
        rr.as_rtftables(AE, sort_by="Term", sort_desc=[True, False])
    assert str(e.value) == VALUES["err_sort_desc"]


# -- 7. rtftable(border=) -----------------------------------------------------

def test_border_table_style_matches_r():
    st = rr.rtf_table_style(border_header=rr.rtf_border(top="double", bottom=True),
                            border_last_row=rr.rtf_border(bottom=True))
    assert _rtf(rr.rtftable(AE, border=st)) == _golden("border_table_style")


def test_border_plain_dict_of_zones_matches_r():
    b = {"header": {"top": "double", "bottom": "single", "width": 20},
         "body": {"bottom": "dash"},
         "last_row": {"bottom": "thick", "width": 30}}
    assert _rtf(rr.rtftable(AE, border=b)) == _golden("border_plain_list")

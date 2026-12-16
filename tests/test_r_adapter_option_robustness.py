"""Port of R tests/testthat/test-adapter-option-robustness.R, its gt cases
(the gtsummary, rtables/tern, flextable and huxtable cases have no Python
counterpart).  The same layouts are built with great_tables.  R's random
analysis data set is replaced by a small fixed one: the tests check that a
layout reads, not its values.

Not ported: R's ``tab_row_group()`` case (great_tables has no
``tab_row_group()``) and "several group columns give one group row per
combination" (great_tables' ``GT(groupname_col=)`` takes one column)."""

import pytest

import rtfreporter as rr

pd = pytest.importorskip("pandas")
gt = pytest.importorskip("great_tables")
from great_tables import html, md  # noqa: E402

DF = pd.DataFrame({"USUBJID": ["S001", "S002", "S003", "S004"],
                   "ARM": ["A", "B", "A", "B"], "SEX": ["M", "F", "F", "M"],
                   "AGE": [50, 61, 47, 58]})


def _nested():
    return (gt.GT(pd.DataFrame({"a": [1], "b1": [2], "b2": [3]}))
            .tab_spanner("S", ["b1", "b2"]).tab_spanner("TOP", ["a", "b1", "b2"]))


# R: "gt: a range of option-driven layouts read without error"
@pytest.mark.parametrize("make", [
    lambda: gt.GT(DF, rowname_col="SEX", groupname_col="ARM"),
    lambda: gt.GT(DF, rowname_col="SEX", groupname_col="ARM")
    .tab_options(row_group_as_column=True),
    lambda: gt.GT(DF[["AGE"]]).grand_summary_rows(fns={"Mean": lambda d: d.mean()}),
    lambda: gt.GT(pd.DataFrame({"a": [1, 2, 3], "lo": [4, 5, 6], "hi": [7, 8, 9]}))
    .cols_merge_range(col_begin="lo", col_end="hi"),
    _nested,
    lambda: gt.GT(pd.DataFrame({"a": [1.0, None]})).sub_missing(columns="a"),
    lambda: gt.GT(pd.DataFrame({"a": pd.Series([], dtype=str),
                                "b": pd.Series([], dtype=float)})),
    lambda: gt.GT(pd.DataFrame({"only": ["a", "b"]})),
    lambda: gt.GT(pd.DataFrame({"a": ["**x**", "_y_"]})).fmt_markdown("a"),
], ids=["groupname_col", "row_group_as_column", "grand_summary_rows",
        "cols_merge_range", "nested_spanners", "sub_missing", "zero_row",
        "single_column", "markdown"])
def test_option_driven_layouts_read(make):
    t = rr.as_rtftable(make(), read_meta=True)
    assert isinstance(t, rr.RtfTable)
    assert len(t.column_names) >= 1


# R: "gt: nested spanners become a stacked multi-row col_header"
def test_nested_spanners_stack_the_col_header():
    t = rr.as_rtftable(_nested())
    assert len(t.col_header) >= 2


# R: "gt: a table with no column stops with a clear message (#193)"
def test_a_table_with_no_column_stops():
    with pytest.raises(ValueError, match="no column to read"):
        rr.as_rtftable(gt.GT(pd.DataFrame()))


# R: "gt: an html() label is read as its text, <br> a line break (#193)"
def test_html_and_md_labels_are_read_as_text():
    g = gt.GT(pd.DataFrame({"a": [1], "b": [2], "c": [3]})).cols_label(
        a=html("W<sub>t</sub>"), b=html("A<br>B"), c=md("**Age**"))
    t = rr.as_rtftable(g, read_meta=True)
    assert t.col_header[-1].labels == ["Wt", "A\nB", "Age"]

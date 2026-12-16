"""Port of R tests/testthat/test-cont-label-factor.R (#352): the group-aware
splits write " (Cont.)" into a factor group column (a pandas category / a
polars Enum here), and ``sort_by`` still orders such a column by its levels.
The pages are compared with R's (data-raw/xcheck/p5b4_r.R)."""

import pytest

import rtfreporter as rr
from helpers import p5_json

pd = pytest.importorskip("pandas")

N = "cont_label_factor"
R = p5_json(N, "pages")


def _fd(levels=("A", "B")):
    return pd.DataFrame({
        "grp": pd.Categorical(["A"] * 5 + ["B"] * 5, categories=list(levels)),
        "lbl": [f"row{i}" for i in range(1, 11)],
        "n": [str(i) for i in range(1, 11)],
    })


def _rows(pages):
    return [[["" if v is None else str(v) for v in r] for r in p.rows] for p in pages]


# R: "a factor group_col carries the (Cont.) label under group_force"
def test_a_factor_group_col_carries_the_cont_label_under_group_force():
    p = rr.as_rtftables(_fd(), split="group_force", max_rows=4, group_col=0, group_by="value")
    assert _rows(p) == R["group_force"]
    assert p[1].rows[0][0] == "A (Cont.)"


# R: "group_safe reaches the same path when one group overflows"
def test_group_safe_reaches_the_same_path():
    p = rr.as_rtftables(_fd(), split="group_safe", max_rows=4, group_col=0, group_by="value")
    assert _rows(p) == R["group_safe"]


# R: "a tibble with a factor group_col no longer errors" (a polars Enum here)
def test_a_polars_enum_group_col():
    pl = pytest.importorskip("polars")
    df = pl.DataFrame({
        "grp": pl.Series(["A"] * 5 + ["B"] * 5, dtype=pl.Enum(["A", "B"])),
        "lbl": [f"row{i}" for i in range(1, 11)],
        "n": [str(i) for i in range(1, 11)],
    })
    p = rr.as_rtftables(df, split="group_force", max_rows=4, group_col=0, group_by="value")
    assert p[1].rows[0][0] == "A (Cont.)"


# R: "sort_by still orders a factor group_col by its levels"
def test_sort_by_orders_a_factor_by_its_levels():
    p = rr.as_rtftables(_fd(levels=("B", "A")), split="group_force", max_rows=4,
                        group_col=0, group_by="value", sort_by=0)
    assert _rows(p) == R["sort_levels"]
    assert [p[0].rows[0][0], p[1].rows[0][0], p[2].rows[0][0]] == ["B", "B (Cont.)", "A"]


# R: "add_cont_label() accepts a factor label column"
def test_add_cont_label_accepts_a_factor_label_column():
    out = rr.add_cont_label(_fd().iloc[0:2], label="A")
    assert out.rows[0][0] == "A (Cont.)"
    assert len(out.rows) == 3
    assert all(isinstance(r[0], str) for r in out.rows)

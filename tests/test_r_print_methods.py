"""Port of R tests/testthat/test-print-methods.R: what print(), format()
and summary() show for a table and a figure.  The text is compared line for
line with R's (data-raw/xcheck/p5_r.R).  Two differences are R's documented
ones (docs/r-differences.md): ``Row title:`` gives the 0-based column, and
the text carries no trailing empty line.  R's ``.resolve_meta_tokens()`` and
``print.rtfreport`` print internals, not ported."""

import re

import pytest

import rtfreporter as rr
from helpers import p5_dir, p5_json

N = "print_methods"
R = p5_json(N, "print")
DF = {"Characteristic": ["Age (years)", "  Mean (SD)", "Sex", "  Female"],
      "A": ["", "75.1 (8.2)", "", "53 (54%)"],
      "B": ["", "74.4 (7.9)", "", "48 (49%)"]}


def _r(key):
    v = R[key]
    v = v if isinstance(v, list) else [v]
    while v and v[-1] == "":
        v = v[:-1]
    return [re.sub(r"Row title:  col (\d+)", lambda m: f"Row title:  col {int(m[1]) - 1}", x)
            for x in v]


def _demo():
    return rr.as_rtftable(DF, col_header=["Characteristic", "Drug A\nN = 98", "Placebo\nN = 98"],
                          col_rel_width=[50, 25, 25])


def test_print_renders_the_body_and_the_metadata_block():
    out = str(_demo())
    assert out.split("\n") == _r("demo_print")
    assert "<rtftable> 4 rows x 3 columns" in out
    assert re.search(r"Widths:.*relative 50:25:25", out)


def test_format_draws_rules_where_borders_are_set():
    out = _demo().format()
    assert out == _r("demo_format")
    assert sum(bool(re.fullmatch("[─═━-]+", x)) for x in out) >= 2


def test_spanning_header_centred_with_an_underline():
    tbl = rr.rtftable({"g": ["A", "B"], "n1": ["1", "2"], "n2": ["3", "4"]},
                      col_header=[[rr.col_cell(0, ""), rr.col_cell((1, 2), "Treated")],
                                  ["Group", "x", "y"]],
                      border=rr.TableBorder(spanning=rr.rtf_border(bottom=rr.rtf_border_line())))
    out = tbl.format()
    assert out == _r("spanning")
    assert "Group" not in next(x for x in out if "Treated" in x)


def test_right_aligned_column():
    tbl = rr.rtftable({"k": ["a", "b"], "v": ["1", "1000"]}, col_header=["k", "v"],
                      col_spec=[{"col": 1, "align": "right"}])
    assert tbl.format() == _r("right")


def test_ascii_fallback():
    saved = rr.rtfreporter_options()
    try:
        rr.rtfreporter_options(print_ascii=True)
        out = _demo().format()
    finally:
        rr.rtfreporter_options(**saved)
    assert out == _r("ascii")
    assert not any(re.search("[─═]", x) for x in out)


def test_long_body_truncated_with_a_more_rows_note():
    tbl = rr.rtftable({"k": [str(i) for i in range(1, 21)], "v": [str(i) for i in range(1, 21)]},
                      col_header=["k", "v"])
    out = tbl.format(n=5)
    assert out == _r("more")
    assert any("15 more rows" in x for x in out)


@pytest.mark.xfail(strict=True, reason="R's multi-DF rtftable (a list of data frames) is "
                   "not in Python yet: an open (a) gap")
def test_only_the_first_table_of_a_multi_table_rtftable():
    tbl = rr.rtftable([{"x": ["p", "q"], "y": ["1", "2"]}, {"x": ["r", "s"], "y": ["3", "4"]}],
                      col_header=["x", "y"])
    assert str(tbl).split("\n") == _r("multi")


def test_summary_is_the_metadata_block_alone():
    out = _demo().summary()
    assert out.split("\n") == _r("demo_summary")
    assert "75.1 (8.2)" not in out


def test_format_n_inf_shows_every_row():
    tbl = rr.rtftable({"Visit": [f"V {i}" for i in range(1, 16)], "a": list(range(1, 16))})
    r = _r("all")
    assert tbl.format(n=float("inf")) == r[:r.index("")]
    assert not any("more row" in x for x in tbl.format(n=float("inf")))


def test_spanning_label_stacks_its_lines():
    tbl = rr.rtftable({"Visit": ["V1"], "a": [1], "b": [2], "c": [3], "e": [4]},
                      col_header=rr.rtf_col_header(
                          [rr.col_cell(0, ""), rr.col_cell((1, 2), "Placebo\n(N=86)"),
                           rr.col_cell((3, 4), "Drug X\n(N=90)")],
                          ["Visit", "Value", "Change", "Value", "Change"]))
    assert str(tbl).split("\n") == _r("stack")


@pytest.mark.parametrize("key,kw", [
    ("plot", {"width_twips": 9000}),
    ("plot_native", {}),
    ("plot_h", {"height_twips": 1440, "align": "left"}),
])
def test_print_rtfplot(key, kw):
    fig = rr.rtfplot(str(p5_dir(N) / "demo.png"), **kw)
    assert str(fig).split("\n") == _r(key)
    assert repr(fig) == str(fig)

"""Port of R tests/testthat/test-paginate-names.R: split="by_value" names
each page by its group.  R keeps the names on the page list (a forced split
of one group is "Wk1...1", "Wk1...2"); a Python list has no names, so each
page carries the base name on ``.name`` (R ``.page_name_base()``).  Output is
compared byte for byte with R (data-raw/xcheck/p5_r.R)."""

from helpers import p5_golden, p5_json, p5_out

import rtfreporter as rr

N = "paginate_names"
R = p5_json(N, "names")
D1 = {"visit": ["Wk1", "Wk1", "Wk2", "Wk2", "Wk2", "Wk4"], "val": [10, 11, 20, 22, 21, 30]}
D3 = {"visit": ["Wk1"] * 8, "val": list(range(1, 9))}


def test_group_col_one_page_per_value_named_by_it():
    pages = rr.as_rtftables(D1, split="by_value", group_col="visit")
    assert [p.name for p in pages] == R["group_col"]
    assert [p.nrows for p in pages] == R["group_rows"]
    assert p5_out(pages) == p5_golden(N, "group_col")


def test_indent_detection_names_pages_by_the_group_label():
    d = {"label": ["Demographics", "  Age", "  Sex", "Vital signs", "  Systolic",
                   "Lab values", "  Hb", "  Plt"], "v": list(range(1, 9))}
    assert [p.name for p in rr.as_rtftables(d, split="by_value")] == R["indent"]


def test_forced_split_keeps_the_name_on_every_page():
    pages = rr.as_rtftables(D3, split="by_value", group_col="visit", max_rows=3)
    assert [p.name for p in pages] == R["forced_base"]
    assert [p.nrows for p in pages] == R["forced_rows"]
    assert p5_out(pages) == p5_golden(N, "forced")


def test_page_name_is_on_the_page():
    pages = rr.as_rtftables({"visit": ["A", "A", "B"], "v": [1, 2, 3]},
                            split="by_value", group_col="visit")
    assert [p.name for p in pages] == ["A", "B"]

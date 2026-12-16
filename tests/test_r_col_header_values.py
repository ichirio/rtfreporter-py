"""Port of R tests/testthat/test-col-header-values.R (#449):
set_col_header(values=) fills each page's {tokens} from a keyed table, and
header_map() shows the result -- the cases tests/test_header_vs_r.py did not
have.  The expected values are R's (its test states them)."""

import rtfreporter as rr

ARMS, DAYS = ["Placebo", "Drug X"], ["Day 1", "Day 2"]
VALS = {"group": ["Per 1", "Per 2"], "n_pbo": [120, 118], "n_trt": [115, 112]}


def _pages():
    """R's .vt_pages(): two periods (the split) of two page_by pages each."""
    cols = {"period": [], "page": [], "row_grp1": [], "label": []}
    for a in ARMS:
        for v in DAYS:
            cols[f"{a}____{v}"] = []
    for per in ["Per 1", "Per 2"]:
        for pg in ["1", "2"]:
            for lab in ["Mild", "Severe"]:
                for k, x in (("period", per), ("page", pg), ("row_grp1", "SOC"), ("label", lab)):
                    cols[k].append(x)
                for a in ARMS:
                    for v in DAYS:
                        cols[f"{a}____{v}"].append("1")
    return rr.as_rtftables(cols, split="by_value", group_col="period", page_by="page",
                           drop_cols=["page", "period"],
                           stub=rr.stub_spec(["row_grp1", "label"], label="Sev"))


def _hdr(pbo="Placebo\n(N={n_pbo})", trt="Drug X\n(N={n_trt})"):
    return rr.rtf_col_header(
        [rr.col_cell(0, ""), rr.col_cell((1, 2), pbo), rr.col_cell((3, 4), trt)],
        ["Sev", "Day 1", "Day 2", "Day 1", "Day 2"])


def _span(page, k=2):
    """R's .span(): the k-th header cell of the top row, counting the
    labelled ones from 2."""
    return [c for c in page.col_header[0].spans if c.label][k - 2].label


# R: "pages of one group share its row"
def test_pages_of_one_group_share_its_row():
    pg = rr.set_col_header(_pages(), _hdr(), values=VALS)
    assert _span(pg[0]) == _span(pg[1]) == "Placebo\n(N=120)"


# R: "the keys survive drop_cols and the column split"
def test_the_keys_survive_drop_cols_and_the_column_split():
    pg = rr.paginate_cols(rr.set_col_header(_pages(), _hdr(), values=VALS),
                          cut_by="____", keep=0, fit=False)
    labs = [_span(p) for p in pg]
    assert labs == ["Placebo\n(N=120)", "Placebo\n(N=120)", "Drug X\n(N=115)",
                    "Drug X\n(N=115)", "Placebo\n(N=118)", "Placebo\n(N=118)",
                    "Drug X\n(N=112)", "Drug X\n(N=112)"]


# R: "by = \"name\" matches the unique page name" -- a Python page list has no
# names, so by="name" matches each page's own .name, the base name its
# group gives it (docs/r-differences.md): the pages of one group share a row
def test_by_name_matches_the_page_name():
    x = _pages()
    assert [p.name for p in x] == ["Per 1", "Per 1", "Per 2", "Per 2"]
    vals = {"name": ["Per 1", "Per 2"], "n_pbo": [1, 4], "n_trt": [5, 8]}
    pg = rr.set_col_header(x, _hdr(), values=vals, by="name")
    assert _span(pg[3]) == "Placebo\n(N=4)"


# R: "a compound key matches on both axes"
def test_a_compound_key_matches_on_both_axes():
    # R's expand.grid(group = , rows = ) and its values
    vals = {"group": ["Per 1", "Per 2", "Per 1", "Per 2"], "rows": ["1", "1", "2", "2"],
            "n_pbo": [1, 2, 3, 4], "n_trt": [10, 20, 30, 40]}
    pg = rr.set_col_header(_pages(), _hdr(), values=vals, by=["group", "rows"])
    assert len(pg) == 4
    # R gives Placebo\n(N=1), (N=3), (N=2), (N=4)
    assert [_span(p) for p in pg] == ["Placebo\n(N=1)", "Placebo\n(N=3)",
                                      "Placebo\n(N=2)", "Placebo\n(N=4)"]


# R: "no `values` leaves the broadcast behaviour alone"
def test_no_values_puts_the_same_header_on_every_page():
    pg = rr.set_col_header(_pages(), _hdr("A", "B"))
    assert _span(pg[0]) == _span(pg[2]) == "A"


# R: "header_map() shows one row per header cell, with the keys"
def test_header_map_has_a_record_per_cell_with_the_keys():
    hm = rr.header_map(rr.set_col_header(_pages(), _hdr(), values=VALS))
    assert set(hm[0]) >= {"page", "name", "group", "rows", "row", "cell", "from", "to", "text"}
    spans = [r for r in hm if r["row"] == 0 and r["text"]]
    assert [r["text"] for r in spans if r["page"] == 0] == ["Placebo\n(N=120)", "Drug X\n(N=115)"]
    assert {r["group"] for r in spans if r["page"] == 2} == {"Per 2"}
    assert [r["from"] for r in spans if r["page"] == 0] == [1, 3]   # R: 2, 4


# R: "header_map() takes a single table and an empty header"
def test_header_map_of_a_single_table_and_of_no_header():
    df = {"a": ["1"], "b": ["2"]}
    assert len(rr.header_map(rr.set_col_header(rr.rtftable(df), ["A", "B"]))) == 2
    # a table given no col_header has no header cells to show
    assert len(rr.header_map(rr.rtftable(df))) == 0


# R: "header_map() takes a single table and an empty header" -- a header
# that was given counts even when it is the column names: R gives 2 cells
# and lists it in print()
def test_a_given_header_equal_to_the_column_names_is_a_header():
    t = rr.set_col_header(rr.rtftable({"a": ["1"], "b": ["2"]}), ["a", "b"])
    assert len(rr.header_map(t)) == 2
    assert "  Columns:    a | b" in repr(t).splitlines()

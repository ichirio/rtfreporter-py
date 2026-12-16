"""Port of R tests/testthat/test-paginate-page-by.R: ``as_rtftables(page_by=)``,
the outer page partition (#423), with a stub (#427), with paginate_cols()
and its axis order (#444), and a blank BY value (FR-IX415).  The rendered
cases are in tests/test_xcheck_vs_r.py (page_by_*); these are R's values.

R names a page list ``"Period 1...1"``, ``"Period 1...2"`` so it stays
addressable by name (#440); a Python list has no names, so each page carries
the heading itself on ``.name`` (R ``.page_name_base()``) and R's tests of
the ``...n`` tail are not ported.  R's ``rtf_paginate_meta`` page_group /
page_by are the page's ``.page_group`` / ``.page_by``."""

import pytest

import rtfreporter as rr


def _lab(periods=("Period 1", "Period 2"), params=("ALT", "Bilirubin", "Haemoglobin")):
    d = {"period": [], "Parameter": [], **{f"V{i}": [] for i in range(1, 5)}}
    for per in periods:
        for p in params:
            d["period"] += [per] * 4
            d["Parameter"] += [p, "  n", "  Mean (SD)", "  Median"]
            for i in range(1, 5):
                d[f"V{i}"] += ["", "80", "50.0 (2.10)", "49.5"]
    return d


def _names(pg):
    return [p.name for p in pg]


def _nrows(pg):
    return [p.nrows for p in pg]


def _first(pg):
    return [p.rows[0][0] for p in pg]


def _safe(**kw):
    return rr.as_rtftables(_lab(), page_by="period", split="group_safe", group_by="indent",
                           max_rows=8, drop_cols="period", **kw)


# R: "page_by gives one page per BY value, named by it"
def test_one_page_per_by_value():
    pg = rr.as_rtftables(_lab(), page_by="period", drop_cols="period")
    assert _names(pg) == ["Period 1", "Period 2"]
    assert _nrows(pg) == [12, 12]


# R: "the inner split runs INSIDE each partition, group protected"
def test_the_inner_split_runs_inside_each_partition():
    pg = _safe()
    assert _names(pg) == ["Period 1", "Period 1", "Period 2", "Period 2"]
    assert _nrows(pg) == [8, 4, 8, 4]
    assert _first(pg) == ["ALT", "Haemoglobin", "ALT", "Haemoglobin"]


# R: "by_value alone cuts inside the block -- what page_by is for"
def test_by_value_alone_cuts_inside_the_block():
    pg = rr.as_rtftables(_lab(), split="by_value", group_col="period", max_rows=8,
                         drop_cols="period")
    assert _nrows(pg) == [8, 5, 8, 5]
    assert _first(pg)[1] != "Haemoglobin"


# R: "page_by accepts several columns and names the page by the pair"
def test_page_by_several_columns():
    d = _lab(params=("ALT",))
    d["cohort"] = (["A"] * 2 + ["B"] * 2) * 2
    pg = rr.as_rtftables(d, page_by=["period", "cohort"], drop_cols=["period", "cohort"])
    assert _names(pg) == ["Period 1, A", "Period 1, B", "Period 2, A", "Period 2, B"]


# R: "a page GATHERS its rows, scattered or not, in the body's order"
def test_a_page_gathers_its_rows():
    d = _lab(periods=("Period 1",), params=("ALT",))
    p2 = _lab(periods=("Period 2",), params=("ALT",))
    d2 = {k: d[k] + p2[k] + d[k] for k in d}
    pg = rr.as_rtftables(d2, page_by="period", drop_cols="period")
    assert _names(pg) == ["Period 1", "Period 2"]
    assert _nrows(pg) == [8, 4]


# R: "a by_value group gathers its rows too"
def test_a_by_value_group_gathers_its_rows():
    d = {"period": ["P1", "P2", "P1", "P2"], "label": ["a", "b", "c", "d"], "n": [1, 2, 3, 4]}
    pg = rr.as_rtftables(d, split="by_value", group_col="period", drop_cols="period")
    assert _names(pg) == ["P1", "P2"]
    assert [r[0] for r in pg[0].rows] == ["a", "c"]
    assert [r[0] for r in pg[1].rows] == ["b", "d"]


# R: "an inner by_value is the OUTER axis, and names the pages alone"
def test_an_inner_by_value_is_the_outer_axis():
    pg = rr.as_rtftables(_lab(), page_by="period", split="by_value", group_by="indent",
                         drop_cols="period")
    assert _names(pg) == ["ALT", "ALT", "Bilirubin", "Bilirubin",
                          "Haemoglobin", "Haemoglobin"]
    assert pg[1].page_group == "ALT"
    assert pg[1].page_by == "Period 2"


# R: "page_by = NULL changes nothing: by_value still names from group_col"
def test_page_by_none_changes_nothing():
    pg = rr.as_rtftables(_lab(), split="by_value", group_col="period", drop_cols="period")
    assert _names(pg) == ["Period 1", "Period 2"]


# R: "group_col defaults to the first column outside page_by"
def test_group_col_defaults_to_the_first_column_outside_page_by():
    assert _first(_safe()) == ["ALT", "Haemoglobin", "ALT", "Haemoglobin"]


# R: "an explicit group_col still wins"
def test_an_explicit_group_col_still_wins():
    pg = rr.as_rtftables(_lab(), page_by="period", group_col="period", split="group_safe",
                         max_rows=8, drop_cols="period")
    assert len(pg) == 4


# R: "blank_rows positions count rows of the whole body, not of each partition" (#1028)
def test_blank_rows_count_rows_of_the_whole_body():
    pg = rr.as_rtftables(_lab(), page_by="period", blank_rows=[rr.AFTER_LAST],
                         drop_cols="period")
    assert not pg[0].blank_rows
    assert pg[-1].blank_rows == [pg[-1].nrows]
    pg = rr.as_rtftables(_lab(), page_by="period", blank_rows=[rr.BEFORE_FIRST],
                         drop_cols="period")
    assert pg[0].blank_rows == [0]
    assert all(not p.blank_rows for p in pg[1:])


def _blocks(pg):
    return [p.column_names[1] for p in pg]


# R: "page_by composes with paginate_cols() and order"
def test_page_by_composes_with_paginate_cols():
    rows = _safe()
    a = rr.paginate_cols(rows, at=3)
    assert len(a) == 8
    assert _blocks(a) == ["V1"] * 4 + ["V3"] * 4
    assert _names(a) == ["Period 1", "Period 1", "Period 2", "Period 2"] * 2
    d = rr.paginate_cols(rows, at=3, order="down")
    assert _blocks(d) == ["V1", "V3"] * 4
    assert _names(d) == ["Period 1"] * 4 + ["Period 2"] * 4


# R: "an unknown page_by column is an error"
def test_an_unknown_page_by_column_is_an_error():
    with pytest.raises(ValueError, match="^`page_by` column 'nope' not found in the table.$"):
        rr.as_rtftables(_lab(), page_by="nope")


def _ae(periods=("Period 1", "Period 2")):
    d = {"period": [], "soc": [], "pt": [], "n_A": []}
    for per in periods:
        for soc in ("CARDIAC", "GI"):
            d["period"] += [per] * 2
            d["soc"] += [soc] * 2
            d["pt"] += ["Palpitations", "Tachycardia"]
            d["n_A"] += ["5 (5.8)", "3 (3.5)"]
    return d


# R: "a stub label row does not start a page of its own" (#427)
def test_a_stub_label_row_does_not_start_a_page():
    pg = rr.as_rtftables(_ae(), page_by="period", stub=rr.stub_spec(["soc", "pt"]),
                         drop_cols="period")
    assert _names(pg) == ["Period 1", "Period 2"]
    assert _nrows(pg) == [6, 6]
    assert pg[0].rows[0][0] == "CARDIAC"


# R: "group_col is the OUTER level under split = by_value + a stub"
def test_group_col_is_the_outer_level_with_a_stub():
    d = {k: [] for k in ("period", "soc", "pt", "n_A", "cohort")}
    for per in ("P1", "P2"):
        for co in ("Cohort A", "Cohort B"):
            a = _ae(periods=(per,))
            for k in a:
                d[k] += a[k]
            d["cohort"] += [co] * len(a["period"])
    pg = rr.as_rtftables(d, page_by="period", split="by_value", group_col="cohort",
                         stub=rr.stub_spec(["soc", "pt"]), drop_cols=["period", "cohort"])
    assert _names(pg) == ["Cohort A", "Cohort A", "Cohort B", "Cohort B"]
    assert _nrows(pg) == [6] * 4


# R: "split = by_value + a stub is unchanged without page_by"
def test_by_value_and_a_stub_without_page_by():
    pg = rr.as_rtftables(_ae(), split="by_value", group_col="period",
                         stub=rr.stub_spec(["soc", "pt"]), drop_cols="period")
    assert _names(pg) == ["Period 1", "Period 2"]
    assert _nrows(pg) == [6, 6]


def _gpc():
    d = {k: [] for k in ("cohort", "period", "lab", "V1", "V2", "V3", "V4")}
    for g in ("G1", "G2"):
        for p in ("P1", "P2"):
            d["cohort"] += [g, g]
            d["period"] += [p, p]
            d["lab"] += ["n", "Mean"]
            for i in range(1, 5):
                d[f"V{i}"] += [str(i)] * 2
    return rr.as_rtftables(d, split="by_value", group_col="cohort", page_by="period",
                           drop_cols=["cohort", "period"])


def _seq(pg, sep="|"):
    return [f"{p.page_group or ''}{sep}{p.page_by or ''}/{p.column_names[1]}" for p in pg]


def _cut(order, sep=""):
    return _seq(rr.paginate_cols(_gpc(), at=3, keep=0, fit=False, order=order), sep)


# R: "the group is the outer axis and page_by the inner one"
def test_the_group_is_outer_and_page_by_inner():
    pg = _gpc()
    assert _names(pg) == ["G1", "G1", "G2", "G2"]
    assert (pg[1].page_group, pg[1].page_by) == ("G1", "P2")


# R: "across = group / column block / page_by"
def test_across_order():
    assert _cut("across", "|") == ["G1|P1/V1", "G1|P2/V1", "G1|P1/V3", "G1|P2/V3",
                                   "G2|P1/V1", "G2|P2/V1", "G2|P1/V3", "G2|P2/V3"]


# R: "down = group / page_by / column block"
def test_down_order():
    assert _cut("down", "|") == ["G1|P1/V1", "G1|P1/V3", "G1|P2/V1", "G1|P2/V3",
                                 "G2|P1/V1", "G2|P1/V3", "G2|P2/V1", "G2|P2/V3"]


# R: "a group is never broken up by the column split"
def test_a_group_is_never_broken_up():
    for po in ("across", "down"):
        names = _names(rr.paginate_cols(_gpc(), at=3, keep=0, fit=False, order=po))
        runs = [n for i, n in enumerate(names) if i == 0 or names[i - 1] != n]
        assert runs == ["G1", "G2"], po


# R: "a heading used once carries no tail"
def test_a_heading_used_once():
    assert _names(rr.as_rtftables(_lab(), page_by="period", drop_cols="period")) == \
        ["Period 1", "Period 2"]


# R: "the tail is not part of the heading auto_section prints"
def test_auto_section_prints_the_heading():
    doc = (rr.rtf_document()
           .rtf_section(header=rr.rtf_header([{"l": "S"}]))
           .rtf_tables(_safe(), auto_section=True))
    labels = [p["section"]["label"] for p in doc._pages if p.get("section")]
    assert labels == ["Period 1", "Period 2"]  # one per heading, not per page


# R: "auto_title prints the heading without the tail"
def test_auto_title_prints_the_heading():
    doc = rr.rtf_tables(rr.rtf_section(rr.rtf_document(), page=1), _safe(), auto_title=True)
    ttl = doc._pages[1]["title"]
    assert ttl[-1]["text"] == "Period 1"


# R: "the shorthands are the two usual axis orders" (#444)
def test_the_shorthands_are_axis_orders():
    assert _cut("across") == _cut(["group", "cols", "rows"])
    assert _cut("down") == _cut(["group", "rows", "cols"])


# R: "every axis order is expressible"
def test_every_axis_order_is_expressible():
    gcr = _cut(["group", "cols", "rows"])
    assert gcr == ["G1P1/V1", "G1P2/V1", "G1P1/V3", "G1P2/V3",
                   "G2P1/V1", "G2P2/V1", "G2P1/V3", "G2P2/V3"]
    assert _cut(["group", "rows", "cols"]) == [
        "G1P1/V1", "G1P1/V3", "G1P2/V1", "G1P2/V3", "G2P1/V1", "G2P1/V3", "G2P2/V1", "G2P2/V3"]
    assert _cut(["cols", "group", "rows"]) == [
        "G1P1/V1", "G1P2/V1", "G2P1/V1", "G2P2/V1", "G1P1/V3", "G1P2/V3", "G2P1/V3", "G2P2/V3"]
    assert _cut(["rows", "cols", "group"]) == [
        "G1P1/V1", "G2P1/V1", "G1P1/V3", "G2P1/V3", "G1P2/V1", "G2P2/V1", "G1P2/V3", "G2P2/V3"]
    for po in (["group", "rows", "cols"], ["cols", "group", "rows"], ["rows", "cols", "group"]):
        assert sorted(_cut(po)) == sorted(gcr)


# R: "an axis left out is appended in the default order"
def test_an_axis_left_out_is_appended():
    assert _cut("cols") == _cut(["cols", "group", "rows"])
    assert _cut("rows") == _cut(["rows", "group", "cols"])


# R: "`order` axes are validated"
def test_order_axes_are_validated():
    with pytest.raises(ValueError, match="is not an axis"):
        rr.paginate_cols(_gpc(), at=3, order="sideways")
    with pytest.raises(ValueError, match="may appear once"):
        rr.paginate_cols(_gpc(), at=3, order=["cols", "cols"])


# R: "FT-TB7901 [FR-IX415]: a table row whose BY value is NA or blank takes the
# next value's page, else the one before"
def test_a_blank_by_value_takes_a_neighbours_page():
    def pg_of(p):
        pg = rr.as_rtftables({"PARAM": p, "V": list(range(1, len(p) + 1))}, page_by="PARAM")
        return _names(pg), [[r[1] for r in x.rows] for x in pg]

    assert pg_of(["ALT", "ALT", None, None, "", "", "AST", "AST"]) == \
        (["ALT", "AST"], [[1, 2], [3, 4, 5, 6, 7, 8]])
    assert pg_of([None, "", "ALT", "ALT", "AST", None, ""]) == \
        (["ALT", "AST"], [[1, 2, 3, 4], [5, 6, 7]])
    # no value at all: one page, unnamed (R names it "", a Python page None)
    assert pg_of([None, None, ""]) == ([None], [[1, 2, 3]])
    assert pg_of(["ALT", "ALT", "Missing", "AST"])[0] == ["ALT", "Missing", "AST"]

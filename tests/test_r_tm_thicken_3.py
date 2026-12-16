"""Port of R tests/testthat/test-tm-thicken-3.R (the guards, arguments and
behaviour of the table builders): one test per R block, named after it.
Positions are 0-based in Python where R's are 1-based, and the messages give
the 0-based range."""

import pytest

import rtfreporter as rr

NB = " "


def _col(page, name):
    j = page.column_names.index(name)
    return [r[j] for r in page.rows]


def _err(fn, *a, **kw):
    with pytest.raises((ValueError, TypeError)) as e:
        fn(*a, **kw)
    return str(e.value)


def _lines(doc):
    return doc.generate_rtfreport().replace("\r\n", "\n").split("\n")


def _h():
    return {"SOC": ["Gastro", "Gastro", "Nerv"], "PT": ["Nausea", "Vomit", "Headache"],
            "N": ["1", "2", "3"]}


# R: FT-TB5201 [FR-TB136]
def test_sort_by_and_sort_desc_misuse():
    d = {"grp": ["a", "a", "b", "b"], "ord": [1, 2, 3, 4], "v": ["1", "2", "3", "4"]}
    assert _err(rr.as_rtftables, d, sort_by="zz") == (
        "`sort_by` column 'zz' not found in the table.")
    assert _err(rr.as_rtftables, d, sort_by=99) == "`sort_by` index 99 out of range (0..2)."
    assert _err(rr.as_rtftables, d, sort_by=["grp", "ord"], sort_desc=[True, False, True]) == (
        "`sort_desc` must have length 1 or 2 (one per `sort_by`).")
    assert _err(rr.as_rtftables, d, sort_by=["grp", "ord"], sort_desc=[True, None]) == (
        "`sort_desc` must be TRUE / FALSE.")


# R: FT-TB5202 [FR-TB154]
def test_drop_cols_everything_or_unknown():
    d = {"grp": ["a", "b"], "ord": [1, 2], "v": ["1", "2"]}
    msg = "`drop_cols` must leave at least one column to display."
    assert _err(rr.as_rtftables, d, drop_cols=[0, 1, 2]) == msg
    assert _err(rr.as_rtftables, d, drop_cols=["grp", "ord", "v"]) == msg
    assert _err(rr.as_rtftables, d, drop_cols="nope") == (
        "`drop_cols` column 'nope' not found in the table.")
    assert _err(rr.as_rtftables, d, drop_cols=99) == "`drop_cols` index 99 out of range (0..2)."


# R: FT-TB5203 [FR-TB157] (the rlistings part is R-only)
def test_listing_on_a_source_or_value_it_cannot_take():
    d = {"USUBJID": ["01", "02"], "AETERM": ["Headache", "Nausea"]}
    ls = rr.listing_spec([rr.listing_col("USUBJID", label="Subject")])
    assert _err(rr.as_rtftables, d, listing="x") == (
        "`listing` must be a listing_spec(); got 'str'.")
    assert _err(rr.as_rtftables, d, listing=[]) == (
        "`listing` must be a listing_spec(); got 'list'.")
    assert _err(rr.as_rtftables, rr.build_listing(d, ls), listing=ls) == (
        "`data` was already built by build_listing(), and carries its own listing spec.  "
        "Drop the `listing` argument, or pass the unbuilt source data.")
    assert _err(rr.as_rtftables, 42, listing=ls) == (
        "`listing` applies to a data frame source; got 'int'.")


GS_HEAD = ('`group_summary` must be a subset of c("empty", "parent") (or "all" / "none" / '
           'None); got: ')


# R: FT-TB5204 [FR-TB204]
def test_stub_cols_argument_checks():
    h, v = _h(), ["SOC", "PT"]
    for bad in (1, ["a", "b"]):
        assert _err(rr.stub_cols, h, vars=v, label=bad) == (
            "`label` must be None or a single string.")
    for bad in (-1, [1, 2]):
        assert _err(rr.stub_cols, h, vars=v, indent=bad) == (
            "`indent` must be a single non-negative integer.")
    for bad in (None, "yes"):
        assert _err(rr.stub_cols, h, vars=v, label_span=bad) == (
            "`label_span` must be True or False.")
    assert _err(rr.stub_cols, h, vars=v, group_summary="bogus") == GS_HEAD + "bogus"
    assert _err(rr.stub_cols, h, vars=v, group_summary=["empty", "bogus"]) == GS_HEAD + "bogus"


# R: FT-TB5205 [FR-TB205]
def test_layout_columns_refuses_label_span_and_label():
    h, v = _h(), ["SOC", "PT"]
    assert _err(rr.stub_cols, h, vars=v, layout="columns", label_span=True) == (
        '`label_span` applies to layout = "merged" only; with layout = "columns" the group '
        'value stays in its own column.')
    assert _err(rr.stub_cols, h, vars=v, layout="columns", label="L") == (
        '`label` names the merged stub column, which layout = "columns" does not create.')
    assert "merged" in _err(rr.stub_cols, h, vars=v, layout="nope")


def _pages():
    cols = {"period": [], "page": [], "row_grp1": [], "label": []}
    for a in ("Placebo", "Drug X"):
        for v in ("Day 1", "Day 2"):
            cols[f"{a}____{v}"] = []
    for per in ("Per 1", "Per 2"):
        for pg in ("1", "2"):
            for lab in ("Mild", "Severe"):
                cols["period"].append(per)
                cols["page"].append(pg)
                cols["row_grp1"].append("SOC")
                cols["label"].append(lab)
                for k in list(cols)[4:]:
                    cols[k].append("1")
    return rr.as_rtftables(cols, split="by_value", group_col="period", page_by="page",
                           drop_cols=["page", "period"],
                           stub=rr.stub_spec(["row_grp1", "label"], label="Sev"))


def _hdr(second="Placebo\n(N={n_pbo})"):
    return rr.rtf_col_header([rr.col_cell(0, ""), rr.col_cell([1, 2], second),
                              rr.col_cell([3, 4], "Drug X\n(N={n_trt})")],
                             ["Sev", "Day 1", "Day 2", "Day 1", "Day 2"])


def _vals(n=2):
    return [{"group": "Per 1", "n_pbo": 120, "n_trt": 115},
            {"group": "Per 2", "n_pbo": 118, "n_trt": 112}][:n]


# R: FT-TB5206 [FR-TB226] (covered: extends tests/test_header_vs_r.py::test_values_errors
# with R's full messages)
def test_set_col_header_values_that_do_not_match_the_pages():
    e1 = _err(rr.set_col_header, _pages(), _hdr(), values=_vals(1))
    assert "`values` has no row for page 2 (" in e1
    assert '\n  looked for group = "Per 2"\n  values has: Per 1' in e1
    e2 = _err(rr.set_col_header, _pages(), _hdr(),
              values=_vals() + [{"group": "Per 3", "n_pbo": 1, "n_trt": 2}])
    assert e2 == ("`values` row 2 matched no page: Per 3.\n  Every row must be used -- a row "
                  "left over is usually a label that does not match the data.")
    e3 = _err(rr.set_col_header, _pages(), _hdr("{nope}"), values=_vals())
    assert e3 == ("set_col_header(values = ): no value for `{nope}`.\n  Supply it in `values`, "
                  "or write `{{` for a literal brace.\n  values has: n_pbo, n_trt")


# R: FT-TB5207 [FR-TB424] (an unknown argument is a TypeError in Python:
# docs/r-differences.md, "a misspelt argument")
def test_style_cols_on_a_bad_page_list():
    t1 = rr.rtftable({"a": ["x"], "b": ["y"]})
    assert _err(rr.style_cols, [t1, {"a": [1]}], cols=0, bold=True) == (
        "`style_cols()` on a list expects every element to be an rtftable (as returned by "
        "as_rtftables()); element 2 is 'dict'.")
    with pytest.raises(TypeError, match="alignn"):
        rr.style_cols(t1, cols=0, alignn="right")


# R: FT-TB5208 [FR-TB524]
def test_column_name_pos_empty_unknown_or_ambiguous():
    for pos in ("", ["a", ""]):
        assert _err(rr.col_cell, pos) == "`pos` column names must be non-empty strings."
    d = {"a": ["x"], "b": ["y"]}
    assert _err(rr.rtftable, d, col_header=rr.rtf_col_header([rr.col_cell("zzz", "Z")])) == (
        '`pos` column name "zzz" not found in data columns. Available: "a", "b".')
    dd = (["x", "x"], [[1, 2]])
    assert _err(rr.rtftable, dd, col_header=rr.rtf_col_header([rr.col_cell("x", "Z")])) == (
        '`pos` column name "x" is ambiguous (matches 2 columns).')


# R: FT-TB5209 [FR-TB603]
def test_first_rows_must_be_a_whole_number_of_one_or_more():
    d = {"Item": ["a", "b"], "V": ["1", "2"]}
    msg = "as_rtftables(): `first_rows` is a whole number of rows, 1 or more."
    for bad in (0, -1, 1.5, float("nan"), float("inf"), "2", True, [1, 2], []):
        assert _err(rr.as_rtftables, d, first_rows=bad) == msg, bad
    assert _err(rr.rtf_tables, rr.rtf_document(), d, page_break=False,
                first_rows=float("inf")) == (
        "rtf_tables(): `first_rows` is a whole number of rows, 1 or more.")
    assert isinstance(rr.as_rtftables(d, first_rows=1)[0], rr.RtfTable)


# R: FT-TB5210 [FR-TB605] (the table_plan entry point is out of scope)
def test_indent_and_group_summary_of_a_folding_stub_stop():
    h, v = _h(), ["SOC", "PT"]
    ie = "`indent` must be a single non-negative integer."
    for bad in (1.5, "2", True):
        assert _err(rr.stub_cols, h, vars=v, indent=bad) == ie
        assert _err(lambda: rr.as_rtftables(h, stub=rr.stub_spec(v, indent=bad))) == ie
    # R's NA has no Python form (None is R's NULL: no folding)
    for bad, shown in (("", '""'), (1, "a int"), ([["empty"]], "a list")):
        assert _err(rr.stub_cols, h, vars=v, group_summary=bad) == GS_HEAD + shown
        assert _err(lambda: rr.as_rtftables(h, stub=rr.stub_spec(v, group_summary=bad))) == (
            GS_HEAD + shown)
    rr.stub_cols(h, vars=v, indent=2)


def _one(arg, shown, n):
    return f"`{arg}` must be a column name or a whole position (0..{n - 1}), not {shown}."


# R: FT-TB5211 [FR-TB606] (R's factor case has no Python form)
def test_a_column_position_true_or_a_fraction_stops():
    h = _h()
    wide = {"P": ["ALT"], "D1": ["1"], "D8": ["2"], "D15": ["3"]}
    num = {"g": ["a", "b"], "v": [1.234, 2.5]}
    t1 = rr.rtftable(h)
    calls = [
        ("stub(vars)", lambda x: rr.as_rtftables(h, stub=x)),
        ("group_col", lambda x: rr.as_rtftables(h, split="group_safe", group_col=x,
                                                max_rows=2)),
        ("collapse_repeats", lambda x: rr.as_rtftables(h, collapse_repeats=x)),
        ("sort_by", lambda x: rr.as_rtftables(h, sort_by=x)),
        ("drop_cols", lambda x: rr.as_rtftables(h, drop_cols=x)),
        ("page_by", lambda x: rr.as_rtftables(h, split="by_value", page_by=x)),
        ("vars", lambda x: rr.stub_cols(h, vars=x)),
    ]
    for arg, fn in calls:
        assert _err(fn, True) == _one(arg, "True", 3), arg
        assert _err(fn, 1.5) == _one(arg, "1.5", 3), arg
    pages = rr.as_rtftables(wide)
    assert _err(rr.paginate_cols, pages, at=True) == _one("paginate_cols(at)", "True", 4)
    assert _err(rr.paginate_cols, pages, at=1.7) == _one("paginate_cols(at)", "1.7", 4)
    assert _err(rr.paginate_cols, pages, at=2, keep=1.5) == _one("paginate_cols(carry)",
                                                                 "1.5", 4)
    assert _err(rr.paginate_cols, pages, at=2, keep=True) == _one("paginate_cols(carry)",
                                                                  "True", 4)
    assert _err(rr.paginate_cols, pages, cut_by=[[1.5]]) == _one("paginate_cols(cut_by)",
                                                                 "1.5", 4)
    assert _err(rr.paginate_cols, pages, cut_by=[[True]]) == _one("paginate_cols(cut_by)",
                                                                  "True", 4)
    assert _err(rr.fmt_numeric, num, cols=1.5) == _one("fmt_numeric(cols)", "1.5", 2)
    assert _err(rr.fmt_numeric, num, cols=True) == _one("fmt_numeric(cols)", "True", 2)
    assert _err(rr.fmt_numeric, num, cols=1, by=True, formats={".default": 1}) == _one(
        "fmt_numeric(by)", "True", 2)
    assert _err(rr.fmt_numeric, num, cols=1, by=1.5, formats={".default": 1}) == _one(
        "fmt_numeric(by)", "1.5", 2)
    for verb in ("style_cols", "style_body", "style_header", "set_decimal_split"):
        f = getattr(rr, verb)
        assert _err(f, t1, cols=True) == _one(f"{verb}(cols)", "True", 3), verb
        assert _err(f, t1, cols=1.5) == _one(f"{verb}(cols)", "1.5", 3), verb
    assert (rr.as_rtftables(h, stub=[0.0, 1.0])[0].rows
            == rr.as_rtftables(h, stub=[0, 1])[0].rows)


# R: FT-TB5212 [FR-TB108]
def test_as_rtftable_passes_arguments_on():
    pd = pytest.importorskip("pandas")
    d = {"g": ["b", "a", "c"], "v": ["1", "2", "3"]}
    t1 = rr.as_rtftable(d, sort_by="g")
    assert _col(t1, "g") == ["a", "b", "c"]
    assert _col(t1, "v") == ["2", "1", "3"]
    t2 = rr.as_rtftable({"g": ["a", None], "v": ["1", "2"]}, na="-")
    assert _col(t2, "g") == ["a", "-"]
    assert rr.as_rtftable(d, col_rel_width=[2, 1]).col_rel_width == [2, 1]
    lab = pd.DataFrame(d)
    lab.attrs["labels"] = {"g": "Group"}
    assert [h.labels for h in rr.as_rtftable(lab).col_header] == [["Group", "v"]]
    assert [h.labels for h in rr.as_rtftable(lab, col_header=["P", "Q"]).col_header] == [
        ["P", "Q"]]


def _d5():
    return {"g": ["b", "a", None, "a", "b"], "n": [2, 1, 9, 3, 1], "s": ["x", "y", "z", "w", "v"]}


def _s(**kw):
    return _col(rr.as_rtftables(_d5(), **kw)[0], "s")


# R: FT-TB5213 [FR-TB134]
def test_sort_by_orders_stably_na_last():
    assert _s() == ["x", "y", "z", "w", "v"]
    assert _s(sort_by=None) == ["x", "y", "z", "w", "v"]
    assert _s(sort_by="g") == ["y", "w", "x", "v", "z"]
    assert _s(sort_by=1) == ["y", "v", "x", "w", "z"]
    assert _s(sort_by=["g", 1]) == ["y", "w", "v", "x", "z"]
    assert _s(sort_by=["g", "n"]) == ["y", "w", "v", "x", "z"]
    r = rr.as_rtftables(_d5(), sort_by=2, drop_cols=0)[0]
    assert r.column_names == ["n", "s"]
    assert _col(r, "s") == ["v", "w", "x", "y", "z"]
    p = rr.as_rtftables(_d5(), sort_by="n", split="rows", split_rows=[2])
    assert _col(p[0], "s") == ["y", "v"]
    assert _col(p[1], "s") == ["x", "w", "z"]


# R: FT-TB5214 [FR-TB135]
def test_sort_desc_default_one_true_or_one_per_key():
    asc = ["y", "w", "x", "v", "z"]
    assert _s(sort_by="g") == asc
    assert _s(sort_by="g", sort_desc=None) == asc
    assert _s(sort_by="g", sort_desc=False) == asc
    assert _s(sort_by="g", sort_desc=True) == ["x", "v", "y", "w", "z"]
    assert _s(sort_by=["g", "n"], sort_desc=True) == ["x", "v", "w", "y", "z"]
    assert _s(sort_by=["g", "n"], sort_desc=[False, True]) == ["w", "y", "x", "v", "z"]
    assert _s(sort_by=["g", "n"], sort_desc=[True, False]) == ["v", "x", "y", "w", "z"]
    assert _s(sort_desc=True) == ["x", "y", "z", "w", "v"]


# R: FT-TB5215 [FR-TB139] (a page's blank_rows are stored as R stores them:
# "after row k", k counted from 1, 0 = before the first row)
def test_blank_rows_positions_groups_specs_and_lists():
    d = {"g": ["a", "a", "b", "b", "c"], "v": ["1", "2", "3", "4", "5"]}

    def br(x=d, **kw):
        return rr.as_rtftables(x, **kw)[0].blank_rows
    assert br() == []
    assert br(blank_rows=None) == []
    assert br(blank_rows=[1, 3]) == [2, 4]
    assert br(blank_rows=rr.BEFORE_FIRST) == [0]
    assert br(blank_rows=rr.AFTER_LAST) == [5]
    assert br(blank_rows="between_groups", group_col="g") == [2, 4]
    assert br(blank_rows=rr.blank_rows_by_change("g")) == [2, 4]
    rule = rr.blank_rows_by_rule("v", "^[35]$")
    assert br(blank_rows=[0, rule]) == sorted(set([1] + br(blank_rows=rule)))
    assert br(blank_rows=[1, rr.blank_rows_by_change("g")]) == [2, 4]
    x = rr.set_blank_rows(d, blank_rows=[2])
    assert br(x) == [3]

    def pg(x, **kw):
        return [p.blank_rows for p in rr.as_rtftables(x, max_rows=2, split="group_force",
                                                      **kw)]
    assert pg(d, blank_rows=[rr.BEFORE_FIRST, 1, rr.AFTER_LAST]) == [[0, 2], [], [1]]
    assert pg(d, blank_rows=[2]) == [[], [1], []]
    x = rr.set_blank_rows(d, blank_rows=[rr.BEFORE_FIRST, 1, rr.AFTER_LAST])
    assert pg(x) == [[0, 2], [], [1]]


# R: FT-TB5216 [FR-TB143] (covered: extends tests/test_parity_p1_vs_r.py, whose
# goldens byte-compare the aligned cells)
def test_align_count_pct_off_true_name_or_function():
    cn = {"l": ["a", "b"], "v": ["5 (10.0)", "12 (50.0)"]}

    def v(**kw):
        return _col(rr.as_rtftables(cn, **kw)[0], "v")
    assert v() == ["5 (10.0)", "12 (50.0)"]
    assert v(align_count_pct=False) == ["5 (10.0)", "12 (50.0)"]
    aligned = v(align_count_pct=True)
    assert aligned == v(cell_format="count_pct")
    assert [len(x) for x in aligned] == [10, 10]
    assert v(align_count_pct="count_pct") == aligned
    assert v(align_count_pct="right_align") == v(cell_format="right_align")

    def f(x):
        return [f"<{e}>" for e in x]
    assert v(align_count_pct=f) == ["<5 (10.0)>", "<12 (50.0)>"]
    assert v(align_count_pct=f) == v(cell_format=f)
    assert v(align_count_pct=True, cell_format=f) == ["<5 (10.0)>", "<12 (50.0)>"]


# R: FT-TB5217 [FR-TB145]
def test_cell_format_before_pagination():
    c2 = {"l": ["a", "bb"], "x": ["5", "10"], "y": ["1 (2)", "33 (4)"]}

    def body(**kw):
        return rr.as_rtftables(c2, **kw)[0]
    assert _col(body(), "x") == ["5", "10"]

    def f(x):
        return [f"<{e}>" for e in x]
    r = body(cell_format=f)
    assert _col(r, "l") == ["a", "bb"]
    assert _col(r, "x") == ["<5>", "<10>"]
    assert _col(r, "y") == ["<1 (2)>", "<33 (4)>"]
    r = body(cell_format=[None, f, "right_align"])
    assert _col(r, "l") == ["a", "bb"]
    assert _col(r, "x") == ["<5>", "<10>"]
    assert _col(r, "y") == [f"{NB}1{NB}(2)", f"33{NB}(4)"]
    assert _col(body(cell_format=[lambda x: [e.upper() for e in x]]), "l") == ["A", "BB"]
    assert _col(body(cell_format="right_align"), "x") == [f"{NB}5", "10"]
    assert body(cell_format="fmt_right_align").rows == body(cell_format="right_align").rows
    assert _col(body(cell_format="count_paren"), "x") == ["5", "10"]
    assert _col(body(cell_format="count_paren"), "y") == [f"{NB}1{NB}(2)", f"33{NB}(4)"]
    assert _col(body(cell_format="count_paren_bare"), "x") == [f"{NB}5", "10"]
    assert body(cell_format="value_paren").rows == body(cell_format=rr.fmt_value_paren).rows
    assert body(cell_format="count_pct").rows == body(cell_format="fmt_count_pct").rows
    y = _col(body(cell_format="count_pct"), "y")
    assert all(len(e) == len(y[0]) for e in y)
    p = rr.as_rtftables(c2, cell_format="right_align", split="rows", split_rows=[1])
    assert _col(p[0], "x") == [f"{NB}5"]
    assert _col(p[1], "x") == ["10"]


# R: FT-TB5218 [FR-TB147]
def test_na_is_the_text_of_a_missing_value():
    n = {"l": ["a", None], "v": ["1 (2.0)", None], "w": [None, "22 (3.0)"]}
    assert _col(rr.as_rtftables(n)[0], "l")[1] is None
    r = rr.as_rtftables(n, na="n/a")[0]
    assert _col(r, "l") == ["a", "n/a"]
    assert _col(r, "v") == ["1 (2.0)", "n/a"]
    assert _col(r, "w") == ["n/a", "22 (3.0)"]
    a = rr.as_rtftables(n, na="n/a", align_count_pct=True)[0]
    assert _col(a, "l") == ["a", "n/a"]
    assert "n/a" in _col(a, "v")[1]
    assert "n/a" in _col(a, "w")[0]
    assert len(_col(a, "v")[0]) == len(_col(a, "v")[1])
    ra = rr.as_rtftables(n, na="n/a", cell_format="right_align")[0]
    assert _col(ra, "l") == ["a", "n/a"]
    assert [x.replace(NB, " ").strip() for x in _col(ra, "v")] == ["1 (2.0)", "n/a"]
    e = rr.as_rtftables(n, na="")
    assert _col(e[0], "l")[1] is None and _col(e[0], "v")[1] is None
    assert _col(e[0], "w")[0] is None
    empty = _lines(rr.rtf_document().rtf_tables(e))
    body = [x for x in empty if "\\intbl" in x]
    assert not any("None" in x or "n/a" in x or "nan" in x for x in body)
    assert any("22 (3.0)" in x for x in empty)
    shown = "\n".join(_lines(rr.rtf_document().rtf_tables(rr.as_rtftables(n, na="n/a"))))
    assert shown.count("n/a") == 3


# R: FT-TB5219 [FR-TB152]
def test_collapse_repeats_per_page_on_the_combination():
    d = {"g": ["a", "a", "a", "b", "b"], "h": ["x", "x", "y", "y", "y"],
         "v": ["1", "2", "3", "4", "5"]}

    def cr(**kw):
        return rr.as_rtftables(d, **kw)[0]
    assert _col(cr(), "g") == d["g"]
    assert _col(cr(collapse_repeats="g"), "g") == ["a", None, None, "b", None]
    assert _col(cr(collapse_repeats="g"), "h") == d["h"]
    r = cr(collapse_repeats=["g", "h"])
    assert _col(r, "g") == ["a", None, None, "b", None]
    assert _col(r, "h") == ["x", None, "y", "y", None]
    r = cr(collapse_repeats=["h", "g"])
    assert _col(r, "h") == ["x", None, "y", None, None]
    assert _col(r, "g") == ["a", None, "a", "b", None]
    assert _col(cr(collapse_repeats=1), "h") == ["x", None, "y", None, None]
    p = rr.as_rtftables(d, collapse_repeats="g", split="rows", split_rows=[2])
    assert _col(p[0], "g") == ["a", None]
    assert _col(p[1], "g") == ["a", "b", None]

"""Port of R tests/testthat/test-tm-thicken-9.R (area TB: blank rows,
set_decimal_split(), auto_col_widths(), header_map(), add_cont_label(),
set_col_header(), add_header_row(), stub_cols(), paginate_cols()): one test
per R block, named after it.

Python positions are 0-based where R's are 1-based.  A table's
``blank_rows`` (and ``_resolve_blank_rows()``, R's ``.resolve_blank_rows()``)
hold R's numbers (0 = before the first row, k = after row k); the positions
``set_blank_rows()`` puts on its Frame are the public 0-based form
(``BEFORE_FIRST``, i = after row i), compared here through ``_attr()``.
A column header is compared as R's structure through ``_hdr()``: a label row
as its labels, a spanning row as ``(from, to, label)`` with 0-based columns.
"""

import inspect
import re

import pytest

import rtfreporter as rr
from rtfreporter.blank_rows import BEFORE_FIRST
from rtfreporter.render import render_rtftable
from rtfreporter.table import _resolve_blank_rows

NB = " "


def _col(page, name):
    j = page.column_names.index(name)
    return [r[j] for r in page.rows]


def _render(tb, width=9360):
    return render_rtftable(tb, width)


def _cx(line):
    return [int(x) for x in re.findall(r"cellx([0-9]+)", line)]


def _tx(line):
    return [m[1] for m in re.finditer(r"\\ri[0-9]+ ([^\\]*)\\cell", line)]


def _rows(tb, width=9360):
    """R .t9_rows(): the first cell of every body row, "<blank>" for a blank row."""
    out = []
    for line in _render(tb, width)[1:]:
        if line.count("\\cellx") == 1 and " \\cell\\row" in line:
            out.append("<blank>")
        else:
            out.append(_tx(line)[0])
    return out


def _attr(frame):
    """set_blank_rows()' positions as R's attribute (None when there are none)."""
    if frame.blank_rows is None:
        return None
    return [0 if p is BEFORE_FIRST else p + 1 for p in frame.blank_rows]


def _blank_df():
    return {"g": ["A", "A", "B", "B", "C"], "v": [1, 2, 3, 4, 5]}


def _err(fn, *a, **kw):
    with pytest.raises((ValueError, TypeError)) as e:
        fn(*a, **kw)
    return str(e.value)


def _hdr(tbl):
    if not tbl.col_header:
        return None
    out = []
    for h in tbl.col_header:
        if h.kind == "labels":
            out.append(list(h.labels))
        else:
            out.append([(s.start, s.end, s.label) for s in h.spans])
    return out


# ---- blank rows ------------------------------------------------------------------

# R: FT-TB5901 [FR-TB301]
def test_set_blank_rows_stores_sorted_unique_positions():
    df = _blank_df()
    spec = rr.blank_rows_by_change("g", include_before_first=False, include_after_last=False)
    out = rr.set_blank_rows(df, blank_rows=[[3, 1, 1], BEFORE_FIRST, spec])
    assert _attr(out) == [0, 2, 4]
    assert _attr(rr.set_blank_rows(df, blank_rows=[4, 2])) == [3, 5]
    assert out.column_names == ["g", "v"]
    assert [list(r) for r in out.rows] == [list(r) for r in zip(df["g"], df["v"], strict=True)]
    assert _rows(rr.rtftable(out)) == ["<blank>", "A", "A", "<blank>", "B", "B", "<blank>", "C"]
    assert rr.rtftable(out).blank_rows == [0, 2, 4]


# R: FT-TB5902 [FR-TB306] (R's NA has no Python form; None is dropped as NA is)
def test_set_blank_rows_drops_positions_past_the_rows(recwarn):
    df = _blank_df()
    out = rr.set_blank_rows(df, blank_rows=[98, rr.AFTER_LAST, 1])
    assert _attr(out) == [2, 5]
    assert _attr(out) == rr.rtftable(df, blank_rows=[rr.AFTER_LAST, 1]).blank_rows
    assert _rows(rr.rtftable(out)) == ["A", "A", "<blank>", "B", "B", "C", "<blank>"]
    assert _attr(rr.set_blank_rows(df, blank_rows=[5])) is None
    assert _attr(rr.set_blank_rows(df, blank_rows=[[6], rr.AFTER_LAST])) == [5]
    assert not recwarn.list


# R: FT-TB5903 [FR-TB308]
def test_set_blank_rows_resolves_specs_per_page():
    d = {"lab": ["a", "Total", "b", "c", "Total", "d"], "v": [1, 2, 3, 4, 5, 6]}
    assert _attr(rr.set_blank_rows(d, blank_rows=rr.blank_rows_by_rule("lab", "^Total"))) == [1, 4]
    assert _attr(rr.set_blank_rows(
        d, blank_rows=rr.blank_rows_by_rule("lab", "^Total", "after"))) == [2, 5]
    assert _attr(rr.set_blank_rows(d, blank_rows=rr.blank_rows_by_change("lab"))) == [1, 2, 3,
                                                                                       4, 5]
    pg = rr.as_rtftables(d, blank_rows=rr.blank_rows_by_rule("lab", "^Total"), split="rows",
                         split_rows=[4])
    assert len(pg) == 2
    assert _col(pg[0], "lab") == ["a", "Total", "b", "c"]
    assert pg[0].blank_rows == [1]
    assert _col(pg[1], "lab") == ["Total", "d"]
    assert pg[1].blank_rows == []
    pa = rr.as_rtftables(d, blank_rows=rr.blank_rows_by_rule("lab", "^Total", "after"),
                         split="rows", split_rows=[4])
    assert pa[0].blank_rows == [2]
    assert pa[1].blank_rows == [1]
    pc = rr.as_rtftables(_blank_df(), blank_rows=rr.blank_rows_by_change("g"), split="rows",
                         split_rows=[3])
    assert _col(pc[0], "g") == ["A", "A", "B"]
    assert pc[0].blank_rows == [2]
    assert _col(pc[1], "g") == ["B", "C"]
    assert pc[1].blank_rows == [1]


# R: FT-TB5904 [FR-TB309]
def test_set_blank_rows_unions_every_form():
    df = _blank_df()

    def one(s):
        return _attr(rr.set_blank_rows(df, blank_rows=s))
    pos = [BEFORE_FIRST, 0, 1]
    grp = "between_groups"
    chg = rr.blank_rows_by_change("g")
    rul = rr.blank_rows_by_rule("g", "^C")
    assert one(pos) == [0, 1, 2]
    assert one(grp) == [2, 4]
    assert one(chg) == [2, 4]
    assert one(rul) == [4]
    assert one([pos, grp]) == [0, 1, 2, 4]
    assert one([grp, chg]) == [2, 4]
    assert one([chg, rul]) == [2, 4]
    assert one([pos, grp, chg, rul]) == [0, 1, 2, 4]
    assert one([rul, chg, grp, pos, [1, 3]]) == [0, 1, 2, 4]
    assert one([4, 4, 4]) == [5]
    pg = rr.as_rtftables(df, blank_rows=[0, grp, rul], split="rows", split_rows=[3])
    assert pg[0].blank_rows == [1, 2]
    assert pg[1].blank_rows == [1]


# R: FT-TB5905 [FR-TB315]
def test_set_blank_rows_group_by():
    assert inspect.signature(rr.set_blank_rows).parameters["group_by"].default == "auto"
    d4 = {"g": ["A", "", "", "B", "", "C"], "v": [1, 2, 3, 4, 5, 6]}

    def at4(**kw):
        return _attr(rr.set_blank_rows(d4, "between_groups", **kw))
    assert at4(group_by="filled") == [3, 5]
    assert at4(group_by="value") == [1, 3, 4, 5]
    assert at4() == at4(group_by="filled")
    assert at4(group_by="auto") == [3, 5]
    d5 = {"g": ["P", "  a", "  b", "Q", "  c"], "v": [1, 2, 3, 4, 5]}

    def at5(**kw):
        return _attr(rr.set_blank_rows(d5, "between_groups", **kw))
    assert at5(group_by="indent") == [3]
    assert at5() == [3]
    assert at5(group_by="value") == [1, 2, 3, 4]
    assert "auto" in _err(at5, group_by="bogus")
    pg = rr.as_rtftables(d5, split="group_safe", max_rows=3, group_by="indent")
    assert [len(p.rows) for p in pg] == [3, 2]
    assert len(pg[0].rows) == at5()[0]
    pf = rr.as_rtftables(d4, split="group_safe", max_rows=4, group_by="filled")
    assert [len(p.rows) for p in pf] == [3, 3]
    assert len(pf[0].rows) == at4(group_by="filled")[0]


# R: FT-TB5906 [FR-TB317]
def test_blank_rows_by_change_holds_its_settings():
    spec = rr.blank_rows_by_change(["g", "v"])
    assert isinstance(spec, rr.BlankRowsByChange)
    assert list(spec.cols) == ["g", "v"]
    assert spec.group_by == "value"
    assert spec.include_before_first is True
    assert spec.include_after_last is True
    s2 = rr.blank_rows_by_change("g", "indent", False, False)
    assert (list(s2.cols), s2.group_by, s2.include_before_first, s2.include_after_last) == (
        ["g"], "indent", False, False)
    assert "group_by" in _err(rr.blank_rows_by_change, "g", group_by="bogus")
    # R refuses a position here ("`cols` must be a non-empty character vector."); Python
    # takes names or 0-based positions, as its other column arguments do
    df = _blank_df()
    g = rr.blank_rows_by_change("g")
    assert rr.rtftable(df, blank_rows=g).blank_rows == [0, 2, 4, 5]
    assert _rows(rr.rtftable(df, blank_rows=g)) == ["<blank>", "A", "A", "<blank>", "B", "B",
                                                    "<blank>", "C", "<blank>"]
    assert rr.as_rtftables(df, blank_rows=g)[0].blank_rows == [2, 4]
    assert _attr(rr.set_blank_rows(df, blank_rows=g)) == [2, 4]


# R: FT-TB5907 [FR-TB323]
def test_blank_rows_by_change_auto_picks_per_column():
    a = {"val": ["A", "A", "B", "B"], "ind": ["P", "  a", "Q", "  b"], "fil": ["A", "", "B", ""]}

    def at(col, m):
        spec = rr.blank_rows_by_change(col, group_by=m, include_before_first=False,
                                       include_after_last=False)
        return rr.rtftable(a, blank_rows=spec).blank_rows
    assert at("val", "auto") == at("val", "value") == [2]
    assert at("val", "indent") == [1, 2, 3]
    assert at("ind", "auto") == at("ind", "indent") == [2]
    assert at("ind", "value") == [1, 2, 3]
    assert at("fil", "auto") == at("fil", "filled") == [2]
    assert at("fil", "value") == [1, 2, 3]
    assert rr.blank_rows_by_change("ind").group_by == "value"
    assert rr.blank_rows_by_change("ind", group_by="auto").group_by == "auto"


# R: FT-TB5908 [FR-TB328]
def test_blank_rows_by_change_on_no_rows_and_one_row():
    spec = rr.blank_rows_by_change("g")
    names = ["g", "v"]
    assert _resolve_blank_rows(spec, names, []) == []
    assert _attr(rr.set_blank_rows((names, []), blank_rows=spec)) is None
    assert _resolve_blank_rows(rr.blank_rows_by_change("g", include_before_first=False,
                                                       include_after_last=False),
                               names, []) == []
    one = [["A", 1]]
    assert _resolve_blank_rows(spec, names, one) == [0, 1]
    assert rr.rtftable((names, one), blank_rows=spec).blank_rows == [0, 1]
    assert _rows(rr.rtftable((names, one), blank_rows=spec)) == ["<blank>", "A", "<blank>"]
    assert _resolve_blank_rows(rr.blank_rows_by_change("g", include_after_last=False),
                               names, one) == [0]
    assert _resolve_blank_rows(rr.blank_rows_by_change("g", include_before_first=False),
                               names, one) == [1]
    assert _resolve_blank_rows(rr.blank_rows_by_change("g", group_by="indent"),
                               names, one) == [0, 1]


# R: FT-TB5909 [FR-TB329]
def test_by_change_never_on_a_page_edge():
    df = _blank_df()
    for b in (True, False):
        for a in (True, False):
            spec = rr.blank_rows_by_change("g", include_before_first=b, include_after_last=a)
            assert _attr(rr.set_blank_rows(df, blank_rows=spec)) == [2, 4], (b, a)
            assert rr.as_rtftables(df, blank_rows=spec)[0].blank_rows == [2, 4], (b, a)
    spec = rr.blank_rows_by_change("g")
    pg = rr.as_rtftables(df, blank_rows=spec, split="rows", split_rows=[2, 4])
    assert [len(p.rows) for p in pg] == [2, 2, 1]
    for p in pg:
        assert p.blank_rows == []
    lst = rr.as_rtftables(df, blank_rows=[spec, 3], split="rows", split_rows=[4])
    assert lst[0].blank_rows == [2, 4]
    assert rr.rtftable(df, blank_rows=spec).blank_rows == [0, 2, 4, 5]


# R: FT-TB5910 [FR-TB330]
def test_blank_rows_by_rule_holds_its_settings():
    r = rr.blank_rows_by_rule("g", "^B", "after")
    assert isinstance(r, rr.BlankRowsByRule)
    assert (r.col, r.pattern, r.where) == ("g", "^B", "after")
    assert rr.blank_rows_by_rule("g", "^B").where == "before"
    assert "where" in _err(rr.blank_rows_by_rule, "g", "^B", "middle")
    assert _err(rr.blank_rows_by_rule, ["g", "v"], "x") == "`col` must be a single column name."
    assert _err(rr.blank_rows_by_rule, "g", 1) == "`pattern` must be a single regular expression."
    df = _blank_df()
    assert rr.rtftable(df, blank_rows=r).blank_rows == [3, 4]
    assert _rows(rr.rtftable(df, blank_rows=r)) == ["A", "A", "B", "<blank>", "B", "<blank>",
                                                    "C"]
    assert rr.rtftable(df, blank_rows=rr.blank_rows_by_rule("g", "^B")).blank_rows == [2, 3]
    assert _attr(rr.set_blank_rows(df, blank_rows=r)) == [3, 4]
    assert rr.as_rtftables(df, blank_rows=r)[0].blank_rows == [3, 4]


# R: FT-TB5911 [FR-TB333] (a factor column has no Python form)
def test_blank_rows_by_rule_pattern_semantics():
    def at(d, pat, where="after"):
        col = next(iter(d))
        return rr.rtftable(d, blank_rows=rr.blank_rows_by_rule(col, pat, where)).blank_rows
    d = {"lab": ["Mean", "Mean (SD)", None, "Median", "n"]}
    assert at(d, "Mea") == [1, 2]
    assert at(d, "^Mean$") == [1]
    assert at(d, "an|n$") == [1, 2, 4, 5]
    assert at(d, ".") == [1, 2, 4, 5]
    assert at(d, "NA") == []
    assert at(d, "None") == []
    assert at(d, r"^\(SD") == []
    num = {"n": [1, 10, 12, 2, None]}
    assert at(num, "^1") == [1, 2, 3]
    assert at(num, "0$") == [2]
    assert at(d, "e") == [i + 1 for i, v in enumerate(d["lab"]) if v and "e" in v]
    assert at(d, "Mean", "before") == [0, 1]


# R: FT-TB5912 [FR-TB339]
def test_blank_rows_by_rule_adding_nothing():
    df = _blank_df()
    none = rr.blank_rows_by_rule("g", "^Z")
    assert rr.rtftable(df, blank_rows=none).blank_rows == []
    assert _rows(rr.rtftable(df, blank_rows=none)) == ["A", "A", "B", "B", "C"]
    assert _resolve_blank_rows(none, ["g", "v"], [list(r) for r in zip(*df.values(),
                                                                     strict=True)]) == []
    assert _attr(rr.set_blank_rows(df, blank_rows=none)) is None
    assert rr.as_rtftables(df, blank_rows=none)[0].blank_rows == []
    assert _resolve_blank_rows(rr.blank_rows_by_rule("g", "."), ["g"], [[None], [None]]) == []
    for w in ("before", "after"):
        assert _resolve_blank_rows(rr.blank_rows_by_rule("g", ".", w), ["g", "v"], []) == []
        assert _resolve_blank_rows(rr.blank_rows_by_rule("g", "", w), ["g", "v"], []) == []
    assert _attr(rr.set_blank_rows((["g", "v"], []),
                                   blank_rows=rr.blank_rows_by_rule("g", "."))) is None
    assert len(rr.rtftable(df, blank_rows=rr.blank_rows_by_rule("g", "^C")).blank_rows) == 1


# ---- set_decimal_split() ------------------------------------------------------------

# R: FT-TB5913 [FR-TB341]
def test_set_decimal_split_stores_the_split_and_changes_only_the_rtf():
    d = {"Item": ["a", "b"], "Mean": ["12.5", "3.25"], "SD": ["1.0", "0.5"]}
    tb = rr.rtftable(d, col_rel_width=[1, 1, 1])
    sp = rr.set_decimal_split(tb, cols=1)
    assert isinstance(sp, rr.RtfTable)
    assert sp.decimal_split["cols"] == [1]
    assert tb.decimal_split is None
    assert sp.rows == tb.rows
    assert _col(sp, "Mean") == ["12.5", "3.25"]
    a, b = dict(vars(sp)), dict(vars(tb))
    a.pop("decimal_split")
    b.pop("decimal_split")
    assert a == b
    assert str(sp) == str(tb)
    r0, r1 = _render(tb), _render(sp)
    assert r1[0] == r0[0]
    assert len(_cx(r0[1])) == 3
    assert _cx(r1[1]) == [3120, 4368, 6240, 9360]
    assert _tx(r1[1]) == ["a", "12", ".5", "1.0"]
    assert _tx(r1[2]) == ["b", "3", ".25", "0.5"]
    assert _render(rr.set_decimal_split(sp, cols=None)) == r0
    assert rr.set_decimal_split(sp, cols=None).decimal_split is None
    ints = {"Item": ["a", "b"], "N": ["12", "345"]}
    assert _render(rr.set_decimal_split(rr.rtftable(ints), cols=1)) == _render(rr.rtftable(ints))


# R: FT-TB5914 [FR-TB349]
def test_set_decimal_split_ratio():
    def mk(v):
        return rr.rtftable({"a": ["x", "y"][:len(v)], "v": v}, col_rel_width=[1, 1])

    def edge(tb):
        return _cx(_render(tb)[1])[1]
    assert inspect.signature(rr.set_decimal_split).parameters["ratio"].default is None
    assert edge(rr.set_decimal_split(mk(["1.5", "2.25"]), cols=1)) == 6552
    assert edge(rr.set_decimal_split(mk(["1000.125", "20.5"]), cols=1)) == 6807
    assert edge(rr.set_decimal_split(mk(["1000.5", "2.125"]), cols=1)) == 6807
    assert rr.set_decimal_split(mk(["1.5"]), cols=1).decimal_split["ratio"] is None
    for v in (["1.5", "2.25"], ["1000.125", "20.5"]):
        assert edge(rr.set_decimal_split(mk(v), cols=1, ratio=0.3)) == 6084
        assert edge(rr.set_decimal_split(mk(v), cols=1, ratio=0.75)) == 8190
    assert rr.set_decimal_split(mk(["1.5"]), cols=1, ratio=0.3).decimal_split["ratio"] == 0.3
    for bad in (0, 1, -0.2, 1.5, float("nan"), "x", [0.2, 0.3]):
        assert _err(rr.set_decimal_split, mk(["1.5"]), cols=1, ratio=bad) == (
            "`ratio` must be a single number strictly between 0 and 1."), bad
    rr.set_decimal_split(mk(["1.5"]), cols=1, ratio=0.001)
    rr.set_decimal_split(mk(["1.5"]), cols=1, ratio=0.999)


# R: FT-TB5915 [FR-TB351]
def test_set_decimal_split_decimal_mark():
    assert inspect.signature(rr.set_decimal_split).parameters["decimal_mark"].default == "."
    d = {"a": ["1,5", "12,25", "1,2,3"]}
    assert rr.set_decimal_split(rr.rtftable(d), cols=0).decimal_split["decimal_mark"] == "."
    assert _render(rr.set_decimal_split(rr.rtftable(d), cols=0)) == _render(rr.rtftable(d))
    sp = rr.set_decimal_split(rr.rtftable(d), cols=0, decimal_mark=",")
    assert sp.decimal_split["decimal_mark"] == ","
    r = _render(sp)
    assert _tx(r[1]) == ["1", ",5"]
    assert _tx(r[2]) == ["12", ",25"]
    assert _tx(r[3]) == ["1", ",2,3"]
    assert _cx(r[2]) == [3744, 9360]
    rd = _render(rr.set_decimal_split(rr.rtftable({"a": ["1.2.3"]}), cols=0))
    assert _tx(rd[1]) == ["1", ".2.3"]
    rm = _render(rr.set_decimal_split(rr.rtftable({"a": ["4::5"]}), cols=0, decimal_mark="::"))
    assert _tx(rm[1]) == ["4", "::5"]
    rp = _render(rr.set_decimal_split(rr.rtftable({"a": ["4|5", "n/a"]}), cols=0,
                                      decimal_mark="|"))
    assert _tx(rp[1]) == ["4", "|5"]
    assert len(_cx(rp[2])) == 1
    for bad in ("", [".", ","], 1):
        assert _err(rr.set_decimal_split, rr.rtftable(d), cols=0, decimal_mark=bad) == (
            "`decimal_mark` must be a single non-empty string."), bad


# R: FT-TB5916 [FR-TB355]
def test_set_decimal_split_max_chars():
    from rtfreporter.decimal_split import split_ratio
    assert inspect.signature(rr.set_decimal_split).parameters["max_chars"].default == 10

    def one(v, **kw):
        tb = rr.set_decimal_split(rr.rtftable({"a": [v]}), cols=0, **kw)
        return _cx(_render(tb)[1])[0]
    assert one("123.123456") == 3120
    assert one("123.123456", max_chars=10) == 3120
    assert one("123.123456", max_chars=9) == 2808
    assert one("12345.123456") == 3900
    assert one("12345.123456", max_chars=float("inf")) == 4011
    assert one("12345.123456", max_chars=12) == 4011
    assert one("12345.123456", max_chars=11.9) == 3900
    assert split_ratio(3, 7, max_chars=10) == pytest.approx(4 / 12)
    assert split_ratio(3, 8, max_chars=10) == pytest.approx(3 / 11)
    assert split_ratio(3, 8, max_chars=11) == pytest.approx(4 / 13)
    assert split_ratio(30, 40, max_chars=float("inf")) == pytest.approx(31 / 72)
    assert split_ratio(30, 40) == pytest.approx(30 / 70)
    assert rr.set_decimal_split(rr.rtftable({"a": ["1.5"]}), cols=0).decimal_split[
        "max_chars"] == 10
    assert rr.set_decimal_split(rr.rtftable({"a": ["1.5"]}), cols=0,
                                max_chars=float("inf")).decimal_split["max_chars"] == float("inf")
    for bad in (0, -1, float("nan"), [1, 2]):
        assert _err(rr.set_decimal_split, rr.rtftable({"a": ["1.5"]}), cols=0,
                    max_chars=bad) == "`max_chars` must be a single positive number (or inf).", bad


# R: FT-TB5917 [FR-TB359]
def test_decimal_split_cell_rule():
    from rtfreporter.decimal_split import split_cells
    x = ["<0.001", ">=1.5", "<=2.5", ">3.5", "~4.5", "+5.5", "-6.5", ".5", "7.5^{a}", "12.0*",
         "5.2%", "100", "1.5.2", "<.", ".", "a1.5", "p<0.05", "n", "-", "3 (4)", ""]
    left, right, split = split_cells(x)
    assert split == [True] * 13 + [False] * 7 + [True]
    assert left[:13] == ["<0", ">=1", "<=2", ">3", "~4", "+5", "-6", "", "7", "12", "5", "100",
                         "1"]
    assert right[:13] == [".001", ".5", ".5", ".5", ".5", ".5", ".5", ".5", ".5^{a}", ".0*",
                          ".2%", "", ".5.2"]
    assert left[13:20] == x[13:20]
    assert right[13:20] == [""] * 7
    assert (left[20], right[20]) == ("", "")
    r = _render(rr.set_decimal_split(rr.rtftable({"a": ["<0.001", "5.2%", "100", "x"]}), cols=0))
    assert _tx(r[1]) == ["<0", ".001"]
    assert _tx(r[2]) == ["5", ".2%"]
    assert _tx(r[3]) == ["100", ""]
    assert _tx(r[4]) == ["x"]


# R: FT-TB5918 [FR-TB360]
def test_decimal_split_free_text_and_empty_cells():
    d = {"a": ["p", "q", "r", "s", "t"], "v": ["3.45", "n (%)", "Placebo", "", None]}
    tb = rr.rtftable(d, col_rel_width=[1, 1])
    plain = _render(tb)
    sp = _render(rr.set_decimal_split(tb, cols=1))
    assert _cx(sp[1]) == [4680, 6552, 9360]
    assert _tx(sp[1]) == ["p", "3", ".45"]
    for i in (2, 3):
        assert len(_cx(sp[i])) == 2
        assert sp[i] == plain[i]
    assert _tx(sp[2]) == ["q", "n (%)"]
    assert _tx(sp[3]) == ["r", "Placebo"]
    for i in (4, 5):
        assert _cx(sp[i]) == [4680, 6552, 9360]
        assert _tx(sp[i])[1:] == ["", ""]
    f = {"a": ["p", "q", "r"], "v": ["n (%)", "", None]}
    assert _render(rr.set_decimal_split(rr.rtftable(f), cols=1)) == _render(rr.rtftable(f))


# R: FT-TB5919 [FR-TB362]
def test_decimal_split_decided_per_page():
    d = {"g": ["a", "b", "c", "d"], "v": ["1.5", "2.25", "10", "20"], "w": ["5", "6", "7.5", "8"]}
    pages = rr.as_rtftables(d, split="rows", split_rows=[2])
    assert len(pages) == 2
    sp = rr.set_decimal_split(pages, cols=["v", "w"])
    r1, r2 = _render(sp[0]), _render(sp[1])
    assert len(_cx(r1[1])) == 4
    assert _tx(r1[1]) == ["a", "1", ".5", "5"]
    assert _tx(r1[2]) == ["b", "2", ".25", "6"]
    assert len(_cx(r2[1])) == 4
    assert _tx(r2[1]) == ["c", "10", "7", ".5"]
    assert _tx(r2[2]) == ["d", "20", "8", ""]
    assert sp[0].decimal_split["cols"] == [1, 2]
    assert sp[1].decimal_split["cols"] == [1, 2]
    d34 = {"g": ["c", "d"], "v": ["10", "20"]}
    none = rr.set_decimal_split(rr.as_rtftables(d34), cols="v")
    assert _render(none[0]) == _render(rr.as_rtftables(d34)[0])


# R: FT-TB5920 [FR-TB365]
def test_decimal_split_several_frames_and_paginate_cols():
    d1 = {"a": ["x"], "v": ["1"]}
    d2 = {"a": ["y"], "v": ["2.5"]}
    r = _render(rr.set_decimal_split(rr.rtftable([d1, d2]), cols="v"))
    rows = [ln for ln in r if len(_cx(ln)) == 3]
    assert len(rows) == 2
    assert _tx(rows[0]) == ["x", "1", ""]
    assert _tx(rows[1]) == ["y", "2", ".5"]
    none = rr.rtftable([d1, {"a": ["z"], "v": ["3"]}])
    assert _render(rr.set_decimal_split(none, cols="v")) == _render(none)
    x = {"P": ["a", "a"], "Q": ["b", "b"], "V1": ["1", "2.5"], "V2": ["3.1", "4"]}
    for t0 in (rr.rtftable(x), rr.rtftable([x, x])):
        pages = rr.paginate_cols(rr.set_decimal_split(t0, cols=[2, 3], ratio=0.3), at=3,
                                 keep=[0, 1])
        assert len(pages) == 2
        assert pages[0].column_names == ["P", "Q", "V1"]
        assert pages[1].column_names == ["P", "Q", "V2"]
        for p in pages:
            assert p.decimal_split["cols"] == [2]
            assert p.decimal_split["ratio"] == 0.3

        def body4(p):
            return [ln for ln in _render(p) if len(_cx(ln)) == 4]
        b1 = body4(pages[0])
        assert _tx(b1[0]) == ["a", "b", "1", ""]
        assert _tx(b1[1]) == ["a", "b", "2", ".5"]
        b2 = body4(pages[1])
        assert _tx(b2[0]) == ["a", "b", "3", ".1"]
        assert _tx(b2[1]) == ["a", "b", "4", ""]


# ---- auto_col_widths() ------------------------------------------------------------

# R: FT-TB5921 [FR-TB370] (partial: see the text_width_in() note)
def test_auto_col_widths_average_character_width():
    sig = inspect.signature(rr.auto_col_widths).parameters
    assert sig["font_size_half_points"].default == 18
    assert sig["font"].default is None
    d = {"a": ["i" * 20], "b": ["W" * 20]}
    for f in ("Courier New", "Courier", "Not A Font", "Times New Roman"):
        assert rr.auto_col_widths(d, font=f) == [2454, 2454], f
    assert rr.auto_col_widths(d, font="Arial") == [2088, 2088]
    assert rr.auto_col_widths(d, font="arial") == [2088, 2088]
    # R's text_width_in() measures Arial per character from the AFM metrics
    # (#740); Python's uses the average width, so R's i-vs-W lines are not
    # ported (reported as a divergence)
    assert rr.auto_col_widths(d, font_size_half_points=12) == [1732, 1732]
    assert rr.auto_col_widths(d, font_size_half_points=18) == [2454, 2454]
    assert rr.auto_col_widths(d, font_size_half_points=36) == [4620, 4620]
    assert rr.auto_col_widths(d, font="Arial", font_size_half_points=36) == [3888, 3888]
    old = rr.rtfreporter_options(font="Arial")
    try:
        assert rr.auto_col_widths(d) == [2088, 2088]
        assert rr.auto_col_widths(d, font=None) == [2088, 2088]
        assert rr.auto_col_widths(d, font="Courier New") == [2454, 2454]
        rr.rtfreporter_options(font="Courier New")
        assert rr.auto_col_widths(d) == [2454, 2454]
    finally:
        rr.rtfreporter_options(**old)


# ---- header_map(), add_cont_label() ------------------------------------------------

# R: FT-TB5922 [FR-TB252] (0-based page / row / cell / from / to)
def test_header_map_of_a_table_or_a_list():
    d = {"p": ["u", "v"], "k": [1, 2]}
    t1 = rr.rtftable(d, col_header=[[rr.col_cell([0, 1], "Top")], ["p", "k"]])
    t2 = rr.rtftable(d, col_header=["P", "K"])
    one = rr.header_map(t1)
    assert [r["page"] for r in one] == [0, 0, 0]
    assert [r["row"] for r in one] == [0, 1, 1]
    assert [r["cell"] for r in one] == [0, 0, 1]
    assert [r["from"] for r in one] == [0, 0, 1]
    assert [r["to"] for r in one] == [1, 0, 1]
    assert [r["text"] for r in one] == ["Top", "p", "k"]
    assert all(r["name"] is None for r in one)
    assert rr.header_map([t1]) == one
    t1.name, t2.name = "A", "B"
    both = rr.header_map([t1, t2])
    assert [r["page"] for r in both] == [0, 0, 0, 1, 1]
    assert [r["name"] for r in both] == ["A", "A", "A", "B", "B"]
    assert [r["text"] for r in both] == ["Top", "p", "k", "P", "K"]
    assert [r["row"] for r in both] == [0, 1, 1, 0, 0]
    pages = rr.as_rtftables({"g": ["a", "b"], "v": [1, 2]}, split="rows", split_rows=[1],
                            col_header=["G", "V"])
    hp = rr.header_map(pages)
    assert [r["page"] for r in hp] == [0, 0, 1, 1]
    assert [r["text"] for r in hp] == ["G", "V", "G", "V"]


# R: FT-TB5923 [FR-TB260] (R's factor column and row names have no Python form)
def test_add_cont_label_prepends_one_row():
    df = {"g": ["B", "B"], "n": [3.0, 4.0], "i": [1, 2], "l": [True, False], "s": ["x", "y"]}
    out = rr.add_cont_label(df, "Group B")
    assert len(out.rows) == 3
    assert out.column_names == list(df)
    assert _col(out, "g") == ["Group B (Cont.)", "B", "B"]
    assert _col(out, "s") == ["", "x", "y"]
    assert _col(out, "n") == [None, 3.0, 4.0]
    assert _col(out, "i") == [None, 1, 2]
    assert _col(out, "l") == [None, True, False]
    assert _col(out, "n")[1:] == df["n"]
    assert _col(rr.add_cont_label(df, "B", cont_label=" (cont'd)"), "g")[0] == "B (cont'd)"
    assert _col(rr.add_cont_label(df, "B", cont_label=""), "g")[0] == "B"
    by_idx = rr.add_cont_label(df, "Lbl", col=4)
    assert _col(by_idx, "s") == ["Lbl (Cont.)", "x", "y"]
    assert _col(by_idx, "g") == ["", "B", "B"]
    assert rr.add_cont_label(df, "Lbl", col="s").rows == by_idx.rows
    assert _err(rr.add_cont_label, df, "B", col="nope") == "`col` 'nope' not found in `data`."
    assert _err(rr.add_cont_label, df, "B", col=8) == "`col` index 8 out of range (0..4)."
    assert _err(rr.add_cont_label, df, ["A", "B"]) == "`label` must be a single string."


# ---- set_col_header(), add_header_row() ---------------------------------------------

# R: FT-TB5924 [FR-TB212]
def test_set_col_header_replaces_the_whole_header():
    d = {"x": ["q", "q"], "soc": ["S1", "S1"], "pt": ["a", "b"], "n": ["1", "2"], "m": ["3", "4"]}
    pg = rr.as_rtftables(d, drop_cols="x", stub=rr.stub_spec(["soc", "pt"]))[0]
    assert pg.column_names == ["soc / pt", "n", "m"]
    old = rr.set_col_header(pg, [rr.col_cell([1, 2], "Old")], ["L", "N", "M"])
    assert len(old.col_header) == 2
    new = rr.set_col_header(old, ["Lab", "N2", "M2"])
    assert isinstance(new, rr.RtfTable)
    assert _hdr(new) == [["Lab", "N2", "M2"]]
    assert new.rows == pg.rows
    r = _render(new)
    assert _tx(r[0]) == ["Lab", "N2", "M2"]
    assert _tx(r[2])[-2:] == ["1", "3"]
    by_pos = rr.set_col_header(pg, [rr.col_cell([1, 2], "S")], ["Lab", "N", "M"])
    by_name = rr.set_col_header(pg, [rr.col_cell(["n", "m"], "S")], ["Lab", "N", "M"])
    assert _hdr(by_name) == _hdr(by_pos)
    assert _hdr(by_pos)[0][1] == (1, 2, "S")
    first = rr.set_col_header(pg, [rr.col_cell("soc / pt", "First")])
    assert _hdr(first)[0][0] == (0, 0, "First")
    assert _hdr(rr.set_col_header(pg, [rr.col_cell(0, "First")])) == _hdr(first)
    for nm in ("x", "soc"):
        assert f'`pos` column name "{nm}" not found in data columns.' in _err(
            rr.set_col_header, pg, [rr.col_cell(nm, "X")])
    assert "`pos` 3-3 outside data column range 0..2." in _err(
        rr.set_col_header, pg, [rr.col_cell(3, "X")])


# R: FT-TB5925 [FR-TB213]
def test_set_col_header_row_forms():
    t3 = rr.rtftable({"A": ["1"], "B": ["2"], "C": ["3"]})
    assert _hdr(rr.set_col_header(t3, ["a", "b", "c"])) == [["a", "b", "c"]]
    sp = rr.set_col_header(t3, [rr.col_cell([1, 2], "Top")])
    assert _hdr(sp) == [[(0, 0, ""), (1, 2, "Top")]]
    pre = rr.set_col_header(t3, rr.rtf_col_header([rr.col_cell([0, 2], "All")], ["a", "b", "c"]))
    assert _hdr(pre) == [[(0, 2, "All")], ["a", "b", "c"]]
    three = rr.set_col_header(t3, [rr.col_cell([0, 2], "Study")], [rr.col_cell([1, 2], "Arm")],
                              ["a", "b", "c"])
    h = _hdr(three)
    assert len(h) == 3
    assert h[0][0][2] == "Study"
    assert h[1][1][2] == "Arm"
    assert h[2] == ["a", "b", "c"]
    two = rr.set_col_header(t3, ["t1", "t2", "t3"], ["b1", "b2", "b3"])
    assert _hdr(two) == [["t1", "t2", "t3"], ["b1", "b2", "b3"]]
    r = _render(two)
    assert _tx(r[0]) == ["t1", "t2", "t3"]
    assert _tx(r[1]) == ["b1", "b2", "b3"]
    assert _tx(r[2]) == ["1", "2", "3"]
    r3 = _render(three)
    assert _tx(r3[0]) == ["Study"]
    assert _tx(r3[1]) == ["", "Arm"]
    assert _tx(r3[2]) == ["a", "b", "c"]


# R: FT-TB5926 [FR-TB216]
def test_col_cell_pos_forms_and_selector_errors():
    d = (["lab", "T1__n", "T1__p", "T2__n", "T2__p"], [["x", "1", "2", "3", "4"]])
    tb = rr.rtftable(d)
    lab = ["l", "n", "p", "n", "p"]

    def cells(pos):
        return _hdr(rr.set_col_header(tb, [rr.col_cell(pos, "S")], lab))[0]
    assert cells("T2__n")[1] == (3, 3, "S")
    assert cells(3)[1] == (3, 3, "S")
    assert cells(["T1__n", "T2__n"])[1] == (1, 3, "S")
    assert cells([1, 3])[1] == (1, 3, "S")
    assert cells([1.0, 2.0])[1] == (1, 2, "S")
    assert cells(rr.col_key("T1", sep="__", part=0))[1] == (1, 2, "S")
    assert cells(lambda nm: [n.startswith("T2") for n in nm])[1] == (3, 4, "S")
    assert cells(lambda nm: [n in ("T1__p", "T2__n") for n in nm])[1] == (2, 3, "S")
    assert 'col_key("zzz") matched no data columns.' in _err(
        rr.set_col_header, tb, [rr.col_cell(rr.col_key("zzz", sep="__", part=0), "S")], lab)
    assert ('col_key("n") matched non-adjacent data columns (1, 3); a header cell can only span '
            'a contiguous range.') in _err(
        rr.set_col_header, tb, [rr.col_cell(rr.col_key("n", sep="__", part=1), "S")], lab)
    assert ("matched non-adjacent data columns (0, 4); a header cell can only span a "
            "contiguous range.") in _err(
        rr.set_col_header, tb, [rr.col_cell(lambda nm: [n in ("lab", "T2__p") for n in nm],
                                             "S")], lab)
    assert "matched no data columns." in _err(
        rr.set_col_header, tb, [rr.col_cell(lambda nm: [False] * len(nm), "S")], lab)


def _period_pages(**kw):
    d = {"period": ["P1", "P1", "P2", "P2"], "lab": ["x", "y", "z", "w"], "v1": ["1"] * 4,
         "v2": ["2"] * 4}
    return rr.as_rtftables(d, split="by_value", group_col="period", drop_cols="period", **kw)


# R: FT-TB5927 [FR-TB222]
def test_set_col_header_values_fill():
    pg = _period_pages()
    assert [p.name for p in pg] == ["P1", "P2"]
    hh = rr.rtf_col_header([rr.col_cell([1, 2], "Grp (N={n}) {{lit}}")], ["Lab", "a {x}", "b"])
    vals = [{"group": "P2", "n": 20, "x": "X2"}, {"group": "P1", "n": 10, "x": "X1"}]
    out = rr.set_col_header(pg, hh, values=vals)
    assert [p.name for p in out] == ["P1", "P2"]
    assert _hdr(out[0])[0][1] == (1, 2, "Grp (N=10) {lit}")
    assert _hdr(out[1])[0][1] == (1, 2, "Grp (N=20) {lit}")
    assert _hdr(out[0])[1] == ["Lab", "a X1", "b"]
    assert _hdr(out[1])[1] == ["Lab", "a X2", "b"]
    tok = ["PAGE", "TOTAL_PAGES", "BOOK_PAGE", "AUTO_PAGE", "AUTO_TOTAL_PAGES", "PROGRAM",
           "PROGRAM_FULL", "DATETIME"]
    toks = " ".join("{" + t + "}" for t in tok)
    hh2 = rr.rtf_col_header([rr.col_cell([1, 2], "N={n} " + toks)], ["Lab", "a", "b"])
    o2 = rr.set_col_header(pg, hh2, values=[{k: v[k] for k in ("group", "n")} for v in vals])
    assert _hdr(o2[0])[0][1][2] == "N=10 " + toks
    assert "no value for `{x}`" in _err(
        rr.set_col_header, pg, hh, values=[{k: v[k] for k in ("group", "n")} for v in vals])
    assert "`values` row 2 matched no page: P3." in _err(
        rr.set_col_header, pg, hh, values=vals + [{"group": "P3", "n": 1, "x": "z"}])
    assert '`values` has no row for page 1 ("P2").' in _err(
        rr.set_col_header, pg, hh, values=vals[1:])


# R: FT-TB5928 [FR-TB223] (by = "name" matches R's unique list names; a
# Python page's .name is its base name: docs/r-differences.md, so it is not ported)
def test_set_col_header_by_axes():
    d = {"period": ["P1", "P1", "P2", "P2"], "pg": ["1", "2", "1", "2"],
         "lab": ["x", "y", "z", "w"], "v1": ["1"] * 4, "v2": ["2"] * 4}
    pg = rr.as_rtftables(d, split="by_value", group_col="period", page_by="pg",
                         drop_cols=["pg", "period"])
    hh = rr.rtf_col_header([rr.col_cell([1, 2], "N={n}")], ["Lab", "a", "b"])

    def lab(o):
        return [_hdr(p)[0][1][2] for p in o]
    g = [{"group": "P2", "n": 20}, {"group": "P1", "n": 10}]
    assert lab(rr.set_col_header(pg, hh, values=g)) == ["N=10", "N=10", "N=20", "N=20"]
    assert lab(rr.set_col_header(pg, hh, values=g, by="group")) == ["N=10", "N=10", "N=20",
                                                                     "N=20"]
    r = [{"rows": "2", "n": 2}, {"rows": "1", "n": 1}]
    assert lab(rr.set_col_header(pg, hh, values=r, by="rows")) == ["N=1", "N=2", "N=1", "N=2"]
    gr = [{"group": "P1", "rows": "1", "n": 1}, {"group": "P2", "rows": "1", "n": 2},
          {"group": "P1", "rows": "2", "n": 3}, {"group": "P2", "rows": "2", "n": 4}]
    assert lab(rr.set_col_header(pg, hh, values=gr, by=["group", "rows"])) == [
        "N=1", "N=3", "N=2", "N=4"]
    assert lab(rr.set_col_header(pg, hh, values=gr, by=["rows", "group"])) == [
        "N=1", "N=3", "N=2", "N=4"]
    assert "`values` has no key column `rows`." in _err(rr.set_col_header, pg, hh, values=g,
                                                         by="rows")
    assert '`by`: "zzz" is not a page axis (group, rows, name).' in _err(
        rr.set_col_header, pg, hh, values=[{"zzz": "a", "n": 1}], by="zzz")


# R: FT-TB5929 [FR-TB227]
def test_set_col_header_on_a_list_and_several_frames():
    d = {"g": ["a", "a", "b"], "v": ["1", "2", "3"]}
    pg = rr.as_rtftables(d, split="by_value", group_col="g")
    out = rr.set_col_header(pg, ["G", "V"])
    assert isinstance(out, list)
    assert [p.name for p in out] == ["a", "b"]
    for p in out:
        assert isinstance(p, rr.RtfTable)
        assert _hdr(p) == [["G", "V"]]
    assert _col(out[0], "v") == ["1", "2"]
    assert _col(out[1], "v") == ["3"]
    two = rr.set_col_header(pg, [rr.col_cell([0, 1], "Top")], ["G", "V"])
    assert _hdr(two[0]) == _hdr(two[1])
    assert len(two[0].col_header) == 2
    un = rr.set_col_header([rr.rtftable(d), rr.rtftable(d)], ["G", "V"])
    assert [p.name for p in un] == [None, None]
    d1 = {"Item": ["Age"], "A": ["1"], "B": ["3"]}
    d2 = {"Item": ["Sex"], "A": ["2"], "B": ["4"]}
    m = rr.set_col_header(rr.rtftable([d1, d2]), ["i1", "p1", "d1"], ["i2", "p2", "d2"])
    assert len(m.col_header_list) == 2
    for h in m.col_header_list:
        assert [x.labels for x in h] == [["i1", "p1", "d1"], ["i2", "p2", "d2"]]
    texts = [_tx(ln) for ln in _render(m)]
    assert texts.count(["i1", "p1", "d1"]) == 2
    assert texts.count(["i2", "p2", "d2"]) == 2


# R: FT-TB5930 [FR-TB232 FR-TB233]
def test_add_header_row_forms_and_position():
    t3 = rr.rtftable({"a": ["1"], "b": ["2"], "c": ["3"]})
    top = rr.add_header_row(t3, ["A", "B", "C"])
    assert _hdr(top) == [["A", "B", "C"], ["a", "b", "c"]]
    assert _hdr(rr.add_header_row(t3, ["A", "B", "C"], position="top")) == _hdr(top)
    bot = rr.add_header_row(t3, ["A", "B", "C"], position="bottom")
    assert _hdr(bot) == [["a", "b", "c"], ["A", "B", "C"]]
    named = rr.add_header_row(t3, {"c": "C2", "a": "A2"})
    assert _hdr(named)[0] == ["A2", "b", "C2"]
    sp = rr.add_header_row(t3, [rr.col_cell([1, 2], "Span")])
    assert _hdr(sp)[0] == [(0, 0, ""), (1, 2, "Span")]
    assert _hdr(sp)[1] == ["a", "b", "c"]
    both = rr.add_header_row(rr.add_header_row(t3, ["T1", "T2", "T3"]), ["B1", "B2", "B3"],
                             position="bottom")
    assert _hdr(both) == [["T1", "T2", "T3"], ["a", "b", "c"], ["B1", "B2", "B3"]]
    r = _render(both)
    assert [_tx(x) for x in r[:4]] == [["T1", "T2", "T3"], ["a", "b", "c"], ["B1", "B2", "B3"],
                                      ["1", "2", "3"]]
    own = rr.set_col_header(t3, ["x", "y", "z"])
    assert _hdr(rr.add_header_row(own, ["A", "B", "C"])) == [["A", "B", "C"], ["x", "y", "z"]]
    assert _hdr(rr.add_header_row(own, ["A", "B", "C"], position="bottom")) == [
        ["x", "y", "z"], ["A", "B", "C"]]
    assert "position" in _err(rr.add_header_row, t3, ["A", "B", "C"], position="middle")
    assert "has 2 labels but the table has 3 columns" in _err(rr.add_header_row, t3, ["A", "B"])
    assert 'unknown column name "zz"' in _err(rr.add_header_row, t3, {"zz": "A"})


# ---- stub_cols(), stub_spec() --------------------------------------------------------

def _p(k, n=4):
    return NB * (n * k)


def _strip(v):
    return v.lstrip(NB)


def _c0(frame):
    return [r[0] for r in frame.rows]


# R: FT-TB5931 [FR-TB195] (stub_src is 0-based)
def test_stub_label_rows_per_run():
    d = {"a": ["A", "A", "A", "B", "B", "A"], "b": ["b1", "b1", "b2", "b2", "b2", "b2"],
         "leaf": ["x", "y", "z", "w", "v", "u"], "n": [1, 2, 3, 4, 5, 6]}
    out = rr.stub_cols(d, vars=["a", "b", "leaf"])
    assert _c0(out) == ["A", _p(1) + "b1", _p(2) + "x", _p(2) + "y", _p(1) + "b2", _p(2) + "z",
                        "B", _p(1) + "b2", _p(2) + "w", _p(2) + "v",
                        "A", _p(1) + "b2", _p(2) + "u"]
    assert _col(out, "n") == [None, None, 1, 2, None, 3, None, None, 4, 5, None, None, 6]
    assert out.stub_src == [None, None, 0, 1, None, 2, None, None, 3, 4, None, None, 5]
    lab = [_strip(v) for v in _c0(out)]
    assert lab.count("A") == 2
    assert lab.count("b2") == 3
    assert lab.count("B") == 1
    d4 = {"a": ["A"], "b": ["B"], "c": ["C"], "leaf": ["x"], "n": ["1"]}
    o4 = rr.stub_cols(d4, vars=["a", "b", "c", "leaf"], indent=2)
    assert _c0(o4) == ["A", NB * 2 + "B", NB * 4 + "C", NB * 6 + "x"]
    assert _col(o4, "n") == [None, None, None, "1"]
    d2 = {"a": ["A", "A", "B"], "b": ["b1", "b1", "b1"], "leaf": ["x", "y", "z"]}
    o2 = rr.stub_cols(d2, vars=["a", "b", "leaf"])
    assert [_strip(v) for v in _c0(o2)] == ["A", "b1", "x", "y", "B", "b1", "z"]


# R: FT-TB5932 [FR-TB199]
def test_stub_group_summary_modes():
    d = {"a": ["A", "A", "A", "B"], "b": ["b1", "b1", "", "b2"], "leaf": ["x", "b1", "A", None],
         "n": ["1", "2", "3", "4"]}
    v = ["a", "b", "leaf"]
    par = rr.stub_cols(d, vars=v, group_summary="parent")
    assert _c0(par) == ["A", _p(1) + "b1", _p(2) + "x", "B", _p(1) + "b2", _p(2) + ""]
    assert _col(par, "n") == ["3", "2", "1", None, None, "4"]
    emp = rr.stub_cols(d, vars=v, group_summary="empty")
    assert _c0(emp) == ["A", _p(1) + "b1", _p(2) + "x", _p(2) + "b1", _p(1) + "A", "B",
                        _p(1) + "b2"]
    assert _col(emp, "n") == [None, None, "1", "2", "3", None, "4"]
    al = rr.stub_cols(d, vars=v, group_summary="all")
    assert _c0(al) == ["A", _p(1) + "b1", _p(2) + "x", "B", _p(1) + "b2"]
    assert _col(al, "n") == ["3", "2", "1", None, "4"]
    assert al.stub_src == [2, 1, 0, None, 3]
    for gs in (["empty", "parent"], ["parent", "empty"]):
        assert rr.stub_cols(d, vars=v, group_summary=gs).rows == al.rows
    none = rr.stub_cols(d, vars=v, group_summary="none")
    assert rr.stub_cols(d, vars=v, group_summary=None).rows == none.rows
    assert rr.stub_cols(d, vars=v, group_summary=[]).rows == none.rows
    assert len(none.rows) == 8
    assert _col(none, "n") == [None, None, "1", "2", "3", None, None, "4"]
    assert _err(rr.stub_cols, d, vars=v, group_summary="bogus").endswith("got: bogus")


# R: FT-TB5933 [FR-TB200]
def test_stub_layout_merged_or_columns():
    pd = pytest.importorskip("pandas")
    d = {"v": ["1", "2", "3"], "group": ["A", "A", "B"], "label": ["x", "y", "z"]}
    assert inspect.signature(rr.stub_cols).parameters["layout"].default == "merged"
    mer = rr.stub_cols(d, vars=["group", "label"])
    assert mer.column_names == ["group / label", "v"]
    assert _c0(mer) == ["A", _p(1) + "x", _p(1) + "y", "B", _p(1) + "z"]
    assert rr.stub_cols(d, vars=["group", "label"], layout="merged").rows == mer.rows
    col = rr.stub_cols(d, vars=["group", "label"], layout="columns")
    assert col.column_names == ["v", "group", "label"]
    assert len(col.rows) == 5
    assert _col(col, "group") == ["A", None, None, "B", None]
    assert _col(col, "label") == [None, _p(1) + "x", _p(1) + "y", None, _p(1) + "z"]
    assert _col(col, "v") == [None, "1", "2", None, "3"]
    d2 = {"group": ["A", "A"], "label": ["x", "y"], "v": ["1", "2"]}
    assert rr.stub_cols(d2, ["group", "label"], layout="columns").column_names == [
        "group", "label", "v"]
    c2 = rr.stub_cols(d2, ["group", "label"], layout="columns", indent=2)
    assert _col(c2, "label")[1] == NB * 2 + "x"
    lab = pd.DataFrame(d2)
    lab.attrs["labels"] = {"group": "Group"}
    pg = rr.as_rtftables(lab, stub=rr.stub_spec(["group", "label"], layout="columns"))[0]
    assert _hdr(pg) == [["Group", "label", "v"]]
    assert '`label_span` applies to layout = "merged" only' in _err(
        rr.stub_cols, d2, ["group", "label"], layout="columns", label_span=True)
    assert "`label` names the merged stub column" in _err(
        rr.stub_cols, d2, ["group", "label"], layout="columns", label="L")


# R: FT-TB5934 [FR-TB201] (label_rows / stub_src are 0-based)
def test_stub_label_span():
    d = {"g": ["G1", "G1", "G2"], "l": ["G1", "p", "q"], "n": ["1", "2", "3"]}
    assert inspect.signature(rr.stub_cols).parameters["label_span"].default is False
    assert not rr.stub_cols(d, ["g", "l"]).label_rows
    out = rr.stub_cols(d, ["g", "l"], label_span=True)
    assert out.stub_src == [0, 1, None, 2]
    assert out.label_rows == [2]
    r = _render(rr.rtftable(out))
    assert [len(_cx(x)) for x in r] == [2, 2, 2, 1, 2]
    assert _cx(r[3]) == [9360]
    assert _tx(r[3]) == ["G2"]
    assert len(_cx(r[1])) == 2
    r0 = _render(rr.rtftable(out, read_attributes=False))
    assert [len(_cx(x)) for x in r0] == [2] * 5
    pg = rr.as_rtftables(d, stub=rr.stub_spec(["g", "l"], label_span=True))[0]
    assert [len(_cx(x)) for x in _render(pg)] == [2, 2, 2, 1, 2]
    nf = rr.stub_cols(d, ["g", "l"], label_span=True, group_summary="none")
    assert nf.label_rows == [0, 3]
    assert _err(rr.stub_cols, d, ["g", "l"], label_span=None) == (
        "`label_span` must be True or False.")


# R: FT-TB5935 [FR-TB202] (R's per-column label attributes ride pandas attrs
# into as_rtftables(); a Frame carries no labels)
def test_stub_keeps_labels_zero_rows_and_stub_src():
    pd = pytest.importorskip("pandas")
    d = {"g": ["G1", "G1"], "l": ["p", "q"], "n": ["1", "2"]}
    for lay in ("merged", "columns"):
        assert rr.stub_cols(d, ["g", "l"], layout=lay).stub_src == [None, 0, 1]
    lab = pd.DataFrame(d)
    lab.attrs["labels"] = {"n": "N label", "g": "Group"}
    assert _hdr(rr.as_rtftables(lab, stub=rr.stub_spec(["g", "l"]))[0]) == [
        ["Group / l", "N label"]]
    assert rr.stub_cols(lab, ["g", "l"]).column_names == ["Group / l", "n"]
    z = rr.stub_cols((["g", "l", "n"], []), ["g", "l"])
    assert (len(z.rows), len(z.column_names)) == (0, 2)
    assert z.column_names == ["g / l", "n"]
    assert z.stub_src == []
    zc = rr.stub_cols((["g", "l", "n"], []), ["g", "l"], layout="columns")
    assert zc.column_names == ["g", "l", "n"]
    assert len(zc.rows) == 0
    assert zc.stub_src == []
    assert rr.stub_cols(d, "l").stub_src == [0, 1]


# R: FT-TB5936 [FR-TB207]
def test_stub_spec_carries_every_setting():
    sp = rr.stub_spec(["a", "b"], label="Lab", indent=2, group_summary="all", layout="merged",
                      label_span=True)
    assert isinstance(sp, rr.StubSpec)
    assert (sp.vars, sp.label, sp.indent, sp.group_summary, sp.layout, sp.label_span) == (
        ["a", "b"], "Lab", 2, "all", "merged", True)
    assert list(inspect.signature(rr.stub_spec).parameters) == [
        "vars", "label", "indent", "group_summary", "layout", "label_span"]
    d = {"a": ["A", "A", "B"], "b": ["A", "x", "y"], "n": ["1", "2", "3"]}
    pg = rr.as_rtftables(d, stub=sp)[0]
    ref = rr.stub_cols(d, vars=["a", "b"], label="Lab", indent=2, group_summary="all",
                       layout="merged", label_span=True)
    assert pg.column_names == ["Lab", "n"]
    assert _col(pg, "Lab") == _c0(ref)
    assert _col(pg, "n") == _col(ref, "n")
    assert _col(pg, "Lab")[1] == NB * 2 + "x"
    assert len(pg.rows) == 4
    assert [len(_cx(x)) for x in _render(pg)] == [2, 2, 2, 1, 2]
    sc = rr.stub_spec(["a", "b"], layout="columns", indent=1, group_summary="none")
    pc = rr.as_rtftables(d, stub=sc)[0]
    assert pc.column_names == ["a", "b", "n"]
    assert _col(pc, "b")[1] == NB + "A"
    assert len(pc.rows) == 5


# R: FT-TB5937 [FR-TB211]
def test_print_stub_spec():
    plain = str(rr.stub_spec(["SOC", "PT"])).split("\n")
    assert plain[0] == "<rtf_stub_spec>"
    assert re.search("vars +: SOC, PT", plain[1])
    assert re.search("layout +: merged", plain[2])
    assert re.search("indent +: 4", plain[3])
    assert len(plain) == 4
    full = str(rr.stub_spec(["SOC", "PT"], label="Term", indent=2, layout="merged",
                            label_span=True)).split("\n")
    assert re.search("indent +: 2", full[3])
    assert re.search("label +: Term", full[4])
    assert re.search("label_span +: TRUE", full[5])
    assert len(full) == 6
    only = str(rr.stub_spec(["SOC", "PT"], label="Term")).split("\n")
    assert len(only) == 5
    assert re.search("label +: Term", only[4])
    assert not any("label_span" in x for x in only)
    cols = str(rr.stub_spec(["SOC"], layout="columns", indent=0)).split("\n")
    assert re.search("vars +: SOC", cols[1])
    assert re.search("layout +: columns", cols[2])
    assert re.search("indent +: 0", cols[3])
    assert len(cols) == 4


# ---- paginate_cols() ----------------------------------------------------------------

def _pc_df():
    return {"P": ["a", "b"], "A_n": ["1", "2"], "A_m": ["3", "4"], "B_n": ["5", "6"],
            "B_m": ["7", "8"]}


def _pc_hdr():
    return [[rr.col_cell([1, 2], "Alpha"), rr.col_cell([3, 4], "Beta")],
            ["P", "n", "m", "n", "m"]]


def _pc_names(pages):
    return [p.column_names for p in pages]


# R: FT-TB5938 [FR-TB271] (`at` is the 0-based first column of the next block)
def test_paginate_cols_cuts_built_pages():
    tb = rr.rtftable(_pc_df(), col_header=_pc_hdr(),
                     column_widths_twips=[1000, 1100, 1200, 1300, 1400],
                     col_spec=[{"col": 0, "bold": True}, {"col": 2, "align": "right"},
                               {"col": 4, "italic": True}],
                     cell_styles=[{"bold": [None, True, None, None, True]}, None],
                     blank_rows=[0])
    pg = rr.paginate_cols(tb, at=3, fit=False)
    assert isinstance(pg, list)
    assert len(pg) == 2
    assert all(isinstance(p, rr.RtfTable) for p in pg)
    assert _pc_names(pg) == [["P", "A_n", "A_m"], ["P", "B_n", "B_m"]]
    assert _col(pg[1], "P") == ["a", "b"]
    assert _hdr(pg[0]) == [[(0, 0, ""), (1, 2, "Alpha")], ["P", "n", "m"]]
    assert _hdr(pg[1]) == [[(0, 0, ""), (1, 2, "Beta")], ["P", "n", "m"]]
    assert pg[0].column_widths_twips == [1000, 1100, 1200]
    assert pg[1].column_widths_twips == [1000, 1300, 1400]

    def spec(p, f):
        return [getattr(s, f) for s in p.col_spec]
    assert spec(pg[0], "align") == ["left", "center", "right"]
    assert spec(pg[1], "align") == ["left", "center", "center"]
    assert spec(pg[0], "bold") == [True, False, False]
    assert spec(pg[1], "bold") == [True, False, False]
    assert spec(pg[0], "italic") == [False, False, False]
    assert spec(pg[1], "italic") == [False, False, True]
    assert pg[0].cell_styles[0]["bold"] == [None, True, None]
    assert pg[1].cell_styles[0]["bold"] == [None, None, True]
    assert pg[0].cell_styles[1] is None
    assert pg[1].cell_styles[1] is None
    assert pg[0].row_title == [0]
    assert pg[1].row_title == [0]
    assert pg[0].blank_rows == tb.blank_rows
    assert pg[1].blank_rows == tb.blank_rows
    t2 = rr.rtftable(_pc_df(), row_title=[0, 1])
    p2 = rr.paginate_cols(t2, at=3, fit=False)
    assert _pc_names(p2) == [["P", "A_n", "A_m"], ["P", "A_n", "B_n", "B_m"]]
    assert p2[1].row_title == [0, 1]
    p3 = rr.paginate_cols(t2, at=3, fit=False, keep=0)
    assert _pc_names(p3) == [["P", "A_n", "A_m"], ["P", "B_n", "B_m"]]
    r = _render(pg[1], 3700)
    assert _cx(r[-1]) == [1000, 2300, 3700]


# R: FT-TB5939 [FR-TB274] (positions 0-based; a list's pages keep their base
# name, R's "...n" tails: docs/r-differences.md)
def test_paginate_cols_cut_by_forms():
    d = _pc_df()

    def names(**kw):
        return _pc_names(rr.paginate_cols(rr.rtftable(kw.pop("data", d)), fit=False, **kw))
    two = [["P", "A_n", "A_m"], ["P", "B_n", "B_m"]]
    assert names(cut_by=[[1, 2], [3, 4]]) == two
    assert names(cut_by=[["A_n", "A_m"], "B_n"]) == [["P", "A_n", "A_m"], ["P", "B_n"]]
    assert names(cut_by="_") == two
    d2 = {k: d[k] for k in ["P", "A_n", "B_n", "A_m", "B_m"]}
    assert names(data=d2, cut_by="_") == [["P", "A_n"], ["P", "B_n"], ["P", "A_m"],
                                          ["P", "B_m"]]
    assert names(cut_by=["k", "a", "a", "b", "b"]) == two
    assert names(cut_by=["k", "a", "b", "b", "a"]) == [["P", "A_n"], ["P", "A_m", "B_n"],
                                                       ["P", "B_m"]]
    assert names(cut_by=["a", "a", "a", "b", "b"]) == two
    assert names(cut_by="_", keep=[]) == [["P"], ["A_n", "A_m"], ["B_n", "B_m"]]
    assert _err(rr.paginate_cols, rr.rtftable(d), cut_by=["a", "b"]) == (
        "`cut_by` must be a list of column blocks, a single separator found in the column "
        "names, or one key per column (5).")
    a, b = rr.rtftable(d), rr.rtftable(d)
    a.name, b.name = "a", "b"
    out = rr.paginate_cols([a, b], cut_by="_", fit=False)
    assert [p.name for p in out] == ["a", "b", "a", "b"]
    assert _pc_names(out) == [two[0], two[0], two[1], two[1]]


# R: FT-TB5940 [FR-TB281]
def test_paginate_cols_col_header():
    d = _pc_df()
    lab = rr.paginate_cols(rr.rtftable(d), at=3, fit=False, col_header=["Lbl", "a", "b", "c", "d"])
    assert _hdr(lab[0]) == [["Lbl", "a", "b"]]
    assert _hdr(lab[1]) == [["Lbl", "c", "d"]]
    span = [[rr.col_cell([1, 3], "Wide")], ["Lbl", "a", "b", "c", "d"]]
    sp = rr.paginate_cols(rr.rtftable(d), at=3, fit=False, col_header=span)
    assert _hdr(sp[0]) == [[(0, 0, ""), (1, 2, "Wide")], ["Lbl", "a", "b"]]
    assert _hdr(sp[1]) == [[(0, 0, ""), (1, 1, "Wide"), (2, 2, "")], ["Lbl", "c", "d"]]
    own = rr.paginate_cols(rr.rtftable(d, col_header=_pc_hdr()), at=3, fit=False)
    assert _hdr(own[0]) == [[(0, 0, ""), (1, 2, "Alpha")], ["P", "n", "m"]]
    assert _hdr(own[1]) == [[(0, 0, ""), (1, 2, "Beta")], ["P", "n", "m"]]
    rep = rr.paginate_cols(rr.rtftable(d, col_header=_pc_hdr()), at=3, fit=False,
                           col_header=["Lbl", "a", "b", "c", "d"])
    assert _hdr(rep[0]) == [["Lbl", "a", "b"]]
    w = {"P": ["x"], "A____n": ["1"], "A____m": ["2"], "B____n": ["3"], "B____m": ["4"]}
    nm = rr.paginate_cols(rr.rtftable(w), cut_by="____", col_header="names", fit=False)
    assert len(nm) == 2
    assert _hdr(nm[0]) == [[(0, 0, ""), (1, 2, "A")], ["P", "n", "m"]]
    assert _hdr(nm[1]) == [[(0, 0, ""), (1, 2, "B")], ["P", "n", "m"]]
    assert not rr.paginate_cols(rr.rtftable(w), cut_by="____", fit=False)[0].col_header_given
    assert _err(rr.paginate_cols, rr.rtftable(w), at=3, col_header="names") == (
        '`col_header = "names"` needs `cut_by` to be the separator in the column names '
        '(e.g. cut_by = "____").')


# R: FT-TB5941 [FR-TB251] (0-based page / row / cell / from / to; a page's
# name is its base name, R's "...n" tails: docs/r-differences.md)
def test_header_map_columns_and_cells():
    d = {"period": ["P1", "P1", "P2"], "pg": ["1", "2", "1"], "lab": ["x", "y", "z"],
         "v1": ["1"] * 3, "v2": ["2"] * 3}
    pages = rr.as_rtftables(d, split="by_value", group_col="period", page_by="pg",
                            drop_cols=["pg", "period"])
    assert [p.name for p in pages] == ["P1", "P1", "P2"]
    pages = rr.set_col_header(pages, [rr.col_cell([1, 2], "Grp")], ["Lab", "a", "b"])
    hm = rr.header_map(pages)
    assert isinstance(hm, list)
    assert list(hm[0]) == ["page", "name", "group", "rows", "row", "cell", "from", "to", "text"]
    assert len(hm) == 15
    first = [r for r in hm if r["page"] == 0]
    assert [r["name"] for r in first] == ["P1"] * 5
    assert [r["group"] for r in first] == ["P1"] * 5
    assert [r["rows"] for r in first] == ["1"] * 5
    assert [r["row"] for r in first] == [0, 0, 1, 1, 1]
    assert [r["cell"] for r in first] == [0, 1, 0, 1, 2]
    assert [r["from"] for r in first] == [0, 1, 0, 1, 2]
    assert [r["to"] for r in first] == [0, 2, 0, 1, 2]
    assert [r["text"] for r in first] == ["", "Grp", "Lab", "a", "b"]
    assert list(dict.fromkeys(r["page"] for r in hm)) == [0, 1, 2]
    assert [r["text"] for r in hm if r["page"] == 2] == [r["text"] for r in first]
    assert all(r["from"] == r["to"] for r in hm if r["row"] == 1)
    assert all(r["to"] > r["from"] for r in hm if r["row"] == 0 and r["text"] == "Grp")

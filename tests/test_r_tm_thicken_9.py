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

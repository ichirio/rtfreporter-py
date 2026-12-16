"""R tests/testthat/test-validation-paginate.R, ported (P5d batch d).

Each test names its R block.  The R blocks that build their pages with
table_plan() / plan_*() (out of scope in 0.8.x) are ported with the
as_rtftables() arguments the plan verbs stand for: plan_row_group(group_col)
+ plan_paginate_rows(max_rows, split, min_group_rows, cont_label, page_by) +
plan_blanks("between_groups") is as_rtftables(group_col=, max_rows=, split=,
min_group_rows=, cont_label=, page_by=, blank_rows="between_groups").
Positions are 0-based here.
"""

import itertools
import re

import pytest

import rtfreporter as rr
from rtfreporter.default_widths import default_table_weights

VP_W = 13680                                   # writable width, landscape Letter
VP_REC = r"(?<![A-Za-z0-9])r[0-9]{2}(?![0-9])"


def _allpairs(cand: list[dict]) -> tuple[list[dict], set, set]:
    """R's helper-allpairs.R .allpairs(): greedy pairwise cover, the row
    covering most uncovered pairs first (the first such row on a tie)."""
    keys = list(cand[0])
    prs = list(itertools.combinations(keys, 2))
    lab = [[f"{a}|{r[a]}|{b}|{r[b]}" for a, b in prs] for r in cand]
    need = {x for row in lab for x in row}
    left = set(need)
    pick = []
    while left:
        i = max(range(len(cand)), key=lambda k: (sum(x in left for x in lab[k]), -k))
        pick.append(i)
        left -= set(lab[i])
    covered = {x for i in pick for x in lab[i]}
    return [cand[i] for i in pick], need, covered


def _expand_grid(**axes) -> list[dict]:
    """R's expand.grid(): the first axis varies fastest."""
    names = list(axes)
    out = []
    for combo in itertools.product(*[axes[n] for n in reversed(names)]):
        out.append(dict(zip(reversed(names), combo, strict=False)))
    return [{n: r[n] for n in names} for r in out]


def _pages_rtf(pages, **kw):
    """Pages rendered, cut at the page and section breaks (R .vp_pages_rtf())."""
    x = rr.rtf_tables(rr.rtf_document(), pages, **kw).generate_rtfreport().replace("\r\n", "\n")
    return re.split(r"\\page(?![a-zA-Z])|\\sect(?![a-zA-Z])", x)


def _tok(x, rx):
    return re.findall(rx, x)


def _widths(chunk):
    rows = _tok(chunk, r"\\trowd[^\n]*")
    cx = [int(v) for v in _tok(rows[-1], r"\\cellx([0-9]+)")]
    return [b - a for a, b in zip([0] + cx, cx, strict=False)]


def _recs():
    return {"G": ["A"] * 3 + ["B"] * 5 + ["C"] * 2 + ["D"] * 4,
            "R": [f"r{i:02d}" for i in range(1, 15)]}


def _col(p, name):
    return [r[p.column_names.index(name)] for r in p.rows]


def _lay(pg, cont=" (Cont.)"):
    """A page as text: its records, a continuation row as "<group>+"."""
    return " | ".join(
        " ".join(r if r else g.replace(cont, "") + "+" for g, r in zip(_col(p, "G"), _col(p, "R"), strict=False))
        for p in pg)


def _layb(pg):
    """As _lay(), with "_" after the row a blank follows (R .vp_layb())."""
    out = []
    for p in pg:
        s = [r if r else g.replace(" (Cont.)", "") + "+"
             for g, r in zip(_col(p, "G"), _col(p, "R"), strict=False)]
        for b in p.blank_rows or []:
            # R's position b (after row b, 1-based) is Python's b - 1 + 1
            if 1 <= b <= len(s):
                s[b - 1] += "_"
        out.append(" ".join(s))
    return " | ".join(out)


# R: FT-PL926 [FR-PL433 FR-PL434 FR-PL435 FR-IX262 FR-TB121 FR-TB138 FR-PL920]
PL926 = [
    ("none", None, None, "r01 r02 r03 r04 r05 r06 r07 r08 r09 r10 r11 r12 r13 r14"),
    ("rows", None, None, "r01 r02 r03 | r04 r05 r06 r07 r08 | r09 r10 r11 r12 r13 r14"),
    ("group_safe", 6, 0, "r01 r02 r03 | r04 r05 r06 r07 r08 | r09 r10 r11 r12 r13 r14"),
    ("group_safe", 6, 2, "r01 r02 r03 | r04 r05 r06 r07 r08 | r09 r10 r11 r12 r13 r14"),
    ("group_safe", 4, 0, "r01 r02 r03 | r04 r05 r06 r07 | B+ r08 r09 r10 | r11 r12 r13 r14"),
    ("group_safe", 4, 2, "r01 r02 r03 | r04 r05 r06 | B+ r07 r08 | r09 r10 | r11 r12 r13 r14"),
    ("group_force", 6, 0, "r01 r02 r03 r04 r05 r06 | B+ r07 r08 r09 r10 r11 | D+ r12 r13 r14"),
    ("group_force", 6, 2, "r01 r02 r03 r04 r05 r06 | B+ r07 r08 r09 r10 | r11 r12 r13 r14"),
    ("group_force", 4, 0, "r01 r02 r03 r04 | B+ r05 r06 r07 | B+ r08 r09 r10 | r11 r12 r13 r14"),
    ("group_force", 4, 2, "r01 r02 r03 | r04 r05 r06 | B+ r07 r08 | r09 r10 | r11 r12 r13 r14"),
]


@pytest.mark.parametrize("split, max_rows, mgr, want", PL926)
def test_decision_table_split_x_a_long_group_x_min_group_rows(split, max_rows, mgr, want):
    if split == "none":
        pg = rr.as_rtftables(_recs(), group_col="G")
    elif split == "rows":
        # R plan_paginate_rows(break_before = c(4, 9))
        pg = rr.as_rtftables(_recs(), group_col="G", split="rows", split_rows=[3, 8])
    else:
        pg = rr.as_rtftables(_recs(), group_col="G", split=split, max_rows=max_rows,
                             min_group_rows=mgr)
    assert _lay(pg) == want
    got = [" ".join(t.replace(" (Cont.)", "+")
                    for t in _tok(ch, VP_REC + r"|[A-D] \(Cont\.\)"))
           for ch in _pages_rtf(pg)]
    assert " | ".join(got) == want


def _pl927_set():
    cand = _expand_grid(split=["group_safe", "group_force"], max=[3, 5, 8], mgr=[0, 2],
                        cont=["default", "custom"], blanks=["none", "between"],
                        by=["none", "period"], titles=["none", "set"])
    rows, need, covered = _allpairs(cand)
    return cand, rows, need, covered


# R: FT-PL927 [FR-PL433 FR-PL435 FR-PL436 FR-PL437 FR-PL192 FR-TB137 FR-IX262 FR-PL919]
def test_pairwise_split_max_rows_min_group_rows_cont_label_blanks_page_by_titles():
    cand, rows, need, covered = _pl927_set()
    assert covered == need
    assert len(rows) < len(cand) / 10
    d0 = _recs()
    size = {g: d0["G"].count(g) for g in "ABCD"}
    for r in rows:
        label = "/".join(str(v) for v in r.values())
        cont = " (Cont.)" if r["cont"] == "default" else " - continued"
        d = ({"PER": ["P1"] * 8 + ["P2"] * 6, **d0} if r["by"] == "period" else d0)

        def build(titles, r=r, cont=cont, d=d):
            kw = dict(group_col="G", max_rows=r["max"], split=r["split"],
                      min_group_rows=r["mgr"])
            if r["cont"] == "custom":
                kw["cont_label"] = cont
            if r["by"] == "period":
                kw["page_by"] = "PER"
            if r["blanks"] != "none":
                kw["blank_rows"] = "between_groups"
            # (the titles go on with rtf_tables(), as plan_titles() puts them)
            return rr.as_rtftables(d, **kw)

        pg = build(r["titles"] == "set")

        def grp(p, cont=cont):
            return [g.replace(cont, "") for g in _col(p, "G")]

        def is_rec(p):
            return [bool(x) for x in _col(p, "R")]

        recs = [x for p in pg for x, ok in zip(_col(p, "R"), is_rec(p), strict=False) if ok]
        assert recs == d0["R"], label
        per = [",".join(dict.fromkeys(v for v, ok in zip(_col(p, "PER"), is_rec(p), strict=False) if ok))
               if r["by"] == "period" else "" for p in pg]
        assert all("," not in x for x in per), label
        for k, p in enumerate(pg):
            lk = f"{label} page {k}"
            assert p.nrows <= r["max"], lk
            cont_rows = [i for i, ok in enumerate(is_rec(p)) if not ok]
            first_g = [g for g, ok in zip(grp(p), is_rec(p), strict=False) if ok][0]
            inside = False
            if k > 0 and per[k] == per[k - 1]:
                q = pg[k - 1]
                inside = [g for g, ok in zip(grp(q), is_rec(q), strict=False) if ok][-1] == first_g
            if inside:
                assert cont_rows == [0], lk
                assert _col(p, "G")[0] == first_g + cont, lk
            else:
                assert cont_rows == [], lk
            last_of_period = k == len(pg) - 1 or per[k + 1] != per[k]
            if r["split"] == "group_force" and r["mgr"] == 0 and not last_of_period:
                assert p.nrows == r["max"], lk
            # the blank rows sit where the group changes, never after a
            # continuation row (#824); R's position i + 1 is after row i
            g = grp(p)
            want_b = ([] if r["blanks"] == "none"
                      else [i + 1 for i in range(len(g) - 1) if g[i + 1] != g[i]])
            assert list(p.blank_rows or []) == want_b, lk + " blanks"
        if r["split"] == "group_safe":
            for gname in [g for g in size if size[g] <= r["max"]]:
                mine = {x for x, gg in zip(d0["R"], d0["G"], strict=False) if gg == gname}
                on = [any(x in mine for x, ok in zip(_col(p, "R"), is_rec(p), strict=False) if ok) for p in pg]
                assert sum(on) == 1, f"{label} group {gname}"
        titles = (dict(titles=[["Example Pharma Table 1", "Safety Population"]],
                       footnotes=[["Note 1: fictional data.", "Note 2: none."]])
                  if r["titles"] == "set" else {})
        if titles:
            assert _lay(pg, cont) == _lay(build(False), cont), label + " titles"
        chunks = _pages_rtf(pg, **titles)
        assert len(chunks) == len(pg), label
        rx = VP_REC + "|[A-D]" + re.escape(cont)
        got = [" ".join(t.replace(cont, "+") for t in _tok(ch, rx)) for ch in chunks]
        assert " | ".join(got) == _lay(pg, cont), label + " RTF"
        if titles:
            assert all("Example Pharma Table 1" in ch and "Note 2: none." in ch for ch in chunks)


def _both():
    return {"PER": ["P1", "P1", "P2", "P1", "P1"], "GRP": ["G1"] * 3 + ["G2"] * 2,
            "R": [f"r{i:02d}" for i in range(1, 6)], "X1": ["x1"] * 5, "X2": ["x2"] * 5,
            "Y1": ["y1"] * 5, "Y2": ["y2"] * 5}


def _sig(p):
    return f"{p.rows[0][p.column_names.index('R')]}:{p.column_names[-2]}"


# R: FT-TB702 [FR-TB279 FR-PL461 FR-PL467 FR-TB280] (the plan_paginate_cols()
# part is out of scope)
def test_decision_table_the_page_order_under_every_order():
    rp = rr.as_rtftables(_both(), page_by="PER", split="by_value", group_col="GRP")
    assert [" ".join(_col(p, "R")) for p in rp] == ["r01 r02", "r03", "r04 r05"]
    key = [(1, 1), (1, 2), (2, 1)]          # (group, rows) of each row page
    orders = ["across", "down", ["group", "rows", "cols"], ["group", "cols", "rows"],
              ["rows", "group", "cols"], ["rows", "cols", "group"], ["cols", "group", "rows"],
              ["cols", "rows", "group"], "cols"]
    axes = [["group", "cols", "rows"], ["group", "rows", "cols"], ["group", "rows", "cols"],
            ["group", "cols", "rows"], ["rows", "group", "cols"], ["rows", "cols", "group"],
            ["cols", "group", "rows"], ["cols", "rows", "group"], ["cols", "group", "rows"]]
    ref = None
    for o, ax in zip(orders, axes, strict=False):
        pg = rr.paginate_cols(rp, every=2, keep=[0, 1, 2], order=o)
        grid = [{"group": g, "rows": r_, "cols": c, "i": i}
                for c in (1, 2) for i, (g, r_) in enumerate(key)]
        grid.sort(key=lambda e: tuple(e[a] for a in ax))
        want = [f"{['r01', 'r03', 'r04'][e['i']]}:{['X1', 'Y1'][e['cols'] - 1]}" for e in grid]
        assert [_sig(p) for p in pg] == want, o
        s = sorted(" ".join(str(v) for col in zip(*p.rows, strict=False) for v in col) for p in pg)
        if ref is None:
            ref = s
        else:
            assert s == ref, o
        # each column page keeps its row page's name
        assert [p.name for p in pg] == [rp[e["i"]].name for e in grid], o
        xy = r"\b[XY]1\b"
        got = [f"{_tok(ch, VP_REC)[0]}:{_tok(ch, xy)[0]}" for ch in _pages_rtf(pg)]
        assert got == want, o
    # page_by pages alone are the rows axis: "across" runs them inside a block
    bp = rr.as_rtftables(_both(), page_by="PER")
    assert [_sig(p) for p in rr.paginate_cols(bp, every=2, keep=[0, 1, 2], order="across")] == \
        ["r01:X1", "r03:X1", "r01:Y1", "r03:Y1"]
    assert [_sig(p) for p in rr.paginate_cols(bp, every=2, keep=[0, 1, 2], order="down")] == \
        ["r01:X1", "r01:Y1", "r03:X1", "r03:Y1"]


# R: FT-PL928 [FR-PL433 FR-TB137 FR-TB138 FR-IX324]
PL928 = [
    ("group_safe", 3, 0, "r01 r02 r03 | r04 r05 r06 | B+ r07 r08 | r09 r10 | r11 r12 r13 | D+ r14"),
    ("group_safe", 3, 2, "r01 r02 r03 | r04 r05 r06 | B+ r07 r08 | r09 r10 | r11 r12 | D+ r13 r14"),
    ("group_safe", 4, 0, "r01 r02 r03 | r04 r05 r06 r07 | B+ r08 | r09 r10 | r11 r12 r13 r14"),
    ("group_safe", 4, 2, "r01 r02 r03 | r04 r05 r06 | B+ r07 r08 | r09 r10 | r11 r12 r13 r14"),
    ("group_force", 3, 0, "r01 r02 r03 | r04 r05 r06 | B+ r07 r08 | r09 r10 | r11 r12 r13 | D+ r14"),
    ("group_force", 3, 2, "r01 r02 r03 | r04 r05 r06 | B+ r07 r08 | r09 r10 | r11 r12 | D+ r13 r14"),
    ("group_force", 4, 0, "r01 r02 r03 | r04 r05 r06 r07 | B+ r08_ r09 | C+ r10_ r11 | D+ r12 r13 r14"),
    ("group_force", 4, 2, "r01 r02 r03 | r04 r05 r06 | B+ r07 r08 | r09 r10 | r11 r12 r13 r14"),
]


@pytest.mark.parametrize("gc", ["G", None])
@pytest.mark.parametrize("split, max_rows, mgr, want", PL928)
def test_counted_blank_rows_with_the_group_splits(split, max_rows, mgr, want, gc):
    pg = rr.as_rtftables(_recs(), split=split, max_rows=max_rows, group_col=gc,
                         blank_rows="between_groups", count_blank_rows=True, min_group_rows=mgr)
    assert _layb(pg) == want
    assert all(p.nrows + len(p.blank_rows or []) <= max_rows for p in pg)


# R: FT-PL929 [FR-TB137] (completes tests/test_xcheck_vs_r.py: the blanks at
# the real group changes, and this between_groups / min_group_rows=0 layout)
def test_between_groups_puts_no_blank_row_after_a_continuation_row():
    pg = rr.as_rtftables(_recs(), split="group_force", max_rows=4, group_col="G",
                         blank_rows="between_groups", min_group_rows=0)
    assert _layb(pg) == "r01 r02 r03_ r04 | B+ r05 r06 r07 | B+ r08_ r09 r10 | r11 r12 r13 r14"


# R: FT-TB703 [FR-TB279]
def test_a_plain_value_split_is_the_group_axis_of_order():
    d = {k: v for k, v in _both().items() if k != "PER"}
    rp = rr.as_rtftables(d, split="by_value", group_col="GRP", max_rows=2)
    assert [p.page_group for p in rp] == ["G1", "G1", "G2"]

    def sig(o):
        return [f"{p.rows[0][0]}:{p.column_names[-2]}"
                for p in rr.paginate_cols(rp, every=2, keep=[0, 1], order=o)]

    assert sig("across") == ["G1:X1", "G1 (Cont.):X1", "G1:Y1", "G1 (Cont.):Y1", "G2:X1", "G2:Y1"]
    assert sig("down") == ["G1:X1", "G1:Y1", "G1 (Cont.):X1", "G1 (Cont.):Y1", "G2:X1", "G2:Y1"]
    assert sig("cols") == ["G1:X1", "G1 (Cont.):X1", "G2:X1", "G1:Y1", "G1 (Cont.):Y1", "G2:Y1"]


# R: FT-TB704 [FR-TB282 FR-TB289]
def test_allow_span_break_false_does_not_stop_on_the_empty_filler_cell():
    d = {"ROW": ["a", "b"], "A1": ["1"] * 2, "A2": ["2"] * 2, "B1": ["3"] * 2, "B2": ["4"] * 2,
         "B3": ["5"] * 2}
    t = rr.rtftable(d, col_header=[[rr.col_cell((1, 2), "Span A")], list(d)])
    pg = rr.paginate_cols(t, at="B2", allow_span_break=False)
    assert [p.column_names for p in pg] == [["ROW", "A1", "A2", "B1"], ["ROW", "B2", "B3"]]
    with pytest.raises(ValueError, match="would break the spanning header cell 'Span A'"):
        rr.paginate_cols(t, at="A2", allow_span_break=False)


# R: FT-TB705 [FR-TB279] (completes tests/test_paginate_cols_vs_r.py)
def test_across_takes_one_block_after_another_down_one_row_page_after_another():
    d = {"PER": ["P1", "P1", "P2", "P2"], "R": [f"r{i:02d}" for i in range(1, 5)],
         "X1": ["x"] * 4, "X2": ["x"] * 4, "Y1": ["y"] * 4, "Y2": ["y"] * 4,
         "Z1": ["z"] * 4, "Z2": ["z"] * 4}
    rp = rr.as_rtftables(d, page_by="PER")

    def sig(o):
        return [f"{p.column_names[2][0]}/{p.rows[0][0]}"
                for p in rr.paginate_cols(rp, every=2, keep=[0, 1], order=o)]

    assert sig("across") == ["X/P1", "X/P2", "Y/P1", "Y/P2", "Z/P1", "Z/P2"]
    assert sig("down") == ["X/P1", "Y/P1", "Z/P1", "X/P2", "Y/P2", "Z/P2"]


# R: FT-PL930 [FR-TB138 FR-PL435]
def test_min_group_rows_counts_a_groups_rows_after_its_first_row():
    def lay(mgr):
        return _lay(rr.as_rtftables(_recs(), group_col="G", max_rows=5, split="group_force",
                                    min_group_rows=mgr))

    assert lay(2) == "r01 r02 r03 | r04 r05 r06 r07 r08 | r09 r10 r11 r12 | D+ r13 r14"
    assert lay(1) == "r01 r02 r03 r04 r05 | B+ r06 r07 r08 | r09 r10 r11 r12 r13 | D+ r14"


# ---- (A) FT-TB701: the column axis, pairwise ----------------------------------

VP_NM = ["P", "Q", "A.1", "A.2", "B.1", "B.2", "C.1", "C.2"]
VP_REL = [2, 1, 1, 1, 2, 2, 1, 3]
VP_TW = [1400, 1000, 900, 900, 1200, 1200, 1000, 1600]


def _wide(rows):
    return {nm: [f"{nm}_r{r}" for r in rows] for nm in VP_NM}


def _blocks(cut, keep):
    """The column blocks the rules give, kept columns taken out (0-based)."""
    n = len(VP_NM)
    rest = [j for j in range(n) if j not in keep]
    if cut == "fits":
        b = [rest]
    elif cut == "every":
        b = [rest[i:i + 3] for i in range(0, len(rest), 3)]
    elif cut == "at":
        b = [[0, 1, 2, 3], [4, 5], [6, 7]]
    elif cut == "list":
        b = [[1, 2, 3], [4, 5, 6, 7]]
    else:
        key = [nm.split(".")[0] for nm in VP_NM]
        k = [j for j in range(n) if j not in keep]
        b, cur = [], []
        for j in k:
            if cur and key[j] != key[cur[-1]]:
                b.append(cur)
                cur = []
            cur.append(j)
        b.append(cur)
    b = [[j for j in x if j not in keep] for x in b]
    return [x for x in b if x]


def _cut_args(cut):
    return {"fits": {"every": 8}, "every": {"every": 3}, "at": {"at": ["B.1", "C.1"]},
            "list": {"cut_by": [["Q", "A.1", "A.2"], ["B.1", "B.2", "C.1", "C.2"]]},
            "sep": {"cut_by": "."}}[cut]


def _tb701_set():
    cand = _expand_grid(cut=["fits", "every", "at", "list", "sep"],
                        keep=["default", "none", "two"], span=["none", "within", "across"],
                        allow=[True, False], widths=["default", "rel", "twips"],
                        fit=[True, False], rowpages=[1, 2], order=["across", "down"])
    cand = [c for c in cand if not (c["span"] == "across" and c["cut"] == "fits")]
    return cand, _allpairs(cand)


# R: FT-TB701 [FR-TB273 FR-TB274 FR-TB275 FR-TB276 FR-TB277 FR-TB278 FR-TB279
# FR-TB281 FR-TB282 FR-TB289 FR-TB560]
def test_pairwise_cut_keep_spanner_allow_span_break_widths_fit_row_pages_order():
    cand, (rows_set, need, covered) = _tb701_set()
    assert covered == need
    assert len(rows_set) < len(cand) / 50
    for r in rows_set:
        label = "/".join(str(v) for v in r.values())
        keep = {"default": [0], "none": [], "two": [0, 1]}[r["keep"]]
        blocks = _blocks(r["cut"], keep)
        spans = [] if r["span"] == "none" else [list(b) for b in blocks]
        if r["span"] == "across":
            spans = [spans[0] + spans[1]] + spans[2:]
        hdr = None if not spans else [
            [rr.col_cell((min(sp), max(sp)), f"S{s + 1}") for s, sp in enumerate(spans)], VP_NM]
        rows = [[1, 2]] if r["rowpages"] == 1 else [[1, 2], [3, 4]]

        def mk(rws, r=r, hdr=hdr):
            kw = {"col_header": hdr}
            if r["widths"] == "rel":
                kw["col_rel_width"] = VP_REL
            if r["widths"] == "twips":
                kw["column_widths_twips"] = VP_TW
            return rr.rtftable(_wide(rws), **kw)

        x = [mk(rw) for rw in rows]
        args = {**_cut_args(r["cut"]), "allow_span_break": r["allow"], "fit": r["fit"],
                "order": r["order"]}
        if r["keep"] != "default":
            args["keep"] = keep
        if r["span"] == "across" and not r["allow"]:
            with pytest.raises(ValueError, match="would break the spanning header cell 'S1'"):
                rr.paginate_cols(x, **args)
            continue
        w = default_table_weights(x[0]) if r["widths"] == "default" else VP_REL
        cols = [sorted(keep + b) for b in blocks]
        over = (r["fit"] and r["cut"] != "fits" and r["widths"] != "twips"
                and any(sum(w[j] for j in k) > sum(w[j] for j in cols[0]) + 1e-9 for k in cols))
        import warnings

        with warnings.catch_warnings(record=True) as warned:
            warnings.simplefilter("always")
            pg = rr.paginate_cols(x, **args)
        assert any("more than block 1" in str(m.message) for m in warned) == over, label
        seq = [(b, rw) for b in range(len(cols)) for rw in range(len(rows))]
        if r["order"] == "down":
            seq = sorted(seq, key=lambda t: (t[1], t[0]))
        assert len(pg) == len(seq), label
        chunks = _pages_rtf(pg)
        assert len(chunks) == len(seq), label
        for k, (b, rw) in enumerate(seq):
            kc, rr_ = cols[b], rows[rw]
            lk = f"{label} page {k}"
            assert pg[k].column_names == [VP_NM[j] for j in kc], lk
            want = [f"{VP_NM[j]}_r{a}" for a in rr_ for j in kc]
            assert _tok(chunks[k], r"(?:P|Q|[ABC][.][12])_r[0-9]") == want, lk
            if r["widths"] == "twips":
                want_w = [VP_TW[j] for j in kc]
            elif r["cut"] == "fits" or not r["fit"]:
                want_w = [w[j] / sum(w) * VP_W for j in kc]
            else:
                want_w = [w[j] * VP_W / sum(w[i] for i in cols[0]) for j in kc]
            assert all(abs(a - e) <= 3 for a, e in zip(_widths(chunks[k]), want_w, strict=False)), lk
            on_page = [s for s, sp in enumerate(spans) if any(j in sp for j in kc)]
            assert _tok(chunks[k], r"\bS[0-9]\b") == [f"S{s + 1}" for s in on_page], lk

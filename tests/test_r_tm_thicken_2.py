"""Port of R tests/testthat/test-tm-thicken-2.R (pagination and page layout,
titles and footnotes): one test per R block, named after it.  Positions are
0-based in Python where R's are 1-based."""

import re

import pytest

import rtfreporter as rr


def _col(page, name):
    j = page.column_names.index(name)
    return [r[j] for r in page.rows]


def _nr(pages):
    return [len(p.rows) for p in pages]


def _lines(doc):
    return doc.generate_rtfreport().replace("\r\n", "\n").split("\n")


def _pc_df():
    return {"P": ["a", "b"], "A_n": ["1", "2"], "A_m": ["3", "4"], "B_n": ["5", "6"],
            "B_m": ["7", "8"]}


# R: FT-TB5101 [FR-TB121]
def test_each_split_gives_the_pages_the_statement_says():
    d = {"grp": ["A"] * 3 + ["B"] * 3, "v": [str(i) for i in range(1, 7)]}
    assert len(rr.as_rtftables(d)) == 1
    assert _nr(rr.as_rtftables(d, max_rows=2)) == [6]
    assert _nr(rr.as_rtftables(d, split="none")) == [6]
    r = rr.as_rtftables(d, split="rows", split_rows=[2, 4])
    assert _nr(r) == [2, 2, 2]
    assert _col(r[1], "v") == ["3", "4"]
    gs = rr.as_rtftables(d, split="group_safe", max_rows=4, group_col="grp")
    assert _nr(gs) == [3, 3]
    assert _col(gs[0], "grp") == ["A"] * 3
    big = {"grp": ["A"] * 6, "v": [str(i) for i in range(1, 7)]}
    gb = rr.as_rtftables(big, split="group_safe", max_rows=4, group_col="grp",
                         group_by="value")
    assert _nr(gb) == [4, 3]
    assert _col(gb[1], "grp") == ["A (Cont.)", "A", "A"]
    assert _col(gb[1], "v") == ["", "5", "6"]
    gf = rr.as_rtftables(d, split="group_force", max_rows=4, group_col="grp",
                         group_by="value", min_group_rows=0)
    assert _nr(gf) == [4, 3]
    assert _col(gf[0], "grp") == ["A", "A", "A", "B"]
    assert _col(gf[1], "grp") == ["B (Cont.)", "B", "B"]
    bv = rr.as_rtftables(d, split="by_value", group_col="grp")
    assert [p.name for p in bv] == ["A", "B"]
    assert _nr(bv) == [3, 3]
    assert _col(bv[1], "v") == ["4", "5", "6"]


# R: FT-TB5102 [FR-TB131 FR-TB132] (R's list names carry a "...n" tail; a
# Python page's .name is the base name: docs/r-differences.md)
def test_page_by_pages_names_and_meta():
    s = {"period": ["P1", "P1", "P2", "P1"], "param": ["ALT", "AST", "ALT", "ALT"],
         "v": ["1", "2", "3", "4"]}
    p = rr.as_rtftables(s, page_by="period")
    assert [x.name for x in p] == ["P1", "P2"]
    assert _col(p[0], "v") == ["1", "2", "4"]
    assert _col(p[1], "v") == ["3"]
    assert [x.name for x in rr.as_rtftables(s)] == [None]
    two = rr.as_rtftables(s, page_by=["period", "param"])
    assert [x.name for x in two] == ["P1, ALT", "P1, AST", "P2, ALT"]
    assert _col(two[0], "v") == ["1", "4"]
    cut = rr.as_rtftables(s, page_by="period", split="group_force", max_rows=2,
                          group_col="param", drop_cols="period")
    assert [x.name for x in cut] == ["P1", "P1", "P2"]
    assert _nr(cut) == [2, 1, 1]
    assert cut[1].page_by == "P1"
    assert cut[1].page_values == {"period": "P1"}
    assert two[2].page_values == {"period": "P2", "param": "ALT"}
    inner = rr.as_rtftables(s, page_by="period", split="by_value", group_col="param")
    assert [x.name for x in inner] == ["ALT", "ALT", "AST"]
    assert inner[1].page_group == "ALT"
    assert inner[1].page_by == "P2"
    doc = rr.rtf_section(rr.rtf_document(), header=None, footer=None).rtf_tables(
        cut, auto_title=True)
    heads = [ct["title"][-1]["text"] for ct in doc._pages]
    assert heads == ["P1", "P1", "P2"]


# R: FT-TB5103 [FR-TB142]
def test_count_blank_rows_makes_max_rows_the_printed_rows():
    df9 = {"label": ["Group A", "  a1", "  a2", "Group B", "  b1", "  b2", "Group C",
                     "  c1", "  c2"], "v": [str(i) for i in range(1, 10)]}
    off = rr.as_rtftables(df9, split="group_safe", max_rows=6, blank_rows="between_groups")
    assert _nr(off) == [6, 3]
    assert off[0].blank_rows == [3]  # stored as R stores it
    on6 = rr.as_rtftables(df9, split="group_safe", max_rows=6, blank_rows="between_groups",
                          count_blank_rows=True)
    assert _nr(on6) == [3, 3, 3]
    on7 = rr.as_rtftables(df9, split="group_safe", max_rows=7, blank_rows="between_groups",
                          count_blank_rows=True)
    assert _nr(on7) == [6, 3]
    assert on7[0].blank_rows == [3]
    edge = {"A": list("abcdef"), ".rec": [1, 1, 1, 2, 2, 2]}

    def pages(mr, cnt, data=edge):
        return rr.as_rtftables(data, split="group_safe", max_rows=mr, group_col=".rec",
                               group_by="value", drop_cols=".rec", blank_row_first=True,
                               blank_row_end=True, count_blank_rows=cnt)
    assert _nr(pages(7, False)) == [6]
    assert _nr(pages(7, True)) == [3, 3]
    assert _nr(pages(8, True)) == [6]
    merged = {"A": ["a", "b", "", "c", "d", ""], ".rec": [1, 1, 1, 2, 2, 2]}
    assert _nr(pages(7, True, merged)) == [6]
    assert _nr(pages(6, True, merged)) == [3, 3]


# R: FT-TB5104 [FR-TB151]
def test_first_rows_with_page_by_custom_split_or_by_value_stops():
    d = {"g": ["x", "x", "y", "y", "z"], "k": [1, 2, 3, 4, 5]}
    msg = ("`first_rows` paginates one table by rows or groups: not with `page_by` or a "
           "custom `split`.")
    with pytest.raises(ValueError) as e:
        rr.as_rtftables(d, page_by="g", first_rows=2)
    assert str(e.value) == msg
    with pytest.raises(ValueError) as e:
        rr.as_rtftables(d, split=lambda df, **kw: [df], first_rows=2)
    assert str(e.value) == msg
    with pytest.raises(ValueError) as e:
        rr.as_rtftables(d, split="by_value", group_col="g", first_rows=2)
    assert str(e.value) == '`first_rows` paginates by rows or groups: not split = "by_value".'


def _err(fn, *a, **kw):
    with pytest.raises((ValueError, TypeError)) as e:
        fn(*a, **kw)
    return str(e.value)


# R: FT-TB5105 [FR-TB284 FR-TB287 FR-TB288]
def test_paginate_cols_argument_messages():
    tb = rr.rtftable(_pc_df())
    assert _err(rr.paginate_cols, tb, at=0) == (
        "`at` must name columns 1..ncol-1 (0-based) -- there is nothing before column 0.")
    assert _err(rr.paginate_cols, tb, at=8) == (
        "`paginate_cols(at)` index 8 out of range (0..4).")
    bad = ("`cut_by` must be a list of column blocks, a single separator found in the "
           "column names, or one key per column (5).")
    assert _err(rr.paginate_cols, tb, cut_by=["a", "b"]) == bad
    assert _err(rr.paginate_cols, tb, cut_by=[1, 2]) == bad
    fit = ("`paginate_cols(fit = )` is True (page 1's scale on every block) or False "
           "(each column keeps its width).")
    assert _err(rr.paginate_cols, tb, at=1, fit="nope") == fit
    assert _err(rr.paginate_cols, tb, at=1, fit=None) == fit
    assert _err(rr.paginate_cols, tb, at=1, order="x") == (
        '`order`: "x" is not an axis.  Give the axes outermost first, from "group", '
        '"rows", "cols" -- or "across" / "down" for the two usual orders.')
    assert _err(rr.paginate_cols, tb, at=1, order=["cols", "cols"]) == (
        "`order`: each axis may appear once.")
    assert _err(rr.paginate_cols, tb, at=2, col_header="names") == (
        '`col_header = "names"` needs `cut_by` to be the separator in the column names '
        '(e.g. cut_by = "____").')
    assert ("`paginate_cols(col_header)`: the label row has 2 labels but the table has 5 "
            "printed columns.") in _err(rr.paginate_cols, tb, at=2, col_header=["a", "b"])


# R: FT-TB5106 [FR-TB596]
def test_max_rows_one_and_max_rows_at_or_above_the_rows():
    d = {"g": ["A", "A", "B"], "v": ["1", "2", "3"]}
    for s in ("group_force", "group_safe"):
        p = rr.as_rtftables(d, split=s, max_rows=1, group_col="g", group_by="value")
        assert _nr(p) == [1, 1, 1], s
        assert [x for pg in p for x in _col(pg, "v")] == ["1", "2", "3"], s
        assert [x for pg in p for x in _col(pg, "g")] == ["A", "A", "B"], s
    bv = rr.as_rtftables(d, split="by_value", max_rows=1, group_col="g")
    assert [p.name for p in bv] == ["A", "A", "B"]
    assert [x for pg in bv for x in _col(pg, "v")] == ["1", "2", "3"]
    for mr in (3, 4, 100):
        assert len(rr.as_rtftables(d, split="group_force", max_rows=mr, group_col="g")) == 1
        assert len(rr.as_rtftables(d, split="group_safe", max_rows=mr, group_col="g")) == 1


# ---- titles and footnotes ----------------------------------------------------

def _tbl():
    return rr.rtftable({"a": ["x", "y"]})


def _fn(rows, pat="FN", **kw):
    doc = rr.rtf_document().rtf_tables(_tbl()).rtf_footnotes(rows, **kw)
    return [x for x in _lines(doc) if pat in x]


def _cells(rows):
    return [r.count("\\cellx") for r in rows]


def _align(rows):
    out = []
    for r in rows:
        for m in re.findall(r"\\q[lrc]", r):
            if m not in out:
                out.append(m)
    return out


def _sides(rows):
    return ["".join(m[-1] for m in re.findall(r"\\clbrdr[tblr]", r)) for r in rows]


# R: FT-DC5101 [FR-DC206]
def test_footnote_rows_cells_and_slots():
    r = _fn([["FN one", "FN two"]])
    assert _cells(r) == [1, 1]
    assert _align(r) == ["\\ql"]
    r2 = _fn([[{"l": "FN a", "r": "FN b"}]])
    assert _cells(r2) == [2]
    assert re.findall(r"\\q[lrc]", r2[0]) == ["\\ql", "\\qr"]
    r3 = _fn([[{"l": "FN a", "c": "FN b", "r": "FN c"}]])
    assert _cells(r3) == [3]
    assert re.findall(r"\\q[lrc]", r3[0]) == ["\\ql", "\\qc", "\\qr"]
    for al, cmd in {"left": "\\ql", "center": "\\qc", "right": "\\qr"}.items():
        assert _align(_fn([["FN one"]], align=al)) == [cmd]
    assert _align(_fn([[{"r": "FN one"}]], align="center")) == ["\\qr"]
    lines = _lines(rr.rtf_document().rtf_tables(_tbl()).rtf_footnotes([["FN one", "",
                                                                       "FN two"]]))
    i = next(k for k, x in enumerate(lines) if "FN one" in x)
    assert re.search(r"\\cellx[0-9]+\\ql\\li0\\ri0 \\cell", lines[i + 1])
    assert "FN two" in lines[i + 2]


# R: FT-DC5102 [FR-DC207]
def test_footnote_border_rules():
    rows = [["FN one", "FN two", "FN three"]]
    none = _fn(rows)
    assert len(none) == 3
    assert not any("clbrdr" in x for x in none)
    assert _sides(_fn(rows, border=rr.rtf_border(top=True))) == ["t", "", ""]
    assert _sides(_fn(rows, border=rr.rtf_border(bottom=True))) == ["", "", "b"]
    assert _sides(_fn(rows, border=rr.rtf_border(inside_h=True))) == ["b", "b", ""]
    assert _sides(_fn(rows, border=rr.rtf_border(left=True, right=True))) == ["lr"] * 3
    d = rr.rtf_document().rtf_tables(_tbl())
    with pytest.raises((ValueError, TypeError), match="rtf_border"):
        rr.rtf_footnotes(d, ["x"], border="top")


# R: FT-DC5103 [FR-DC218]
def test_footnote_row_bad_names_and_style_lists_stop_at_render():
    def doc(row):
        return rr.rtf_document().rtf_tables(_tbl()).rtf_footnotes([[row]])
    for nm in ("x", "left"):
        with pytest.raises(ValueError) as e:
            _lines(doc({nm: "FN one"}))
        assert str(e.value) == f"A footnote row may only be named l / c / r; got '{nm}'."
    with pytest.raises(ValueError) as e:
        _lines(doc({"text": "x", "bold": True}))
    assert "Per-row styling lists are no longer supported" in str(e.value)


# R: FT-DC5104 [FR-DC189 FR-TB172]
def test_title_blocks_rows_styles_and_rtf_tables_titles():
    tb = _tbl()
    lines = _lines(rr.rtf_document().rtf_tables(tb).rtf_titles([["T1", "", "T2"]]))
    i = next(k for k, x in enumerate(lines) if "T1" in x)
    assert lines[i] == "\\pard\\qc\\li0\\ri0 \\b T1\\b0 \\par"
    assert lines[i + 1] == "\\pard\\qc\\li0\\ri0\\par"
    assert lines[i + 2] == "\\pard\\qc\\li0\\ri0 \\b T2\\b0 \\par"
    l2 = _lines(rr.rtf_document().rtf_tables(tb).rtf_titles([[
        "S1", {"text": "S2", "align": "right", "bold": False, "italic": True,
               "underline": True, "color": "#C00000"}]]))
    assert "\\pard\\qc\\li0\\ri0 \\b S1\\b0 \\par" in l2
    assert any(re.fullmatch(r"\\pard\\qr\\li0\\ri0 \\cf[3-9] \\i \\ul S2\\ulnone \\i0 "
                            r"\\cf1 \\par", x) for x in l2)
    assert not any("\\b S2" in x for x in l2)
    lt = _lines(rr.rtf_document(style=rr.rtf_style(title_format="table")).rtf_tables(tb)
                .rtf_titles([[{"text": "TB", "border": rr.rtf_border(bottom=True)}, "TP"]]))
    assert _sides([x for x in lt if "TB" in x]) == ["b"]
    assert _sides([x for x in lt if "TP" in x]) == [""]
    two = rr.rtf_tables(rr.rtf_document(), [tb, tb], titles=[["A"], ["B"]])
    assert two._pages[0]["title"] == ["A"]
    assert two._pages[1]["title"] == ["B"]
    one = rr.rtf_tables(rr.rtf_document(), [tb, tb], titles=[["Same", "Too"]])
    assert one._pages[0]["title"] == ["Same", "Too"]
    assert one._pages[1]["title"] == ["Same", "Too"]
    assert rr.rtf_tables(rr.rtf_document(), [tb, tb])._pages[0]["title"] is None
    lr = _lines(rr.rtf_tables(rr.rtf_document(), [tb], titles=[[
        "", {"text": "x", "align": "left", "bold": False}]]))
    assert "\\pard\\qc\\li0\\ri0\\par" in lr
    assert "\\pard\\ql\\li0\\ri0 x\\par" in lr


# R: FT-DC5105 [FR-DC192]
def test_titles_font_size_precedence():
    tb = _tbl()

    def line(doc, pat="TX"):
        return [x for x in _lines(doc) if pat in x]
    shared = rr.rtf_document(style=rr.rtf_style(font_size_half_points=30)).rtf_tables(tb)
    assert line(rr.rtf_titles(shared, ["TX"], font_size_half_points=20)) == [
        "\\pard\\qc\\li0\\ri0\\fs20 \\b TX\\b0 \\par"]
    both = rr.rtf_document(style=rr.rtf_style(titles={"font_size_half_points": 26},
                                              font_size_half_points=30)).rtf_tables(tb)
    assert line(rr.rtf_titles(both, ["TX"])) == ["\\pard\\qc\\li0\\ri0\\fs26 \\b TX\\b0 \\par"]
    assert line(rr.rtf_titles(both, ["TX"], font_size_half_points=20)) == [
        "\\pard\\qc\\li0\\ri0\\fs20 \\b TX\\b0 \\par"]
    assert line(rr.rtf_titles(shared, ["TX"])) == ["\\pard\\qc\\li0\\ri0 \\b TX\\b0 \\par"]
    assert "\\widowctrl\\fs30" in "\n".join(_lines(rr.rtf_titles(shared, ["TX"])))


# R: FT-DC5106 [FR-DC364]
def test_band_and_footnote_row_border_must_be_an_rtf_border():
    with pytest.raises((ValueError, TypeError)) as e:
        rr.rtf_header([{"l": "A"}, {"columns": {"l": "B"}, "border": "bottom"}])
    assert str(e.value) == ("`rtf_header()` row 2's `border` must be None or an "
                            "rtf_border() object.")
    with pytest.raises((ValueError, TypeError)) as e:
        rr.rtf_footer([{"l": "A"}, {"l": "B"}, {"columns": {"l": "C"}, "border": 1}])
    assert str(e.value) == ("`rtf_footer()` row 3's `border` must be None or an "
                            "rtf_border() object.")
    doc = rr.rtf_document().rtf_tables(_tbl()).rtf_footnotes(
        [[{"columns": "x", "border": 1}]])
    with pytest.raises((ValueError, TypeError)) as e:
        _lines(doc)
    assert str(e.value) == ("`rtf_footnotes()` row 1's `border` must be None or an "
                            "rtf_border() object.")
    rr.rtf_header([{"columns": {"l": "A"}, "border": None},
                   {"columns": {"l": "B"}, "border": rr.rtf_border(bottom=True)}])


# R: FT-TB5107 [FR-TB261]
def test_add_cont_label_matches_the_built_in_strategies():
    x = {"g": ["A"] * 6, "v": [str(i) for i in range(1, 7)]}
    built = rr.as_rtftables(x, split="group_force", max_rows=4, group_col="g",
                            group_by="value")[1]
    assert _col(built, "g")[0] == "A (Cont.)"
    tail = {"g": ["A", "A"], "v": ["5", "6"]}
    mine = rr.add_cont_label(tail, "A")
    assert _col(mine, "g")[0] == "A (Cont.)"
    assert _col(mine, "v")[0] == ""
    assert _col(mine, "g") == _col(built, "g")
    assert _col(mine, "v") == _col(built, "v")
    assert _col(rr.add_cont_label(tail, "A", cont_label=" cont"), "g")[0] == "A cont"
    by_pos = rr.add_cont_label(tail, "A", col=1)
    by_name = rr.add_cont_label(tail, "A", col="v")
    assert by_pos.rows == by_name.rows
    assert _col(by_pos, "v")[0] == "A (Cont.)"
    assert _col(by_pos, "g")[0] == ""


# R: FT-TB5108 [FR-TB280] (R's "...n" tails are list names; a Python page
# keeps its base .name: docs/r-differences.md)
def test_paginate_cols_keeps_the_page_names():
    d = {"P": list("abcdef"), "A_n": ["1"] * 6, "A_m": ["2"] * 6, "B_n": ["3"] * 6,
         "B_m": ["4"] * 6}
    g1 = rr.rtftable({k: v[:3] for k, v in d.items()})
    g2 = rr.rtftable({k: v[3:] for k, v in d.items()})
    g1.name, g2.name = "g1", "g2"
    down = rr.paginate_cols([g1, g2], at=3, fit=False, order="down")
    assert [p.name for p in down] == ["g1", "g1", "g2", "g2"]
    across = rr.paginate_cols([g1, g2], at=3, fit=False)
    assert [p.name for p in across] == ["g1", "g2", "g1", "g2"]
    assert down[1].column_names == ["P", "B_n", "B_m"]
    assert down[2].column_names == ["P", "A_n", "A_m"]
    assert [p.name for p in rr.paginate_cols([g1], at=3, fit=False)] == ["g1", "g1"]
    a, b = rr.rtftable({k: v[:3] for k, v in d.items()}), rr.rtftable(d)
    assert [p.name for p in rr.paginate_cols([a, b], at=3, fit=False)] == [None] * 4

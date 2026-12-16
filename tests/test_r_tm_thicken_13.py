"""Port of R tests/testthat/test-tm-thicken-13.R (the last part-only FRs):
one test per R block, named after it.  The table_plan parts (FT-PL6801, the
plan source of FT-TB6801) are out of scope; positions are 0-based in Python
(``style_body(rows=1)`` is R's ``rows = 2``) while a page's stored
``blank_rows`` are R's "after row k" counts."""

import contextlib
import re

import pytest

import rtfreporter as rr


def _render(doc, **kw):
    return doc.generate_rtfreport(**kw).replace("\r\n", "\n")


@contextlib.contextmanager
def _opts(**kw):
    old = rr.rtfreporter_options(**kw)
    try:
        yield
    finally:
        rr.rtfreporter_options(**old)


# ---- IX ---------------------------------------------------------------------

def _wdf():
    return {"A": ["aaaa", "bb"], "B": ["cccccccc", "d"], "C": ["ee", "ffff"]}


def _widths(tbl):
    doc = rr.rtf_document(page={"orientation": "landscape"}).rtf_tables([tbl])
    rows = _render(doc).split("\\trowd")
    cand = [[int(x) for x in re.findall(r"\\cellx([0-9]+)", r)] for r in rows]
    best = max(cand, key=len)
    return [b - a for a, b in zip([0] + best[:-1], best, strict=True)]


# R: FT-IX6801 [FR-IX319]
def test_the_width_precedence():
    writable = 13680
    built = {"rtftable": lambda **kw: rr.rtftable(_wdf(), **kw),
             "as_rtftables": lambda **kw: rr.as_rtftables(_wdf(), **kw)[0]}
    for nm, b in built.items():
        def w(b=b, **kw):
            return _widths(b(**kw))
        assert sum(w()) == writable, nm
        cw = [1000, 2000, 3000]
        assert w(column_widths_twips=cw) == cw, nm
        assert w(column_widths_twips=cw, table_width_twips=9000, table_width_pct=50,
                 col_rel_width=[1, 1, 1]) == cw, nm
        rel = [3, 2, 1]
        assert w(col_rel_width=rel) == [6840, 4560, 2280], nm
        assert w(col_rel_width=rel, table_width_twips=6000) == [3000, 2000, 1000], nm
        assert w(col_rel_width=rel, table_width_pct=50) == [3420, 2280, 1140], nm
        assert sum(w(table_width_twips=6000)) == 6000, nm
        assert sum(w(table_width_pct=50)) == 6840, nm
        assert w(table_width_twips=6000, table_width_pct=50, col_rel_width=rel) == [
            3000, 2000, 1000], nm
        assert sum(w(table_width_twips=6000, table_width_pct=50)) == 6000, nm

    def auto(**kw):
        return _widths(rr.as_rtftables(_wdf(), auto_width=True, **kw)[0])
    assert auto(col_rel_width=[3, 2, 1]) == [6840, 4560, 2280]
    assert sum(auto()) < writable
    assert auto(column_widths_twips=[1000, 2000, 3000]) == [1000, 2000, 3000]


def _lab(periods=("Period 1", "Period 2"), params=("ALT", "Bilirubin", "Haemoglobin")):
    out = {"period": [], "Parameter": [], "V1": [], "V2": [], "V3": [], "V4": []}
    for per in periods:
        for p in params:
            out["period"] += [per] * 4
            out["Parameter"] += [p, "  n", "  Mean (SD)", "  Median"]
            for v in ("V1", "V2", "V3", "V4"):
                out[v] += ["", "80", "50.0 (2.10)", "49.5"]
    return out


# R: FT-IX6802 [FR-IX321] (R's rtf_paginate_meta$group_col has no Python
# field: the group column is seen through the pages it makes)
def test_page_by_and_the_group_column():
    lab = _lab()

    def first(pg):
        return [p.rows[0][0] for p in pg]
    pg = rr.as_rtftables(lab, page_by="period", split="group_safe", group_by="indent",
                         max_rows=8, drop_cols="period")
    assert [len(p.rows) for p in pg] == [8, 4, 8, 4]
    assert first(pg) == ["ALT", "Haemoglobin", "ALT", "Haemoglobin"]
    assert [p.name for p in pg] == ["Period 1", "Period 1", "Period 2", "Period 2"]
    swapped = {k: lab[k] for k in ("Parameter", "period", "V1", "V2", "V3", "V4")}
    pg2 = rr.as_rtftables(swapped, page_by="period", split="group_safe", group_by="indent",
                          max_rows=8, drop_cols="period")
    assert first(pg2) == ["ALT", "Haemoglobin", "ALT", "Haemoglobin"]
    bv = rr.as_rtftables(lab, page_by="period", split="by_value", group_by="indent",
                         drop_cols="period")
    assert len(bv) == 6
    names = [n for n in ("ALT", "Bilirubin", "Haemoglobin") for _ in range(2)]
    assert [p.name for p in bv] == names
    assert [len(p.rows) for p in bv] == [4] * 6
    assert [p.page_group for p in bv] == names
    assert [p.page_by for p in bv] == ["Period 1", "Period 2"] * 3
    assert [p.name for p in rr.as_rtftables(lab, split="by_value", group_col="period",
                                            drop_cols="period")] == ["Period 1", "Period 2"]


def _nine():
    return {"G": [g for g in "ABC" for _ in range(3)], "N": [str(i) for i in range(1, 10)]}


# R: FT-IX6803 [FR-IX324] (an explicit position: rows=k is "after row k+1",
# R's k+1)
def test_count_blank_rows_trims_the_separators_at_the_page_edges():
    d = _nine()

    def pages(blank, mr):
        return rr.as_rtftables(d, split="group_safe", max_rows=mr, group_col="G",
                               blank_rows=blank, count_blank_rows=True)

    def blanks(p):
        return [list(x.blank_rows or []) for x in p]

    def total(p):
        return [len(x.rows) + len(x.blank_rows or []) for x in p]
    for sep in ("between_groups", rr.blank_rows_by_change("G")):
        one = pages(sep, 6)
        assert [len(x.rows) for x in one] == [3, 3, 3]
        assert blanks(one) == [[], [], []]
        two = pages(sep, 7)
        assert [len(x.rows) for x in two] == [6, 3]
        assert blanks(two) == [[3], []]
        assert all(t <= 7 for t in total(two))
        assert blanks(pages(sep, 12)) == [[3, 6]]
    assert blanks(pages([2], 4)) == [[3], [], []]
    assert blanks(pages([2, 5, 8], 4)) == [[3], [3], [3]]
    assert all(t <= 4 for t in total(pages([2, 5, 8], 4)))
    assert blanks(pages(["between_groups", 5], 7)) == [[3], []]
    top = pages([rr.BEFORE_FIRST, 2], 5)
    assert blanks(top) == [[0, 3], [], []]
    assert all(t <= 5 for t in total(top))
    full = rr.as_rtftables(d, split="group_force", max_rows=4, group_col="G",
                           blank_rows=[rr.BEFORE_FIRST, 2], count_blank_rows=True)
    assert [len(x.rows) for x in full] == [3, 3, 3]
    assert blanks(full) == [[0], [], []]


def _ds_rows(txt):
    return [ln for ln in txt.split("\n") if ln.startswith("\\trowd")]


def _defs(row):
    head = re.sub(r"^(.*\\cellx[0-9]+)\\q[lcr].*$", r"\1", row)
    head = re.sub(r"^\\trowd\\trrh[0-9]+", "", head)
    parts = re.split(r"\\cellx[0-9]+", head)
    return parts[:-1] if parts and parts[-1] == "" else parts


# R: FT-IX6804 [FR-IX330]
def test_decimal_split_halves_keep_the_cell_styles():
    df = {"Statistic": ["n", "Mean", "Category"], "Value": ["12", "3.45", "n (%)"]}
    vert = rr.rtf_border(left=rr.rtf_border_line("single"), right=rr.rtf_border_line("single"),
                         inside_v=rr.rtf_border_line("single"))
    tbl = (rr.rtftable(df, col_rel_width=[3, 2], cell_padding_left_twips=72,
                       cell_padding_right_twips=72, font_size_half_points=16, font="Arial")
           .style_zone(body=vert)
           .style_cols(cols="Value", align="center", italic=True, background="#EFEFEF")
           .style_body(rows=1, cols="Value", bold=True, color="#FF0000", background="#F8D7DA",
                       align="right",
                       border=rr.rtf_border(bottom=rr.rtf_border_line("double"))))
    tbl = rr.set_decimal_split(tbl, cols="Value")
    rows = _ds_rows(_render(rr.rtf_document().rtf_tables([tbl])))
    assert len(rows) == 4
    n_row, mean_row, cat_row = rows[1], rows[2], rows[3]
    assert n_row.count("cellx") == 3
    assert mean_row.count("cellx") == 3
    assert cat_row.count("cellx") == 2
    for r in (n_row, mean_row):
        assert re.search(r"\\qr\\li72\\ri0\\f", r)
        assert re.search(r"\\ql\\li0\\ri72\\f", r)
    assert re.search(r"\\qc\\li72\\ri72\\f", cat_row)
    for r in (n_row, mean_row):
        defs = _defs(r)
        assert len(defs) == 3
        assert "clbrdrl" in defs[1]
        assert "clbrdrr" not in defs[1]
        assert "clbrdrl" not in defs[2]
        assert "clbrdrr" in defs[2]
    bottom = "\\clbrdrb\\brdrdb"
    assert mean_row.count(bottom) == 2
    assert n_row.count(bottom) == 0

    def shade(r):
        return re.findall(r"clcbpat[0-9]+", r)
    assert len(shade(n_row)) == 2 and len(set(shade(n_row))) == 1
    assert len(shade(mean_row)) == 2 and len(set(shade(mean_row))) == 1
    assert set(shade(n_row)) != set(shade(mean_row))
    assert shade(cat_row) == shade(n_row)[:1]

    def halves(r):
        return re.sub(r"^.*\\cellx[0-9]+", "", r).split("\\cell")[1:3]
    for h in halves(mean_row):
        assert "\\b " in h and "\\i " in h and "\\cf" in h
    for h in halves(n_row):
        assert "\\i " in h
        assert "\\b " not in h
    fsw = re.findall(r"\\f[0-9]+\\fs16", rows[0])
    assert len(fsw) >= 1
    assert n_row.count(fsw[0] + " ") == 3
    assert mean_row.count(fsw[0] + " ") == 3


def _def(top=None, bottom=None, left=None, right=None):
    def one(side, s):
        return "" if s is None else f"\\clbrdr{side}\\brdr{s[0]}\\brdrw{s[1]}"
    return one("t", top) + one("b", bottom) + one("l", left) + one("r", right) + "\\clvertalb"


# R: FT-IX6805 [FR-IX338]
def test_one_border_is_the_selection_frame():
    df = {"a": ["r1", "r2"], "b": ["x", "y"], "c": ["p", "q"]}
    b = rr.rtf_border(top="single", bottom="double", left="dot", right="dash",
                      inside_h="thick", inside_v=rr.rtf_border_line("single", 30))
    top, dbl, thick, left, right, v30 = (("s", 15), ("db", 15), ("th", 15), ("dot", 15),
                                         ("dash", 15), ("s", 30))

    def defs_of(tbl):
        return [_defs(r) for r in _ds_rows(_render(rr.rtf_document().rtf_tables([tbl])))]
    assert defs_of(rr.rtftable(df, border=b)) == [
        [_def(top, thick, left, v30), _def(top, thick, v30, v30), _def(top, thick, v30, right)],
        [_def(None, thick, left, v30), _def(None, thick, v30, v30),
         _def(None, thick, v30, right)],
        [_def(None, dbl, left, v30), _def(None, dbl, v30, v30), _def(None, dbl, v30, right)]]
    assert defs_of(rr.rtftable(df, border="none").style_zone(body=b)) == [
        [_def()] * 3,
        [_def(top, thick, left, v30), _def(top, thick, v30, v30), _def(top, thick, v30, right)],
        [_def(None, dbl, left, v30), _def(None, dbl, v30, v30), _def(None, dbl, v30, right)]]
    cell = defs_of(rr.rtftable(df, border="none", col_header=[
        [rr.col_cell(0, ""), rr.col_cell([1, 2], "SPAN", border=b)], ["a", "b", "c"]]))
    assert cell[0] == [_def(), _def(top, dbl, left, right)]
    assert cell[1:] == [[_def()] * 3] * 3


# ---- TB ---------------------------------------------------------------------

def _items(n):
    return {"Item": [f"Row {i:02d}" for i in range(1, n + 1)],
            "Value": [str(i) for i in range(1, n + 1)]}


# R: FT-TB6801 [FR-TB184] (the table_plan source is out of scope)
def test_first_rows_shares_the_page_and_paginates_the_rest():
    import inspect
    assert inspect.signature(rr.rtf_tables).parameters["first_rows"].default is None
    base = rr.rtf_document().rtf_tables([_items(3)], titles=["Table 1"])
    hdr = "Item\\cell"

    def pages_of(doc):
        return _render(doc).split("\\page")

    def rows_on(p):
        return [r for r in (f"Row {i:02d}" for i in range(1, 11)) if r in p]

    def make(tables, **kw):
        return base.rtf_tables(tables, titles=["Table 2"], footnotes=["Source note"],
                               page_break=False, **kw)
    for src in (_items(10), rr.rtftable(_items(10))):
        pg = pages_of(make(src, first_rows=4))
        assert len(pg) == 2
        assert rows_on(pg[0]) == [f"Row {i:02d}" for i in range(1, 5)]
        assert rows_on(pg[1]) == [f"Row {i:02d}" for i in range(5, 11)]
        for p in pg:
            assert "Table 2" in p
            assert "Source note" in p
        assert "\\page".join(pg).count(hdr) == 3
        assert pg[1].count(hdr) == 1
        assert "Table 1" in pg[0] and "Table 1" not in pg[1]
    whole = pages_of(make(_items(10)))
    assert len(whole) == 1
    assert rows_on(whole[0]) == [f"Row {i:02d}" for i in range(1, 11)]
    with pytest.raises(ValueError, match="page_break = False"):
        base.rtf_tables(_items(10), first_rows=4)
    with pytest.raises(ValueError, match=re.escape("as_rtftables(first_rows = )")):
        make(rr.as_rtftables(_items(10), split="rows", split_rows=5), first_rows=4)


# ---- DC ---------------------------------------------------------------------

_MARK = {"table": "TBL", "titles": "TTL", "footnotes": "FNT", "header": "HDR",
         "footer": "FTR"}
_KEYS = {
    "font_size_half_points": (list(_MARK), dict(arg=30, section=28, shared=26, option=22,
                                                baseline=18)),
    "row_height_twips": (["table", "header", "footer"],
                         dict(arg=410, section=420, shared=430, option=450, baseline=230)),
    "cell_padding_left_twips": (["table", "header", "footer"],
                                dict(arg=55, section=66, shared=44, option=77, baseline=0)),
    "cell_padding_right_twips": (["table", "header", "footer"],
                                 dict(arg=35, section=36, shared=34, option=37, baseline=0)),
    "markup": (list(_MARK), None),
}


def _text(m):
    return f"{_MARK[m]} >= 1^{{2}}"


def _value(key, s, winner):
    val = _KEYS[key][1]
    if val is not None:
        return val[s]
    return "script" if s == "baseline" else ("relational" if s == winner else "none")


def _table(args, route):
    d = {"A": [_text("table"), "a2"], "B": ["b1", "b2"]}
    if route == "rtftable":
        return rr.rtftable(d, **args)
    if route == "style":
        return rr.rtftable(d, style=rr.rtf_table_style(**args))
    return rr.as_rtftables(d, **args)[0]


def _dc_doc(own, style, route):
    def o(m):
        return own.get(m, {})
    doc = rr.rtf_section(rr.rtf_document(style=style), page=1,
                         header=rr.rtf_header([{"l": _text("header")}], **o("header")),
                         footer=rr.rtf_footer([{"l": _text("footer")}], **o("footer")))
    doc = doc.rtf_tables([_table(o("table"), route)])
    doc = rr.rtf_titles(doc, [_text("titles")], **o("titles"))
    return rr.rtf_footnotes(doc, [_text("footnotes")], **o("footnotes"))


def _observe(txt, key, m):
    line = next(x for x in txt.split("\n") if _MARK[m] + " " in x)
    at = line.index(_MARK[m] + " ")
    before, after = line[:at], line[at:]

    def last(x, word):
        hit = re.findall(rf"\\{word}([0-9]+)", x)
        return int(hit[-1]) if hit else None
    if key == "font_size_half_points":
        fs = last(before, "fs")
        if fs is None:
            m2 = re.search(r"\\widowctrl\\fs([0-9]+)", txt)
            fs = int(m2.group(1)) if m2 else None
        return fs
    if key == "row_height_twips":
        return last(before, "trrh")
    if key == "cell_padding_left_twips":
        return last(before, "li")
    if key == "cell_padding_right_twips":
        return last(before, "ri")
    rel = "\\u8805?" in after
    scr = "{\\super 2}" in after
    return ["none", "script", "relational", "all"][scr + 2 * rel]


def _dc_run(key, mod, sources, route="rtftable"):
    winner = sources[0] if sources else "baseline"

    def v(s):
        return _value(key, s, winner)
    own, sty = {}, {}
    if "arg" in sources:
        own[mod] = {key: v("arg")}
    if "section" in sources:
        sty[mod] = {key: v("section")}
    if "shared" in sources:
        sty[key] = v("shared")
    style = rr.rtf_style(**sty) if sty else None
    opt = {key: v("option")} if "option" in sources else {}
    with _opts(**opt) if opt else contextlib.nullcontext():
        got = _observe(_render(_dc_doc(own, style, route)), key, mod)
    return got, _value(key, winner, winner)


# R: FT-DC6801 [FR-DC315]
def test_the_order_of_the_style_sources():
    ladder = {"none": [], "option": ["option"], "shared": ["shared", "option"],
              "section": ["section", "shared", "option"],
              "arg": ["arg", "section", "shared", "option"]}
    n = 0
    for key, (mods, _) in _KEYS.items():
        for mod in mods:
            for rung, sources in ladder.items():
                got, want = _dc_run(key, mod, sources)
                assert got == want, (key, mod, rung)
                n += 1
            for sources in (["section"], ["shared"], ["arg", "option"], ["section", "option"]):
                got, want = _dc_run(key, mod, sources)
                assert got == want, (key, mod, sources)
                n += 1
        routes = (["style"] if key not in ("font_size_half_points", "markup") else []) + [
            "as_rtftables"]
        for route in routes:
            got, want = _dc_run(key, "table", ["arg", "section", "shared", "option"], route)
            assert got == want, (key, "table", route)
            n += 1
    assert n == 19 * 9 + 8
    for key in _KEYS:
        assert _dc_run(key, "table", ["option"])[0] != _dc_run(key, "table", [])[0], key

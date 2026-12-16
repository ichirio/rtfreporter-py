"""R tests/testthat/test-validation-pairwise-titles.R, ported (P5d batch d).

The title and footnote blocks -- rtf_titles() / rtf_footnotes() with
rtf_style()'s titles / footnotes sections, the block formats and widths -- a
pairwise set (R's .allpairs()) and decision tables, every case checked on
the RTF written.  A block of rows (R's character vector) is a list given as
the one block for every page: ``[rows]``; R's c(l = , r = ) cells a dict.
"""

import itertools

import pytest

import rtfreporter as rr

VT_ALIGN = {"titles": {"def": "c", "sec": "l", "arg": "r"},
            "footnotes": {"def": "l", "sec": "c", "arg": "r"}}
VT_WORD = {"l": "left", "c": "center", "r": "right"}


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
        out.append(dict(zip(reversed(names), combo, strict=True)))
    return [{n: r[n] for n in names} for r in out]


def _rs(doc):
    return rr.generate_rtfreport(doc).replace("\r\n", "\n")


def _vt_table():
    return rr.rtftable({"A": ["a1", "a2"], "B": ["b1", "b2"]}, column_widths_twips=[2000, 3000])


def _vt_rows(block, rows, tokens):
    """The rows to give and the rows expected (R's .vt_rows())."""
    tag = "TTL" if block == "titles" else "FNT"
    tok = {"none": "", "own": " {STUDY}", "page": " p{AUTO_PAGE}"}[tokens]
    tok_out = {"none": "", "own": " XYZ-001", "page": " p\\chpgn "}[tokens]
    first = f"{tag}1 x^{{2}}{tok}"
    if rows == "plain":
        give = [first, "", f"{tag}3"]
        want = [{"tag": f"{tag}1", "text": f"{tag}1 x", "tok": tok_out},
                {"tag": f"{tag}3", "text": f"{tag}3"}]
    elif block == "titles":
        give = [first, {"text": "TTL2 s", "align": "center", "bold": False, "italic": True,
                        "underline": True, "row_height_twips": 500}]
        want = [{"tag": "TTL1", "text": "TTL1 x", "tok": tok_out},
                {"tag": "TTL2", "text": "TTL2 s", "align": "c", "bold": False, "italic": True,
                 "height": 500}]
    else:
        give = [first, {"columns": {"l": "FNT2L", "r": "FNT2R"}, "row_height_twips": 500}]
        want = [{"tag": "FNT1", "text": "FNT1 x", "tok": tok_out},
                {"tag": "FNT2L", "cells": {"l": "FNT2L", "r": "FNT2R"}, "height": 500}]
    return give, want


def _vt_build(cs, give):
    b = cs["block"]
    al = VT_ALIGN[b]
    shared = {("title_format" if b == "titles" else "footnote_format"): cs["form"]}
    if cs["width"] != "content":
        w = {"page": "page", "half": 0.5, "twips": 3000}[cs["width"]]
        shared["title_width" if b == "titles" else "footnote_width"] = w
    sec = {}
    if cs["align"] in ("section", "both"):
        sec["align"] = VT_WORD[al["sec"]]
    if cs["height"] in ("section", "both"):
        sec["row_height_twips"] = 380
    if cs["markup"] == "section":
        sec["markup"] = "none"
    if sec:
        shared[b] = sec
    doc = rr.rtf_document(style=rr.rtf_style(**shared), tokens={"STUDY": "XYZ-001"})
    doc = rr.rtf_tables(doc, [_vt_table() for _ in range(int(cs["pages"]))])
    kw = {}
    if cs["align"] in ("arg", "both"):
        kw["align"] = VT_WORD[al["arg"]]
    if cs["height"] in ("arg", "both"):
        kw["row_height_twips"] = 400
    if cs["markup"] == "arg":
        kw["markup"] = "none"
    fn = rr.rtf_titles if b == "titles" else rr.rtf_footnotes
    return _rs(fn(doc, [give], **kw))


def _vt_lines(txt, tag):
    import re
    return [ln for ln in txt.split("\n")
            if re.search(re.escape(tag) + "[^0-9A-Z]", ln) or ln.endswith(tag)]


def _vt_check(cs):
    """The problems of one case (R's .vt_check()); empty when right."""
    give, want = _vt_rows(cs["block"], cs["rows"], cs["tokens"])
    txt = _vt_build(cs, give)
    al = VT_ALIGN[cs["block"]]
    blk_align = (al["arg"] if cs["align"] in ("arg", "both")
                 else al["sec"] if cs["align"] == "section" else al["def"])
    blk_h = 400 if cs["height"] in ("arg", "both") else 380 if cs["height"] == "section" else 230
    width = {"content": 5000, "page": 13680, "half": 6840, "twips": 3000}[cs["width"]]
    markup_none = cs["markup"] != "inherit"
    bad = []
    for w in want:
        ln = _vt_lines(txt, w["tag"])
        if len(ln) != int(cs["pages"]):
            bad.append(f"{w['tag']}: {len(ln)} lines, want {cs['pages']}")
            continue
        line = ln[0]
        tbl = cs["form"] == "table"
        if line.startswith("\\trowd") != tbl:
            bad.append(f"{w['tag']} form")
        if tbl:
            h = w.get("height", blk_h)
            if f"\\trrh{h}\\" not in line:
                bad.append(f"{w['tag']} height")
            if f"\\cellx{width}\\" not in line:
                bad.append(f"{w['tag']} width")
        elif "\\cellx" in line or "\\trrh" in line:
            bad.append(f"{w['tag']} text form has a cell")
        if "cells" in w:
            for s, v in w["cells"].items():
                if f"\\q{s}\\li0\\ri0 {v}\\cell" not in line:
                    bad.append(f"{w['tag']} cell {s}")
            continue
        a = w.get("align", blk_align)
        if f"\\q{a}\\li0\\ri0 " not in line:
            bad.append(f"{w['tag']} align")
        bold = cs["block"] == "titles" and w.get("bold") is not False
        if ("\\b " in line) != bold:
            bad.append(f"{w['tag']} bold")
        if w.get("italic") and "\\i \\ul " not in line:
            bad.append(f"{w['tag']} italic")
        if w["text"] not in line:
            bad.append(f"{w['tag']} text")
        if "tok" in w:
            sup = "^\\{2\\}" if markup_none else "{\\super 2}"
            if w["text"] + sup + w["tok"] not in line:
                bad.append(f"{w['tag']} markup/tokens")
    return bad


_CAND = [r for r in _expand_grid(
    block=["titles", "footnotes"], form=["text", "table"], rows=["plain", "styled"],
    align=["none", "arg", "section", "both"], width=["content", "page", "half", "twips"],
    height=["none", "arg", "section", "both"], markup=["inherit", "arg", "section"],
    tokens=["none", "own", "page"], pages=["1", "2"])
    if not (r["block"] == "footnotes" and r["rows"] == "styled" and r["form"] == "text")]
_SET, _NEED, _COVERED = _allpairs(_CAND)


# R: FT-DC290 (the set: every pair covered)
def test_pairwise_titles_set_covers_every_pair():
    assert len(_CAND) == 8064
    assert _COVERED == _NEED
    assert len(_SET) < 40


# R: FT-DC290 [FR-DC189 FR-DC195 FR-DC206 FR-DC211 FR-DC283 FR-DC303 FR-DC305
# FR-DC311 FR-TB176 FR-DC357]
@pytest.mark.parametrize("cs", _SET, ids=[" / ".join(r.values()) for r in _SET])
def test_block_form_rows_align_width_height_markup_tokens_pages_pairwise(cs):
    assert _vt_check(cs) == []


_WIDTH_ROWS = [(None, None, 5000), ("page", None, 13680), (0.25, None, 3420), (1, None, 13680),
               (2, None, 2), (7000, None, 7000), (None, "page", 13680), (3000, "page", 3000)]


# R: FT-DC291 [FR-DC311 FR-DC315 FR-DC357]
@pytest.mark.parametrize("b", ["titles", "footnotes"])
@pytest.mark.parametrize("form", ["table", "text"])
@pytest.mark.parametrize("style, opt, want", _WIDTH_ROWS)
def test_block_width_from_rtf_style_the_option_and_the_default(b, form, style, opt, want):
    key = "title" if b == "titles" else "footnote"
    old = rr.rtfreporter_options(**{f"{key}_width": opt}) if opt is not None else None
    try:
        sty = {f"{key}_format": form}
        if style is not None:
            sty[f"{key}_width"] = style
        doc = rr.rtf_tables(rr.rtf_document(style=rr.rtf_style(**sty)), [_vt_table()])
        doc = rr.rtf_titles(doc, "TTL1 w") if b == "titles" else rr.rtf_footnotes(doc, "FNT1 w")
        txt = _rs(doc)
    finally:
        if old is not None:
            rr.rtfreporter_options(**old)
    ln = _vt_lines(txt, "TTL1" if b == "titles" else "FNT1")
    assert len(ln) == 1
    if form == "table":
        assert f"\\cellx{want}\\" in ln[0]
    else:
        assert "\\cellx" not in ln[0]


# R: FT-DC292 [FR-DC206 FR-DC211 FR-DC358]
@pytest.mark.parametrize("row, align, want", [
    ("FQ1", None, {"l": "FQ1"}),
    ("FQ2", "center", {"c": "FQ2"}),
    ("FQ3", "right", {"r": "FQ3"}),
    ({"l": "FQ4a", "r": "FQ4b"}, "right", {"l": "FQ4a", "r": "FQ4b"}),
    ({"c": "FQ5m"}, "left", {"c": "FQ5m"}),
    ({"l": "FQ6a", "c": "FQ6m", "r": "FQ6b"}, "center", {"l": "FQ6a", "c": "FQ6m", "r": "FQ6b"}),
])
def test_where_a_footnote_rows_cells_land_with_the_blocks_align(row, align, want):
    import re
    doc = rr.rtf_tables(rr.rtf_document(), [_vt_table()])
    doc = rr.rtf_footnotes(doc, [[row, "FNTEND"]], align=align)
    first = next(iter(want.values()))
    ln = [x for x in _rs(doc).split("\n") if first in x]
    assert len(ln) == 1
    for s, v in want.items():
        assert f"\\q{s}\\li0\\ri0 {v}\\cell" in ln[0]
    # the cells share the block's width: the last \cellx is the content's
    cx = [int(v) for v in re.findall(r"\\cellx([0-9]+)", ln[0])]
    assert cx[-1] == 5000
    assert len(cx) == len(want)

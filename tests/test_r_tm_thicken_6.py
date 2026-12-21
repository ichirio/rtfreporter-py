"""Port of R tests/testthat/test-tm-thicken-6.R (the document and its
helpers): one test per R block, named after it."""

import contextlib
import inspect
import os
import re

import pytest

import rtfreporter as rr


def _tb():
    return {"A": ["1", "2"], "B": ["x", "y"]}


def _render(doc):
    return doc.generate_rtfreport().replace("\r\n", "\n")


def _lines(txt, what):
    return [x for x in txt.split("\n") if what in x]


@contextlib.contextmanager
def _opts(**kw):
    old = rr.rtfreporter_options(**kw)
    try:
        yield
    finally:
        rr.rtfreporter_options(**old)


def _msg(fn, *a, **kw):
    with pytest.raises((ValueError, TypeError)) as e:
        fn(*a, **kw)
    return str(e.value)


# R: FT-DC5601 [FR-DC110]
def test_watermark_argument_checks():
    msg = "`watermark` must be an rtf_watermark object, a single string, or None for none."
    for bad in ([1, 2], ["A", "B"], 1, []):
        assert _msg(rr.rtf_document, watermark=bad) == msg, bad
    rr.rtf_document(watermark="DRAFT")
    rr.rtf_document(watermark=None)
    rr.rtf_document(watermark=rr.rtf_watermark("DRAFT"))


# R: FT-DC5602 [FR-DC114] (R's NA has no Python form)
def test_program_fallback_must_be_one_string():
    msg = ("`program_fallback` must be a single string: the path of the program that writes "
           "the file.")
    for bad in (1, "", ["a.py", "b.py"]):
        assert _msg(rr.rtf_document, program_fallback=bad) == msg, bad
    rr.rtf_document(program_fallback="work/t_dm.py")
    rr.rtf_document(program_fallback=None)


# R: FT-DC5603 [FR-DC230]
def test_watermark_font_checks():
    assert _msg(rr.rtf_watermark, "X", font=["A", "B"]) == (
        "`font` must be None or one font-family name.")
    assert _msg(rr.rtf_watermark, "X", font={"latin": "A", "bad": "B"}) == (
        '`font`: unknown font slot(s) "bad"; use latin, hansi, east_asian, complex.')
    assert _msg(rr.rtf_watermark, "X", font={"latin": "A", "bad": "B", "worse": "C"}) == (
        '`font`: unknown font slot(s) "bad", "worse"; use latin, hansi, east_asian, complex.')
    rr.rtf_watermark("X", font="Arial")
    rr.rtf_watermark("X", font=None)
    rr.rtf_watermark("X", font={"latin": "Arial", "east_asian": "MS Mincho"})


# R: FT-DC5604 [FR-DC102]
def test_font_table_declares_the_fonts():
    txt0 = _render(rr.rtf_document().rtf_tables(_tb()))
    assert txt0.count("{\\fonttbl{\\f0\\fnil\\fcharset0 Courier New;}}") == 1
    with _opts(font="Verdana"):
        assert _render(rr.rtf_document().rtf_tables(_tb())).count(
            "{\\fonttbl{\\f0\\fnil\\fcharset0 Verdana;}}") == 1
    doc = rr.rtf_document(font_table=[{"name": "Arial"}, {"name": "Times New Roman"}])
    txt = _render(doc.rtf_tables(_tb()))
    assert txt.count("{\\fonttbl{\\f0\\fnil\\fcharset0 Arial;}"
                     "{\\f1\\fnil\\fcharset0 Times New Roman;}}") == 1
    assert "\\deff0" in txt
    cell = _lines(txt, "1\\cell")
    assert len(cell) == 1
    assert "\\f1" not in cell[0]
    assert "Courier" not in txt


# R: FT-DC5605 [FR-DC103]
def test_font_table_slot_names():
    slots = {"latin": "Arial", "east_asian": "MS Gothic", "complex": "Arial", "hansi": "Calibri"}
    txt = _render(rr.rtf_document(font_table=[{"name": slots}]).rtf_tables(_tb()))
    assert txt.count("{\\fonttbl{\\f0\\fnil\\fcharset0 Arial;}{\\f1\\fnil\\fcharset0 Calibri;}"
                     "{\\f2\\fnil\\fcharset0 MS Gothic;}}") == 1
    assert "\\adeff0\\stshfdbch2\\stshfloch0\\stshfhich1\\stshfbi0" in txt
    cell = _lines(txt, "1\\cell")
    assert "\\rtlch\\af0\\ltrch\\hich\\af1\\dbch\\af2\\loch\\f0 1\\cell" in cell[0]
    one = _render(rr.rtf_document(font_table=[{"name": "Arial"}]).rtf_tables(_tb()))
    assert "{\\fonttbl{\\f0\\fnil\\fcharset0 Arial;}}" in one
    # the header's document defaults all name the one family (#1110)
    assert "\\adeff0\\stshfdbch0\\stshfloch0\\stshfhich0\\stshfbi0\\uc1" in one
    # (the style sheet's Normal style names it per slot, R #1224; no run does)
    runs = "\n".join(x for x in one.split("\n") if not x.startswith("{\\stylesheet"))
    assert "\\dbch" not in runs
    assert "\\ql\\li0\\ri0 1\\cell" in one
    latin = _render(rr.rtf_document(font_table=[{"name": {"latin": "Arial"}}]).rtf_tables(_tb()))
    assert "{\\fonttbl{\\f0\\fnil\\fcharset0 Arial;}}" in latin


# R: FT-DC5606 [FR-DC105]
def test_color_table_declares_colours_by_index():
    default = _render(rr.rtf_document().rtf_tables(_tb()))
    assert default.count("{\\colortbl;\\red0\\green0\\blue0;\\red255\\green255\\blue255;}") == 1
    doc = rr.rtf_document(color_table=["#000000", "#1F4E79"]).rtf_tables(
        rr.rtftable(_tb(), col_spec=[{"col": 0, "color": "#1F4E79"}]))
    txt = _render(doc)
    assert txt.count("{\\colortbl;\\red0\\green0\\blue0;\\red255\\green255\\blue255;"
                     "\\red31\\green78\\blue121;}") == 1
    assert "\\cf3 1\\cf1 \\cell" in txt
    rep3 = _render(rr.rtf_document(color_table=["#000000", "#FFFFFF", "#1F4E79"])
                   .rtf_tables(_tb()))
    assert rep3.count("\\red0\\green0\\blue0;") == 1
    assert rep3.count("\\red255\\green255\\blue255;") == 1
    assert rep3.count("\\red31\\green78\\blue121;") == 1
    hdr = rr.rtf_header([{"l": "H"}], border=rr.rtf_border(
        bottom=rr.rtf_border_line("single", 15, color="#00AA00")))
    auto = _render(rr.rtf_section(rr.rtf_document(), page=1, header=hdr, footer=None)
                   .rtf_tables(rr.rtftable(_tb(), col_spec=[{"col": 1, "color": "#FF0000"}])))
    assert "\\red0\\green170\\blue0;" in auto
    assert "\\red255\\green0\\blue0;" in auto


# R: FT-DC5607 [FR-DC115]
def test_own_tokens_fill_bands_titles_and_footnotes():
    def mk(**kw):
        d = rr.rtf_document(**kw)
        d = rr.rtf_section(d, page=1,
                           header=rr.rtf_header([{"l": "H {STUDY}", "r": "C {CUTOFF}"}]),
                           footer=rr.rtf_footer([{"l": "F {STUDY}"}]))
        return d.rtf_tables(_tb(), titles=["T {STUDY} / {CUTOFF}"],
                            footnotes=[["N {CUTOFF}"]])
    doc = mk(tokens={"STUDY": "ABC-123", "CUTOFF": "01JUN2026"})
    assert doc.tokens == {"STUDY": "ABC-123", "CUTOFF": "01JUN2026"}
    txt = _render(doc)
    for s in ("H ABC-123\\cell", "C 01JUN2026\\cell", "F ABC-123\\cell",
              "T ABC-123 / 01JUN2026", "N 01JUN2026\\cell"):
        assert s in txt, s
    assert "STUDY" not in txt
    assert "CUTOFF" not in txt
    assert rr.rtf_document().tokens is None
    none = _render(mk())
    assert "H \\{STUDY\\}\\cell" in none
    assert "N \\{CUTOFF\\}\\cell" in none
    assert "ABC-123" not in none


# R: FT-DC5608 [FR-DC281]
def test_datetime_token_format_and_fixed_time():
    def mk():
        return rr.rtf_document().rtf_tables(
            [rr.rtftable({"A": ["p1"]}), rr.rtftable({"A": ["p2"]})],
            titles=["D1 {DATETIME} D2 {DATETIME:%Y-%m-%d} D3 {DATETIME:%H%M%S}"])
    with _opts(render_time="2026-09-25 10:05:07", datetime_format=None):
        d = _lines(_render(mk()), "D1 ")
        assert len(d) == 2
        assert d[0] == d[1]
        assert "D1 25Sep2026  10:05 D2 2026-09-25 D3 100507" in d[0]
        with _opts(datetime_format="%Y/%m/%d"):
            assert "D1 2026/09/25 D2 2026-09-25 D3 100507" in _render(mk())
    with _opts(render_time=None, datetime_format="%Y%m%d%H%M%S"):
        d3 = _lines(_render(mk()), "D1 ")
        assert len(d3) == 2
        assert d3[0] == d3[1]
        assert re.search(r"D1 20[0-9]{12} ", d3[0])


# R: FT-DC5609 [FR-DC311]
def test_title_and_footnote_format_and_width():
    def mk(style=None):
        return rr.rtf_document(style=style).rtf_tables(_tb(), titles=["TTL"],
                                                       footnotes=[["FNO"]])

    def row_of(txt, what):
        return _lines(txt, what)[0]

    def is_table(line):
        return "\\trowd" in line or "\\row" in line
    d = _render(mk())
    assert not is_table(row_of(d, "TTL"))
    assert is_table(row_of(d, "FNO"))
    alt = _render(mk(rr.rtf_style(title_format="table", footnote_format="text")))
    assert is_table(row_of(alt, "TTL"))
    assert not is_table(row_of(alt, "FNO"))
    with _opts(title_format="table", footnote_format="text"):
        opt = _render(mk())
        assert is_table(row_of(opt, "TTL"))
        assert not is_table(row_of(opt, "FNO"))
        st = _render(mk(rr.rtf_style(title_format="text", footnote_format="table")))
        assert not is_table(row_of(st, "TTL"))
        assert is_table(row_of(st, "FNO"))

    def last_x(line):
        return int(re.findall(r"(?<=\\cellx)[0-9]+", line)[-1])

    def w(**kw):
        return _render(mk(rr.rtf_style(title_format="table", footnote_format="table", **kw)))
    tw = w(title_width=5000, footnote_width=4000)
    assert last_x(row_of(tw, "TTL")) == 5000
    assert last_x(row_of(tw, "FNO")) == 4000
    fr = w(title_width=0.5, footnote_width=0.25)
    assert last_x(row_of(fr, "TTL")) == 6840
    assert last_x(row_of(fr, "FNO")) == 3420
    pg = w(title_width="page", footnote_width="page")
    assert last_x(row_of(pg, "TTL")) == 13680
    assert last_x(row_of(pg, "FNO")) == 13680
    with _opts(title_width=5000, footnote_width=0.5):
        ow = w()
        assert last_x(row_of(ow, "TTL")) == 5000
        assert last_x(row_of(ow, "FNO")) == 6840


def _read(p):
    with open(p, encoding="utf-8") as fh:
        return fh.read().splitlines()


def _write(p, s):
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(s + "\n")


# R: FT-DC5610 [FR-DC252]
def test_replace_text_backup(tmp_path):
    p = str(tmp_path / "a.rtf")
    bak = p + ".bak"
    _write(p, "one two")
    rr.rtf_replace_text(p, "one", "1")
    assert _read(p) == ["1 two"]
    assert _read(bak) == ["one two"]
    assert inspect.signature(rr.rtf_replace_text).parameters["backup"].default is True
    os.remove(bak)
    _write(p, "one two")
    rr.rtf_replace_text(p, "one", "1", backup=True)
    assert _read(bak) == ["one two"]
    os.remove(bak)
    _write(p, "one two")
    rr.rtf_replace_text(p, "one", "1", backup=False)
    assert _read(p) == ["1 two"]
    assert not os.path.exists(bak)
    for b in (True, False):
        q = str(tmp_path / f"out-{b}.rtf")
        _write(p, "one two")
        rr.rtf_replace_text(p, "one", "1", output_file=q, backup=b)
        assert _read(q) == ["1 two"]
        assert _read(p) == ["one two"]
        assert not os.path.exists(bak)
        assert not os.path.exists(q + ".bak")


# R: FT-DC5611 [FR-DC253] (Python's re stands for R's Perl syntax)
def test_replace_text_fixed_or_regex(tmp_path):
    p = str(tmp_path / "a.rtf")
    assert inspect.signature(rr.rtf_replace_text).parameters["use_regex"].default is False
    for target, regex, want in (("a.b", None, "Z axb a+b"), ("a+b", False, "a.b axb Z"),
                                ("[a-z]", None, "a.b axb a+b"), ("a.b", True, "Z Z Z")):
        _write(p, "a.b axb a+b")
        kw = {} if regex is None else {"use_regex": regex}
        rr.rtf_replace_text(p, target, "Z" if target != "[a-z]" else "Q", **kw)
        assert _read(p) == [want], target
    _write(p, "price 10 and 20 EUR")
    rr.rtf_replace_text(p, "[0-9]+(?= EUR)", "N", use_regex=True)
    assert _read(p) == ["price 10 and N EUR"]

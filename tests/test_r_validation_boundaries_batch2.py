"""R tests/testthat/test-validation-boundaries-batch2.R, ported (P5d batch d).

Equivalence classes and boundary values of rtf_titles(), rtf_footnotes(),
rtf_header(), rtf_footer(), rtf_style() and the as_rtftables() arguments
batch 1 left.  Each R case is one parametrized case, its id "<arg>=<class>"
as R labels it.  In Python's terms: R's NULL is None, an NA is
``float("nan")`` (an NA row or name ``None``), a data.frame a dict of
columns, character(0) / list() is [], c(l = "x") a dict; a block of title
rows (R's character vector) is a list inside the list of blocks.  Positions
are 0-based.  The plan_*() blocks (FT-PL967..FT-PL972) are out of scope.
"""

import re

import pytest

import rtfreporter as rr

NA = float("nan")
KANJI2 = "明朝"                                 # a font family in kanji (Mincho)


def _eb2_df():
    return {"Param": ["Age", "Weight"], "Value": [">=65^{2}", None]}


def _eb2_grp():
    return {"G": ["Age", "  Mean", "  SD", "Sex", "  F", "  M"],
            "V": ["40", "41", "3", "x", "5", "6"]}


def _d1():
    return rr.rtf_tables(rr.rtf_document(), _eb2_df())


def _d2():
    return rr.rtf_tables(rr.rtf_document(), [rr.rtftable(_eb2_df()), rr.rtftable(_eb2_df())])


def _nb(n):
    return "\u00a0" * n


def _rtf(doc):
    return rr.generate_rtfreport(doc).replace("\r\n", "\n")


def _cellx1(x):
    """The first \\cellx of the file: the header (or footer) band's width."""
    m = re.search(r"\\cellx[0-9]+", x)
    return m.group(0) if m else ""


def C(arg, cls, val, expect, chk=None, more=None):          # noqa: N802 (R's names)
    """One case (R's .eb2_case()): `expect` is "ok:<regex>" (the file
    matches), "no:<regex>", "ok" (chk(file)), "obj" (chk(object)) or
    "error:<regex>"."""
    return pytest.param(arg, val, expect, chk, more or {}, id=f"{arg}=<{cls}>")


def E(arg, cls, val, pat, more=None):                       # noqa: N802
    return C(arg, cls, val, "error:" + pat, more=more)


def O(arg, cls, val, chk, more=None):                       # noqa: N802, E743
    return C(arg, cls, val, "obj", chk=chk, more=more)


def _eb2_run(arg, val, expect, chk, more, run):
    """Run one case (R's .eb2_run()); run(args, obj)."""
    args = {arg: val, **more}
    kind, _, pat = expect.partition(":")
    obj = expect == "obj"
    if kind == "error":
        with pytest.raises((TypeError, ValueError)) as e:
            run(args, obj)
        assert re.search(pat, str(e.value)), str(e.value)
        return
    res = run(args, obj)
    if kind == "no":
        assert not re.search(pat, res)
    elif kind in ("ok", "obj") and not pat:
        assert chk(res)
    else:
        assert re.search(pat, res)


FS = r"^`rtf_titles\(font_size_half_points\)` must be a single positive integer"
RH = r"^`rtf_titles\(row_height_twips\)` must be a single non-negative integer"
FNT = r"^`rtf_titles\(font\)` must be a single font family name"
AL = r'^`rtf_titles\(align\)` must be "left", "center" or "right"'
MK = "^`markup` must be a subset"
BLANK = r"\\pard\\qc\\li0\\ri0 \\b \\b0 \\par"


# R: FT-DC284 [FR-DC186 FR-DC187 FR-DC188 FR-DC189 FR-DC192 FR-DC193 FR-DC194
# FR-DC195 FR-DC196 FR-DC197 FR-DC198 FR-DC199 FR-DC200 FR-DC201 FR-DC355 FR-TB600]
@pytest.mark.parametrize("arg, val, expect, chk, more", [
    # (Python's message: "`doc` must be an RtfDocument." as in
    # tests/test_r_validation_audit_document.py)
    E("doc", "another type", [], "^`doc` must be an RtfDocument"),
    E("doc", "no content", rr.rtf_document(), "^Cannot set titles before any content has been added"),
    C("titles", "valid string", "Table 1", r"ok:Table 1\\b0"),
    C("titles", "length 1 for 2 pages", ["Tcommon"], "ok", chk=lambda x: x.count("Tcommon") == 2,
      more={"doc": _d2()}),
    C("titles", "n for n", ["TA", "TB"], r"ok:TB\\b0", more={"doc": _d2()}),
    E("titles", "wrong length", ["A", "B"], "^`titles` has 2 blocks but the document has 1 page:"),
    E("titles", "length 0", [], "^`titles` has 0 blocks but the document has 1 page"),
    E("titles", "NULL", None, r"^`titles` must be a list \(one block per page\)"),
    E("titles", "another type", 1, "^`titles` must be a list"),
    E("titles", "NA", NA, "^`titles` must be a list"),
    C("titles", "empty string", "", r"ok:\\pard\\qc\\li0\\ri0\\par"),
    C("titles", "character length 0", [[]], r"no:\\pard\\qc"),
    # a None row (R's NA) is a blank row; Python writes it as an empty row
    # ("\pard\qc\li0\ri0\par"), R as an empty bold one (BLANK)
    C("titles", "NA row", [["TT", None]], "ok", chk=lambda x: bool(
        re.search(r"TT\\b0 \\par\n\\pard\\qc\\li0\\ri0\\par", x))
      and not re.search(r"\\b NA\\b0", x)),
    C("titles", "non-ASCII", "試験", r"ok:\\u-30106\?\\u-26093\?"),
    C("titles", "long", "x" * 500, "ok:" + "x" * 500 + r"\\b0"),
    O("font_size_half_points", "1 (min)", 1, lambda d: d.title_style["font_size_half_points"] == 1),
    E("font_size_half_points", "0", 0, FS),
    E("font_size_half_points", "negative", -1, FS),
    E("font_size_half_points", "Inf", float("inf"), FS),
    E("font_size_half_points", "length 2", [18, 20], FS),
    E("font_size_half_points", "length 0", [], FS),
    O("row_height_twips", "0 (min)", 0, lambda d: d.title_style["row_height_twips"] == 0),
    E("row_height_twips", "negative", -1, RH),
    E("row_height_twips", "Inf", float("inf"), RH),
    E("row_height_twips", "above the integer range", 3e9, RH),
    E("row_height_twips", "length 0", [], RH),
    C("markup", "none", "none", r"ok:x\^\\\{2\\\}", more={"titles": "x^{2}"}),
    C("markup", "all", "all", r"ok:x\\u8805", more={"titles": "x>=1"}),
    E("markup", "prefix", "scr", MK),
    E("markup", "unknown", "bogus", MK),
    E("markup", "empty string", "", MK),
    C("font", "non-ASCII", KANJI2, r"ok:\\fcharset128 \\'96\\'be\\'92\\'a9;"),
    E("font", "empty string", "", FNT),
    E("font", "NA", NA, FNT),
    E("font", "length 0", [], FNT),
    E("font", "unnamed length 2", ["Arial", "Courier New"], FNT),
    E("font", "a number", 1, FNT),
    E("font", "unknown slot", {"latin": "Arial", "bogus": "X"},
      r'^`rtf_titles\(font\)`: unknown font slot\(s\) "bogus"'),
    E("font", "no latin slot", {"east_asian": "MS Mincho"},
      r"^`rtf_titles\(font\)` must name a `latin` font"),
    C("align", "valid", "right", r"ok:\\pard\\qr"),
    E("align", "another case", "Center", AL),
    E("align", "prefix", "cent", AL),
    E("align", "NA", NA, AL),
    E("align", "length 2", ["left", "left"], AL),
    E("align", "length 0", [], AL),
    E("align", "a number", 1, AL),
    E("align", "unknown", "justify", AL),
])
def test_rtf_titles_argument_classes_and_boundaries(arg, val, expect, chk, more):
    def run(args, obj):
        args = {"doc": _d1(), "titles": "Table 1", **args}
        d = rr.rtf_titles(**args)
        return d if obj else _rtf(d)
    _eb2_run(arg, val, expect, chk, more, run)


# Python writes the call as rtf_footnotes(border=) (R: "rtf_footnotes(border = )")
BD = r"^`rtf_footnotes\(border=\)` must be None or an rtf_border\(\) object"
ALF = r'^`rtf_footnotes\(align\)` must be "left", "center" or "right"'


# R: FT-DC285 [FR-DC203 FR-DC204 FR-DC205 FR-DC206 FR-DC207 FR-DC213 FR-DC214
# FR-DC215 FR-DC216 FR-DC217 FR-DC218 FR-DC219 FR-TB600]
@pytest.mark.parametrize("arg, val, expect, chk, more", [
    E("doc", "another type", [], "^`doc` must be an RtfDocument"),
    E("doc", "no content", rr.rtf_document(),
      "^Cannot set footnotes before any content has been added"),
    C("footnotes", "valid string", "Source: ADSL", "ok:Source: ADSL"),
    C("footnotes", "length 1 for 2 pages", ["Fcommon"], "ok",
      chk=lambda x: x.count("Fcommon") == 2, more={"doc": _d2()}),
    O("footnotes", "NULL element", [None], lambda d: d._pages[0].get("footnote") is None),
    C("footnotes", "l / r cells", [[{"l": "LEFTX", "r": "RIGHTX"}]], "ok:RIGHTX"),
    E("footnotes", "a cell named left", [[{"left": "L"}]],
      "^A footnote row may only be named l / c / r; got 'left'"),
    C("footnotes", "non-ASCII", "試験", r"ok:\\u-30106\?\\u-26093\?"),
    C("footnotes", "long", "y" * 500, "ok:" + "y" * 500),
    E("footnotes", "NULL", None, r"^`footnotes` must be a list \(one block per page\)"),
    E("footnotes", "another type", 1, "^`footnotes` must be a list"),
    E("footnotes", "length 0", [], "^`footnotes` has 0 blocks but the document has 1 page"),
    E("footnotes", "3 for 2", ["A", "B", "C"],
      "^`footnotes` has 3 blocks but the document has 2 pages", more={"doc": _d2()}),
    O("border", "valid", rr.rtf_border(top=True),
      lambda d: isinstance(d.footnote_style["border"], rr.Border)),
    E("border", "a string", "top", BD),
    E("border", "TRUE", True, BD),
    E("border", "NA", NA, BD),
    E("border", "a plain dict", {"top": True}, BD),
    E("font_size_half_points", "0", 0,
      r"^`rtf_footnotes\(font_size_half_points\)` must be a single positive integer"),
    E("row_height_twips", "negative", -1,
      r"^`rtf_footnotes\(row_height_twips\)` must be a single non-negative integer"),
    E("align", "unknown", "middle", ALF),
    E("align", "NA", NA, ALF),
    E("font", "empty string", "", r"^`rtf_footnotes\(font\)` must be a single font family name"),
    E("markup", "unknown", "bogus", "^`markup` must be a subset"),
])
def test_rtf_footnotes_argument_classes_and_boundaries(arg, val, expect, chk, more):
    def run(args, obj):
        args = {"doc": _d1(), "footnotes": "Source: ADSL", **args}
        d = rr.rtf_footnotes(**args)
        return d if obj else _rtf(d)
    _eb2_run(arg, val, expect, chk, more, run)


WT = r"^`width_twips` must be a single non-negative integer \(twips\) or None"
WD = r'^`width` must be "content", "page", a fraction in \(0, 1\], or twips'
DR = "^`drop_empty_rows` must be True or False"
CO = "^`color` must be None or a 6-digit hex colour"
BDB = "^`border` must be None or an rtf_border object"


def _first(n):
    return lambda x: _cellx1(x) == f"\\cellx{n}"


def _band_cases(fn):
    """The cases of rtf_header() and rtf_footer(), which take the same
    arguments (R's .eb2_band_cases())."""
    return [
        C("rows", "valid", {"l": "Study XYZ", "r": "Page {AUTO_PAGE}"}, "ok",
          chk=lambda x: "Study XYZ" in x and "Page " in x),
        C("rows", "unnamed string", "HDRX", "ok:HDRX"),
        O("rows", "n rows", [{"l": "A"}, {"c": "B"}, {"r": "C"}], lambda b: len(b.rows) == 3),
        O("rows", "length 0", [], lambda b: len(b.rows) == 0),
        C("rows", "non-ASCII", {"l": "試験"}, r"ok:\\u-30106\?\\u-26093\?"),
        C("rows", "long", {"l": "y" * 400}, "ok:" + "y" * 400),
        # R: "a named character vector or list of named vectors"
        E("rows", "NULL", None, "^`rows` must be a dict of named cells or a list of them"),
        E("rows", "another type", 1, "^`rows` must be a dict of named cells or a list of them"),
        E("rows", "a cell named left", {"left": "A"},
          rf"^`{fn}\(\)` row 1: a cell may only be named l, c or r"),
        E("rows", "a row height of -1", [{"columns": {"l": "A"}, "row_height_twips": -1}],
          rf"^`{fn}\(\)` row 1's `row_height_twips` must be"),
        E("rows", "a row colour name", [{"columns": {"l": "A"}, "color": "red"}],
          rf"^`{fn}\(\)` row 1's `color` must be None or a 6-digit hex colour"),
        O("border", "valid", rr.rtf_border(bottom=True), lambda b: isinstance(b.border, rr.Border)),
        O("border", "NULL", None, lambda b: b.border is None and b.border_default is False),
        E("border", "a string", "top", BDB),
        E("border", "TRUE", True, BDB),
        E("border", "NA", NA, BDB),
        C("width_twips", "valid", 5000, "ok", chk=_first(5000)),
        E("width_twips", "negative", -1, WT),
        E("width_twips", "a fraction", 1.5, WT),
        E("width_twips", "NA", NA, WT),
        E("width_twips", "Inf", float("inf"), WT),
        E("width_twips", "a string", "5000", WT),
        E("width_twips", "length 2", [1, 2], WT),
        E("width_twips", "length 0", [], WT),
        C("width", "page", "page", "ok", chk=_first(13680)),
        C("width", "fraction inside", 0.5, "ok", chk=_first(6840)),
        C("width", "fraction max", 1, "ok", chk=_first(13680)),
        C("width", "twips, smallest", 2, "ok", chk=_first(2)),
        C("width", "twips", 5000, "ok", chk=_first(5000)),
        E("width", "just above the max fraction", 1.01, WD),
        E("width", "a fraction of twips", 1.5, WD),
        E("width", "Inf", float("inf"), WD),
        E("width", "NaN", NA, WD),
        E("width", "0", 0, WD),
        E("width", "negative", -0.5, WD),
        E("width", "another case", "Page", WD),
        E("width", "prefix", "pag", WD),
        E("width", "length 2", [0.5, 1], WD),
        E("width", "length 0", [], WD),
        E("width", "TRUE", True, WD),
        O("font_size_half_points", "1 (min)", 1, lambda b: b.font_size_half_points == 1),
        E("font_size_half_points", "0", 0, "font_size_half_points\\)?` must be a single positive integer"),
        E("font_size_half_points", "Inf", float("inf"),
          "font_size_half_points\\)?` must be a single positive integer"),
        O("row_height_twips", "0 (min)", 0, lambda b: b.row_height_twips == 0),
        E("row_height_twips", "negative", -1, "^`row_height_twips` must be a single non-negative integer"),
        E("row_height_twips", "Inf", float("inf"),
          "^`row_height_twips` must be a single non-negative integer"),
        O("cell_padding_top_twips", "0 (min)", 0, lambda b: b.cell_padding_top_twips == 0),
        E("cell_padding_top_twips", "negative", -1,
          "cell_padding_top_twips\\)?` must be a single non-negative integer"),
        E("cell_padding_top_twips", "Inf", float("inf"),
          "cell_padding_top_twips\\)?` must be a single non-negative integer"),
        C("font", "non-ASCII", KANJI2, r"ok:\\fcharset128 \\'96\\'be\\'92\\'a9;"),
        E("font", "empty string", "", "font\\)?` must be a single font family name"),
        E("markup", "prefix", "scr", "^`markup` must be a subset"),
        O("drop_empty_rows", "TRUE", True, lambda b: b.drop_empty_rows is True),
        E("drop_empty_rows", "NA", NA, DR),
        E("drop_empty_rows", "a string", "yes", DR),
        E("drop_empty_rows", "length 2", [True, False], DR),
        E("drop_empty_rows", "NULL", None, DR),
        E("drop_empty_rows", "a number", 1, DR),
        C("color", "lower-case hex", "#7f7f7f", r"ok:\\red127\\green127\\blue127;"),
        E("color", "a name", "red", "color\\)?` must be None or a 6-digit hex colour"),
        E("color", "5 digits", "#7F7F7", "color\\)?` must be None or a 6-digit hex colour"),
        E("color", "7 digits", "#7F7F7F0", "color\\)?` must be None or a 6-digit hex colour"),
        E("color", "NA", NA, "color\\)?` must be None or a 6-digit hex colour"),
        E("color", "length 2", ["#000000", "#111111"],
          "color\\)?` must be None or a 6-digit hex colour"),
        E("color", "length 0", [], "color\\)?` must be None or a 6-digit hex colour"),
        E("color", "empty string", "", "color\\)?` must be None or a 6-digit hex colour"),
        E("color", "a number", 1, "color\\)?` must be None or a 6-digit hex colour"),
    ]


def _band_run(fn, where):
    def run(args, obj):
        args = {"rows": {"l": "Study XYZ"}, **args}
        band = fn(**args)
        if obj:
            return band
        return _rtf(rr.rtf_section(_d1(), **{where: band}))
    return run


# R: FT-DC286 [FR-DC295 FR-DC297 FR-DC300 FR-DC302 FR-DC325 FR-DC326 FR-DC327
# FR-DC328 FR-DC331 FR-DC341 FR-DC342 FR-DC343 FR-DC354 FR-TB600]
@pytest.mark.parametrize("arg, val, expect, chk, more", _band_cases("rtf_header"))
def test_rtf_header_argument_classes_and_boundaries(arg, val, expect, chk, more):
    _eb2_run(arg, val, expect, chk, more, _band_run(rr.rtf_header, "header"))
    # no rule by default
    assert rr.rtf_header({"l": "A"}).border is None


# R: FT-DC287 [FR-DC295 FR-DC297 FR-DC300 FR-DC302 FR-DC325 FR-DC326 FR-DC327
# FR-DC328 FR-DC331 FR-DC341 FR-DC342 FR-DC343 FR-DC354 FR-TB600]
@pytest.mark.parametrize("arg, val, expect, chk, more", _band_cases("rtf_footer"))
def test_rtf_footer_argument_classes_and_boundaries(arg, val, expect, chk, more):
    _eb2_run(arg, val, expect, chk, more, _band_run(rr.rtf_footer, "footer"))
    # a top rule by default (written at render, R's border_default)
    f = _rtf(rr.rtf_section(_d1(), footer=rr.rtf_footer({"l": "A"})))
    assert "\\clbrdrt" in re.search(r"\{\\footer [^\n]*", f).group(0)


SFNT = r"^`rtf_style\(font\)` must be a single font family name"
SFS = r"^`rtf_style\(font_size_half_points\)` must be a single positive integer"
SCO = r"^`rtf_style\(color\)` must be None or a 6-digit hex colour"
STF = r'^`rtf_style\(title_format\)` must be "text" or "table"'
STW = r'^`rtf_style\(title_width\)` must be "content", "page", a fraction in \(0, 1\], or twips'
TBL = {"title_format": "table"}


def _sections_cases():
    out = []
    for s in ("table", "titles", "footnotes", "header", "footer"):
        out += [
            # Python: "`rtf_style(table=)` must be a dict of" (R: "(table = )` must be
            # a named list of")
            E(s, "a string", "x", rf"^`rtf_style\({s}=\)` must be a dict of"),
            E(s, "unknown key", {"bogus": 1}, rf"^`rtf_style\({s}=\)`: unknown key `bogus`"),
            E(s, "an rtf_style()", rr.rtf_style(), rf"^`rtf_style\({s}=\)` must be a dict of"),
            O(s, "length 0", {}, lambda st, s=s: getattr(st, s) == {}),
            O(s, "a None value", {"font": None}, lambda st, s=s: getattr(st, s) == {}),
        ]
    return out


# R: FT-DC288 [FR-DC309 FR-DC310 FR-DC311 FR-DC320 FR-DC321 FR-DC322 FR-DC324 FR-DC354]
@pytest.mark.parametrize("arg, val, expect, chk, more", [
    E("fnt", "unknown name", "Arial", r"^`rtf_style\(\)`: unknown argument `fnt`"),
    C("font", "non-ASCII", KANJI2, r"ok:\\fcharset128 \\'96\\'be\\'92\\'a9;"),
    E("font", "empty string", "", SFNT),
    E("font", "NA", NA, SFNT),
    E("font", "length 0", [], SFNT),
    E("font", "unnamed length 2", ["Arial", "Courier New"], SFNT),
    C("font_size_half_points", "1 (min)", 1, r"ok:\\fs1[^0-9]"),
    E("font_size_half_points", "0", 0, SFS),
    E("font_size_half_points", "Inf", float("inf"), SFS),
    E("font_size_half_points", "length 2", [18, 20], SFS),
    O("row_height_twips", "0 (min)", 0, lambda s: s.shared["row_height_twips"] == 0),
    E("row_height_twips", "negative", -1,
      r"^`rtf_style\(row_height_twips\)` must be a single non-negative integer"),
    E("row_height_twips", "Inf", float("inf"),
      r"^`rtf_style\(row_height_twips\)` must be a single non-negative integer"),
    O("cell_padding_left_twips", "0 (min)", 0, lambda s: s.shared["cell_padding_left_twips"] == 0),
    E("cell_padding_left_twips", "negative", -1, r"^`rtf_style\(cell_padding_left_twips\)` must be"),
    O("color", "lower-case hex", "#7f7f7f", lambda s: s.shared["color"] == "#7F7F7F"),
    E("color", "a name", "red", SCO),
    E("color", "NA", NA, SCO),
    E("color", "empty string", "", SCO),
    E("color", "length 2", ["#000000", "#111111"], SCO),
    E("color", "5 digits", "#7F7F7", SCO),
    O("title_format", "valid", "table", lambda s: s.shared["title_format"] == "table"),
    E("title_format", "another case", "Table", STF),
    E("title_format", "prefix", "tab", STF),
    E("title_format", "NA", NA, STF),
    E("title_format", "empty string", "", STF),
    E("title_format", "length 0", [], STF),
    E("title_format", "length 2", ["text", "table"], STF),
    E("title_format", "a number", 1, STF),
    E("footnote_format", "another case", "TEXT",
      r'^`rtf_style\(footnote_format\)` must be "text" or "table"'),
    C("title_width", "page", "page", "ok", chk=_first(13680), more=TBL),
    C("title_width", "fraction max", 1, "ok", chk=_first(13680), more=TBL),
    C("title_width", "fraction inside", 0.5, "ok", chk=_first(6840), more=TBL),
    C("title_width", "twips", 4000, "ok", chk=_first(4000), more=TBL),
    E("title_width", "just above the max fraction", 1.01, STW),
    E("title_width", "a fraction of twips", 1.5, STW),
    E("title_width", "Inf", float("inf"), STW),
    E("title_width", "0", 0, STW),
    E("title_width", "negative", -1, STW),
    E("title_width", "NA", NA, STW),
    E("title_width", "another case", "Page", STW),
    E("title_width", "length 2", [1, 2], STW),
    E("footnote_width", "Inf", float("inf"), r"^`rtf_style\(footnote_width\)` must be"),
    E("table", "cell_valign unknown", {"cell_valign": "middle"},
      r'^`rtf_style\(table\)\$cell_valign` must be "top", "center" or "bottom"'),
    E("table", "cell_valign NA", {"cell_valign": NA}, r"^`rtf_style\(table\)\$cell_valign` must be"),
    E("table", "table_align another case", {"table_align": "Center"},
      r"^`rtf_style\(table\)\$table_align` must be"),
    E("table", "row_height_exact NA", {"row_height_exact": NA},
      r"^`rtf_style\(table\)\$row_height_exact` must be True or False"),
    E("table", "header_row_height_twips -1", {"header_row_height_twips": -1},
      r"^`rtf_style\(table\)\$header_row_height_twips` must be"),
    E("titles", "align unknown", {"align": "x"}, r"^`rtf_style\(titles\)\$align` must be"),
    O("titles", "border, a key as rtf_titles(border = ) is", {"border": rr.rtf_border(top=True)},
      lambda st: isinstance(st.titles["border"], rr.Border)),
    E("titles", "border not an rtf_border", {"border": "top"},
      r"^`rtf_style\(titles\)\$border` must be None or an rtf_border"),
    E("footnotes", "border a string", {"border": "top"},
      r"^`rtf_style\(footnotes\)\$border` must be None or an rtf_border\(\) object"),
    E("header", "color a name", {"color": "red"},
      r"^`rtf_style\(header\)\$color` must be None or a 6-digit hex colour"),
    # (R's unnamed list(18) and list(font =, font =) have no dict form)
    *_sections_cases(),
])
def test_rtf_style_argument_classes_and_boundaries(arg, val, expect, chk, more):
    def run(args, obj):
        st = rr.rtf_style(**args)
        if obj:
            return st
        return _rtf(rr.rtf_tables(rr.rtf_document(style=st), _eb2_df(), titles="Ttl"))
    _eb2_run(arg, val, expect, chk, more, run)


# R: FT-DC288 (nothing set prints so)
def test_rtf_style_with_nothing_set_prints_so():
    assert "(nothing set)" in repr(rr.rtf_style())


class _Lazy:
    """A value built when the case runs (a stub_spec() Python checks at once,
    R when as_rtftables() reads it)."""

    def __init__(self, make):
        self.make = make


def _lab():
    import pandas as pd
    x = pd.DataFrame(_eb2_grp())
    x.attrs["labels"] = {"V": "Value label"}
    return x


_SP = {"label": ["a"], "Placebo____n": ["1"], "Placebo____%": ["2"]}
_RECS = {"USUBJID": ["01-001", "01-001", "01-002"], "AETERM": ["Headache", "Nausea", "Fatigue"]}
_H = {"SOC": ["Gastro", "Gastro", "Nerv"], "PT": ["Nausea", "Vomit", "Headache"],
      "N": ["1", "2", "3"]}
_CF = {"L": ["a", "b"], "N": ["1 (5.0)", "12 (50.0)"]}


def _ls():
    return rr.listing_spec([rr.listing_col("USUBJID", label="Subject"),
                            rr.listing_col("AETERM", label="Adverse event")])


def _hdr(v):
    return lambda p: p[0].col_header[-1].labels[1] == v


def _nolab(p):
    return p[0].col_header[-1].labels[1] != "Value label"


def _nspan(n):
    """R's length(col_header) == n: a spanning row over the labels (2), or the
    names alone (0) -- in Python the names are a labels row of their own."""
    return lambda p: sum(r.kind == "spanning" for r in p[0].col_header) == (1 if n == 2 else 0)


def _prows(n):
    return lambda p: [len(x.rows) for x in p] == list(n)


def _col2(v):
    return lambda p: ([r[1] for r in p[0].rows] == list(v)
                      and [r[0] for r in p[0].rows] == _CF["L"])


def _stub_rows(ind):
    return lambda p: [r[0] for r in p[0].rows] == [
        "Gastro", _nb(ind) + "Nausea", _nb(ind) + "Vomit", "Nerv", _nb(ind) + "Headache"]


# R: "FALSE/TRUE or a character vector of tokens", "NULL or a character
# vector of separators"
RM = "^`read_meta` must be False/True or a list of token names"
HS = "^`header_sep` must be None or a list of separators"
LSP = r"^`listing` must be a listing_spec\(\)"
CFE = ("^`cell_format` must be a function, the name of a built-in cell format, "
       "or a list of either")
FR = r"^as_rtftables\(\): `first_rows` is a whole number of rows, 1 or more"
GF3 = {"split": "group_force", "max_rows": 3}


# R: FT-TB776 [FR-IX355 FR-TB118 FR-TB119 FR-TB120 FR-TB145 FR-TB146 FR-TB150
# FR-TB151 FR-TB155 FR-TB158 FR-TB162 FR-TB203 FR-TB204 FR-TB591 FR-TB602
# FR-TB603 FR-TB605]
@pytest.mark.parametrize("arg, val, expect, chk, more", [
    O("read_meta", "TRUE", True, _hdr("Value label"), more={"x": _Lazy(_lab)}),
    O("read_meta", "FALSE", False, _nolab, more={"x": _Lazy(_lab)}),
    O("read_meta", "NULL", None, _nolab, more={"x": _Lazy(_lab)}),
    O("read_meta", "token", "labels", _hdr("Value label"), more={"x": _Lazy(_lab)}),
    O("read_meta", "with an adapter token", ["labels", "spanning"], _hdr("Value label"),
      more={"x": _Lazy(_lab)}),
    E("read_meta", "unknown token", "bogus", "^Unknown data.frame `read_meta` token",
      more={"x": _Lazy(_lab)}),
    O("read_meta", "length 0", [], _nolab, more={"x": _Lazy(_lab)}),
    E("read_meta", "NA", NA, RM, more={"x": _Lazy(_lab)}),
    E("read_meta", "a number", 1, RM, more={"x": _Lazy(_lab)}),
    E("read_meta", "length 2", [True, False], RM, more={"x": _Lazy(_lab)}),
    E("read_meta", "a token NA", ["labels", None], RM, more={"x": _Lazy(_lab)}),
    O("header_sep", "valid", "____", _nspan(2), more={"x": _SP}),
    O("header_sep", "NULL", None, _nspan(0), more={"x": _SP}),
    O("header_sep", "length 0", [], _nspan(0), more={"x": _SP}),
    O("header_sep", "with an NA", ["____", None], _nspan(2), more={"x": _SP}),
    O("header_sep", "empty string", "", _nspan(0), more={"x": _SP}),
    O("header_sep", "not found", "x", _nspan(0), more={"x": _SP}),
    E("header_sep", "a number", 1, HS, more={"x": _SP}),
    E("header_sep", "TRUE", True, HS, more={"x": _SP}),
    O("listing", "valid", _Lazy(_ls), lambda p: p[0].col_header[-1].labels[0] == "Subject",
      more={"x": _RECS}),
    E("listing", "a string", "x", LSP, more={"x": _RECS}),
    E("listing", "length 0", [], LSP, more={"x": _RECS}),
    E("listing", "TRUE", True, LSP, more={"x": _RECS}),
    E("listing", "NA", NA, LSP, more={"x": _RECS}),
    E("listing", "on a built listing", _Lazy(_ls), r"already built by build_listing\(\)",
      more={"x": _Lazy(lambda: rr.build_listing(_RECS, _ls()))}),
    O("stub", "names", ["SOC", "PT"], _stub_rows(4), more={"x": _H}),
    O("stub", "positions", [0, 1], _stub_rows(4), more={"x": _H}),
    O("stub", "one column", "SOC",
      lambda p: len(p[0].column_names) == 3 and len(p[0].rows) == 3, more={"x": _H}),
    O("stub", "a stub_spec()", _Lazy(lambda: rr.stub_spec(["SOC", "PT"], indent=2)),
      _stub_rows(2), more={"x": _H}),
    E("stub", "length 0", [], "^`vars` names no column", more={"x": _H}),
    E("stub", "NA", NA, r"^`stub\(vars\)` must be a column name or a whole position .*not NA", more={"x": _H}),
    E("stub", "-1", [-1, 0], r"^`stub\(vars\)` index -1 out of range", more={"x": _H}),
    E("stub", "n", [0, 3], r"^`stub\(vars\)` index 3 out of range \(0\.\.2\)", more={"x": _H}),
    E("stub", "unknown name", ["SOC", "ZZ"], r"^`stub\(vars\)` column 'ZZ' not found",
      more={"x": _H}),
    E("stub", "a repeat", ["SOC", "SOC"], "^`vars` must name distinct columns", more={"x": _H}),
    E("stub", "indent negative", _Lazy(lambda: rr.stub_spec(["SOC", "PT"], indent=-1)),
      "^`indent` must be a single non-negative integer", more={"x": _H}),
    E("stub", "indent a fraction", _Lazy(lambda: rr.stub_spec(["SOC", "PT"], indent=1.5)),
      "^`indent` must be a single non-negative integer", more={"x": _H}),
    E("stub", "indent a string", _Lazy(lambda: rr.stub_spec(["SOC", "PT"], indent="2")),
      "^`indent` must be a single non-negative integer", more={"x": _H}),
    E("stub", "group_summary NA", _Lazy(lambda: rr.stub_spec(["SOC", "PT"], group_summary=NA)),
      "^`group_summary` must be a subset", more={"x": _H}),
    E("stub", "group_summary empty",
      _Lazy(lambda: rr.stub_spec(["SOC", "PT"], group_summary="")),
      "^`group_summary` must be a subset", more={"x": _H}),
    O("cell_format", "a name", "count_paren", _col2(rr.fmt_count_paren(_CF["N"])), more={"x": _CF}),
    O("cell_format", "fmt_ prefix", "fmt_count_paren", _col2(rr.fmt_count_paren(_CF["N"])),
      more={"x": _CF}),
    O("cell_format", "a list", [None, "right_align"], _col2(rr.fmt_right_align(_CF["N"])),
      more={"x": _CF}),
    O("cell_format", "length 0 list", [], _col2(_CF["N"]), more={"x": _CF}),
    O("cell_format", "an entry not a name", [None, 1], _col2(_CF["N"]), more={"x": _CF}),
    O("cell_format", "a function", lambda v: [s.upper() for s in v],
      _col2([s.upper() for s in _CF["N"]]), more={"x": _CF}),
    E("cell_format", "unknown", "bogus", '^`cell_format`: "bogus" is not a built-in cell format',
      more={"x": _CF}),
    E("cell_format", "empty string", "", '^`cell_format`: "" is not a built-in cell format',
      more={"x": _CF}),
    E("cell_format", "another case", "Count_Paren",
      '^`cell_format`: "Count_Paren" is not a built-in', more={"x": _CF}),
    E("cell_format", "NA", NA, CFE, more={"x": _CF}),
    E("cell_format", "a number", 1, CFE, more={"x": _CF}),
    E("cell_format", "TRUE", True, CFE, more={"x": _CF}),
    # (R's c("count_paren", "value_paren") and character(0) are vectors; a
    # Python list is R's list, its entries per column)
    E("cell_format", "a function of the wrong length", lambda v: v[:1],
      r"^A `cell_format` function must return a vector the same length as the column "
      r"\(got 1, expected 2\)", more={"x": _CF}),
    O("first_rows", "1 (min)", 1, _prows([1, 3, 3]), more=GF3),
    O("first_rows", "valid", 2, _prows([2, 2, 3]), more=GF3),
    O("first_rows", "n - 1", 5, _prows([5, 2]), more=GF3),
    O("first_rows", "n", 6, _prows([6]), more=GF3),
    O("first_rows", "n + 1", 7, _prows([6]), more=GF3),
    E("first_rows", "0", 0, FR, more=GF3),
    E("first_rows", "negative", -1, FR, more=GF3),
    E("first_rows", "a fraction", 1.5, FR, more=GF3),
    E("first_rows", "NA", NA, FR, more=GF3),
    E("first_rows", "Inf", float("inf"), FR, more=GF3),
    E("first_rows", "a string", "2", FR, more=GF3),
    E("first_rows", "TRUE", True, FR, more=GF3),
    E("first_rows", "length 2", [1, 2], FR, more=GF3),
    E("first_rows", "length 0", [], FR, more=GF3),
    E("first_rows", "with page_by", 2,
      "^`first_rows` paginates one table by rows or groups: not with `page_by`",
      more={"page_by": "G"}),
    E("first_rows", "with by_value", 2,
      '^`first_rows` paginates by rows or groups: not split = "by_value"',
      more={"split": "by_value", "group_by": "indent"}),
])
def test_as_rtftables_read_meta_header_sep_listing_stub_cell_format_first_rows(
        arg, val, expect, chk, more):
    def run(args, obj):
        args = {k: (v.make() if isinstance(v, _Lazy) else v) for k, v in args.items()}
        args = {"x": _eb2_grp(), **args}
        return rr.as_rtftables(**args)
    _eb2_run(arg, val, expect, chk, more, run)


WP = "must be a column name or a whole position"


# R: FT-TB777 [FR-TB606 FR-TB203]
def test_a_column_position_is_a_whole_number_in_range():
    # (R's factor("SOC") has no Python form)
    h = _H
    wide = {"P": ["ALT"], "D1": ["1"], "D8": ["2"], "D15": ["3"]}

    def err(call, pat):
        with pytest.raises((TypeError, ValueError)) as e:
            call()
        assert re.search(pat, str(e.value)), str(e.value)
    # stub (stub_cols' vars through as_rtftables)
    err(lambda: rr.as_rtftables(h, stub=True),
        r"^`stub\(vars\)` must be a column name or a whole position \(0\.\.2\), not True")
    err(lambda: rr.as_rtftables(h, stub=1.5), r"not 1\.5")
    err(lambda: rr.stub_cols(h, vars=[0, 2.5]), "^`vars` " + WP)
    # names and whole positions (int or float) keep working
    assert rr.as_rtftables(h, stub=[0, 1])[0].rows == rr.as_rtftables(h, stub=["SOC", "PT"])[0].rows
    assert rr.as_rtftables(h, stub=[0.0, 1.0])[0].rows == \
        rr.as_rtftables(h, stub=["SOC", 1])[0].rows
    # group_col, collapse_repeats, sort_by, drop_cols
    err(lambda: rr.as_rtftables(h, split="group_safe", group_col=1.5, max_rows=2),
        "^`group_col` " + WP)
    err(lambda: rr.as_rtftables(h, split="group_safe", group_col=True, max_rows=2),
        "^`group_col` " + WP)
    assert len(rr.as_rtftables(h, split="group_safe", group_col=0, max_rows=2)) == 2
    err(lambda: rr.as_rtftables(h, collapse_repeats=True), "^`collapse_repeats` " + WP)
    assert rr.as_rtftables(h, collapse_repeats=0)[0].rows[1][0] in ("", None)
    err(lambda: rr.as_rtftables(h, sort_by=2.5), "^`sort_by` " + WP)
    err(lambda: rr.as_rtftables(h, drop_cols=True), "^`drop_cols` " + WP)
    # paginate_cols(at=)
    err(lambda: rr.paginate_cols(rr.as_rtftables(wide), at=2.7),
        r"^`paginate_cols\(at\)` " + WP + r" \(0\.\.3\), not 2\.7")
    err(lambda: rr.paginate_cols(rr.as_rtftables(wide), at=True), r"^`paginate_cols\(at\)` " + WP)
    # NA and out of range keep their message
    err(lambda: rr.as_rtftables(h, stub=NA), r"^`stub\(vars\)` must be a column name or a whole position \(0\.\.2\), not NA")
    err(lambda: rr.as_rtftables(h, stub=3), r"^`stub\(vars\)` index 3 out of range \(0\.\.2\)")


# R: FT-DC289 [FR-DC356 FR-DC343]
@pytest.mark.parametrize("where", ["header", "footer"])
def test_band_width_twips_zero_is_the_full_writable_width(where):
    df = {"Param": ["Age"], "Value": ["61"]}
    mk = rr.rtf_header if where == "header" else rr.rtf_footer

    def band_x(band):
        x = _rtf(rr.rtf_section(rr.rtf_tables(rr.rtf_document(), df), **{where: band}))
        return [int(v) for v in re.findall(r"\\cellx([0-9]+)", x)]
    zero = band_x(mk({"l": "Study XYZ"}, width_twips=0))
    full = band_x(mk({"l": "Study XYZ"}))
    assert 0 not in zero
    assert zero == full
    # with `width` given, 0 leaves the width to it
    assert band_x(mk({"l": "Study XYZ"}, width_twips=0, width=0.5)) == \
        band_x(mk({"l": "Study XYZ"}, width=0.5))
    # a positive width_twips still wins
    assert 4000 in band_x(mk({"l": "Study XYZ"}, width_twips=4000))
    with pytest.raises((TypeError, ValueError),
                       match="^`width_twips` must be a single non-negative integer"):
        mk({"l": "A"}, width_twips=-1)


# R: FT-TB778 [FR-TB607 FR-PL187] (completes
# tests/test_blank_rows.py::test_position_past_the_last_row_is_an_error; the
# plan_blanks() part is out of scope)
@pytest.mark.parametrize("fn", ["rtftable", "as_rtftables"])
def test_blank_rows_positions_out_of_range_or_not_whole_stop(fn):
    grp = _eb2_grp()

    def f(b):
        if fn == "rtftable":
            return rr.rtftable(grp, blank_rows=b).blank_rows
        return rr.as_rtftables(grp, blank_rows=b)[0].blank_rows

    def oor(p):
        return (rf"^`blank_rows` position {p} out of range: the table has 6 rows "
                r"\(positions 0\.\.5, or AFTER_LAST for after the last row\)")
    wh = "^`blank_rows` positions must be whole numbers"
    for b, pat in [(6, oor(6)),
                   # R's -2 is out of range; Python refuses any bare negative
                   (-2, "^`blank_rows` positions are 0-based; a bare negative integer"),
                   ([1, 6, 8], "^`blank_rows` positions 6, 8 out of range"),
                   (1.5, wh), (NA, wh), ([1, 7], oor(7))]:
        with pytest.raises(ValueError) as e:
            f(b)
        assert re.search(pat, str(e.value)), str(e.value)
    # the bounds are kept (.blank_rows keeps R's numbering)
    assert f([rr.BEFORE_FIRST, 2, rr.AFTER_LAST]) == [0, 3, 6]
    assert f(5) == [6]


# R: FT-TB778 (checked on the whole body, and counted on it, #1028)
def test_blank_rows_position_counted_on_the_whole_body():
    grp = _eb2_grp()
    pg = rr.as_rtftables(grp, blank_rows=3, max_rows=4, split="group_force")
    assert [p.blank_rows for p in pg] == [[], [1]]
    pg = rr.as_rtftables(grp, blank_rows=1, max_rows=4, split="group_force")
    assert [p.blank_rows for p in pg] == [[2], []]

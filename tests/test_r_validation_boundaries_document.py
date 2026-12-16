"""R tests/testthat/test-validation-boundaries-document.R, ported (P5d batch d).

Equivalence classes and boundary values of rtf_document(), rtf_page(),
rtftable() and as_rtftables().  Each R case is one parametrized case here,
its id "<arg>=<class>" as R labels it.  In Python's terms: R's NULL is
None, a numeric / logical / character NA is ``float("nan")`` (Python has no
NA), a data.frame is a dict of columns, character(0) / list() is [], a
vector of n a list of n.  An expected error is R's message pattern (R's
TRUE / FALSE / NULL written True / False / None).  Positions are 0-based
(R's blank_rows 0 / -1 are BEFORE_FIRST / AFTER_LAST).
"""

import re

import pytest

import rtfreporter as rr

NA = float("nan")
KANJI2 = "明朝"                                 # a font family in kanji
BW = r"\{\\colortbl;\\red0\\green0\\blue0;\\red255\\green255\\blue255;\}"


def _eb_df():
    return {"Param": ["Age", "Weight"], "Value": [">=65^{2}", None]}


def _eb_grp():
    return {"G": ["Age", "  Mean", "  SD", "Sex", "  F", "  M"],
            "V": ["40", "41", "3", "x", "5", "6"]}


def _eb_rtf(doc):
    return rr.generate_rtfreport(doc).replace("\r\n", "\n")


def C(arg, cls, val, expect, chk=None, more=None):          # noqa: N802 (R's C())
    """One case (R's .eb_case()): `expect` is "ok:<regex>", "no:<regex>",
    "ok" (chk(result) is true) or "error:<regex>"."""
    return pytest.param(arg, val, expect, chk, more or {}, id=f"{arg}=<{cls}>")


def E(arg, cls, val, pat, more=None):                       # noqa: N802
    return C(arg, cls, val, "error:" + pat, more=more)


def _eb_run(arg, val, expect, chk, more, run):
    """Run one case through run(args) (R's .eb_run())."""
    args = {arg: val, **more}
    kind, _, pat = expect.partition(":")
    if kind == "error":
        with pytest.raises((TypeError, ValueError, KeyError)) as e:
            run(args)
        assert re.search(pat, str(e.value)), str(e.value)
        return
    res = run(args)
    if kind == "no":
        assert not re.search(pat, res)
    elif expect == "ok":
        assert chk(res)
    else:
        assert re.search(pat, res, flags=re.S)


# R: FT-DC281 [FR-DC102 FR-DC105 FR-DC106 FR-DC109 FR-DC110 FR-DC114 FR-DC116
# FR-DC120 FR-DC122 FR-DC347 FR-DC348 FR-DC349 FR-DC351]
@pytest.mark.parametrize("arg, val, expect, chk, more", [
    C("font_table", "valid", [{"name": "Arial"}], r"ok:\\f0\\fnil\\fcharset0 Arial;"),
    C("font_table", "NULL", None, r"ok:\\f0\\fnil\\fcharset0 Courier New;"),
    C("font_table", "non-ASCII name", [{"name": KANJI2}],
      r"ok:\\fcharset128 \\'96\\'be\\'92\\'a9;"),
    C("font_table", "long name", [{"name": "F" * 120}], "ok:" + "F" * 120 + ";"),
    E("font_table", "another type", "Arial", "^`font_table` must be a non-empty list"),
    E("font_table", "length 0", [], "^`font_table` must be a non-empty list"),
    E("font_table", "name a number", [{"name": 1}], "^`font_table` must be a non-empty list"),
    E("font_table", "name NA", [{"name": None}],          # None: Python's NA name
      "^`font_table` must be a single font family name"),
    E("font_table", "name empty", [{"name": ""}],
      "^`font_table` must be a single font family name"),
    C("color_table", "valid, n", ["#000000", "#1F4E79"], r"ok:\\red31\\green78\\blue121;"),
    C("color_table", "lower-case hex", "#1f4e79", r"ok:\\red31\\green78\\blue121;"),
    C("color_table", "length 0", [], "ok:" + BW),
    C("color_table", "NULL", None, "ok:" + BW),
    E("color_table", "a colour name", "red",
      "^`color_table` must be a character vector of 6-digit hex"),
    E("color_table", "5 digits", "#1F4E7", "^`color_table` must be a character vector"),
    E("color_table", "7 digits", "#1F4E790", "^`color_table` must be a character vector"),
    E("color_table", "NA", NA, "^`color_table` must be a character vector"),
    E("color_table", "another type", 1, "^`color_table` must be a character vector"),
    C("page", "length 0", {}, r"ok:\\paperw15840\\paperh12240"),
    C("page", "one key", {"paper_size": "A4"}, r"ok:\\paperw16838"),
    E("page", "negative margin", {"margin_top_in": -1},
      "^`margin_top_in` must be a single positive number of inches"),
    E("page", "margin a string", {"margin_left_in": "1"},
      "^`margin_left_in` must be a single positive number"),
    E("page", "Inf", {"width_in": float("inf")}, "^`width_in` must be a single positive number"),
    E("page", "paper of length 2", {"paper_size": ["A4", "A3"]},
      "^`paper_size` must be a single preset name"),
    E("page", "unknown orientation", {"orientation": "land"}, "^`orientation` must be"),
    C("watermark", "valid", "DRAFT", "ok:DRAFT"),
    C("watermark", "empty string", "", r"no:\\shp"),
    C("watermark", "NA", NA, r"no:\\shp"),
    E("watermark", "length 0", [], "^`watermark` must be an rtf_watermark object"),
    E("watermark", "length 2", ["A", "B"], "^`watermark` must be an rtf_watermark object"),
    E("program", "empty string", "", "^`program` must be a single string"),
    E("program_fallback", "empty string", "", "^`program_fallback` must be a single string"),
    E("program_fallback", "NA", NA, "^`program_fallback` must be a single string"),
    E("program_fallback", "length 2", ["a", "b"], "^`program_fallback` must be a single string"),
    C("tokens", "empty value", {"STUDY": ""}, r"ok:S=\|"),
    C("tokens", "non-ASCII value", {"STUDY": "試験"}, r"ok:S=\\u-30106\?\\u-26093\?\|"),
    C("tokens", "a number", {"STUDY": 5}, r"ok:S=5\|"),
    C("tokens", "long value", {"STUDY": "x" * 300}, "ok:S=" + "x" * 300 + r"\|"),
    E("tokens", "NULL value", {"STUDY": None}, "^`tokens`: `STUDY` is one value"),
    E("tokens", "NA value", {"STUDY": NA}, "^`tokens`: `STUDY` is one value"),
    E("font_lang", "length 0", [], "^`font_lang` must be a dict"),
    E("font_lang", "NA", NA, "^`font_lang` must be a dict"),
    E("font_lang", "another case", {"latin": "JA"}, "^`font_lang`: unknown language"),
])
def test_rtf_document_argument_classes_and_boundaries(arg, val, expect, chk, more):
    def run(args):
        doc = rr.rtf_document(**args)
        ttl = "S={STUDY}|" if arg == "tokens" else "Table 1"
        return _eb_rtf(rr.rtf_tables(doc, _eb_df(), titles=ttl))
    _eb_run(arg, val, expect, chk, more, run)


LETTER = r"ok:\\paperw15840\\paperh12240"


# R: FT-DC282 [FR-DC151 FR-DC152 FR-DC153 FR-DC154 FR-DC155 FR-DC156 FR-DC157
# FR-DC158 FR-DC159 FR-DC160 FR-DC161 FR-DC352]
@pytest.mark.parametrize("arg, val, expect, chk, more", [
    C("paper_size", "valid", "A4", r"ok:\\paperw16838\\paperh11905"),
    C("paper_size", "lower case", "a4", r"ok:\\paperw16838\\paperh11905"),
    C("paper_size", "default", "letter", LETTER),
    C("paper_size", "NULL", None, LETTER),
    E("paper_size", "unknown", "B5", '^Unknown `paper_size` "B5"'),
    E("paper_size", "empty string", "", '^Unknown `paper_size` ""'),
    E("paper_size", "prefix", "let", '^Unknown `paper_size` "let"'),
    # R's NA_character_ is a string, refused at writing; Python's nan is no
    # string and is refused by rtf_page()
    E("paper_size", "NA", NA, "^`paper_size` must be a single preset name"),
    E("paper_size", "length 0", [], "^`paper_size` must be a single preset name"),
    C("orientation", "valid", "portrait", r"ok:\\paperw12240\\paperh15840"),
    C("orientation", "NULL", None, LETTER),
    E("orientation", "another case", "Portrait", "^`orientation` must be"),
    E("orientation", "prefix", "land", "^`orientation` must be"),
    E("orientation", "NA", NA, "^`orientation` must be"),
    E("orientation", "length 0", [], "^`orientation` must be"),
    C("width_in", "valid", 8.5, r"ok:\\paperw12240\\paperh20160", more={"height_in": 14}),
    E("width_in", "0", 0, "^`width_in` must be a single positive number of inches"),
    E("width_in", "Inf", float("inf"), "^`width_in` must be a single positive number"),
    E("height_in", "NaN", NA, "^`height_in` must be a single positive number"),
    E("width_in", "NA", NA, "^`width_in` must be a single positive number"),
    E("width_in", "length 2", [8.5, 11], "^`width_in` must be a single positive number"),
    E("width_in", "length 0", [], "^`width_in` must be a single positive number"),
    E("width_in", "logical", True, "^`width_in` must be a single positive number"),
    C("margin_left_in", "just inside min", 0.01, r"ok:\\margl14\\"),
    E("margin_top_in", "0", 0, "^`margin_top_in` must be a single positive number"),
    E("margin_bottom_in", "Inf", float("inf"),
      "^`margin_bottom_in` must be a single positive number"),
    E("margin_right_in", "NA", NA, "^`margin_right_in` must be a single positive number"),
    E("margin_left_in", "length 2", [0.5, 0.5],
      "^`margin_left_in` must be a single positive number"),
    E("margin_top_in", "a string", "1", "^`margin_top_in` must be a single positive number"),
    C("header_dist_in", "NULL", None, r"ok:\\headery1080\\"),
    C("header_dist_in", "valid", 0.3, r"ok:\\headery432\\"),
    E("header_dist_in", "0", 0, "^`header_dist_in` must be a single positive number"),
    E("header_dist_in", "Inf", float("inf"), "^`header_dist_in` must be a single positive number"),
    C("footer_dist_in", "valid", 0.3, r"ok:\\footery432\\"),
    E("footer_dist_in", "negative", -0.1, "^`footer_dist_in` must be a single positive number"),
])
def test_rtf_page_argument_classes_and_boundaries(arg, val, expect, chk, more):
    def run(args):
        return _eb_rtf(rr.rtf_tables(rr.rtf_document(page=rr.rtf_page(**args)), _eb_df()))
    _eb_run(arg, val, expect, chk, more, run)


RH = "^`row_height_twips` must be a single non-negative integer"
FS = "^`font_size_half_points` must be a single positive integer"
FNT = "^`font` must be a single font family name"
REL = "^`col_rel_width` values must be positive"
CW = "^`column_widths_twips` values must be positive whole numbers"


# R: FT-TB773 [FR-TB548 FR-TB549 FR-TB550 FR-TB551 FR-TB552 FR-TB555 FR-TB557
# FR-TB558 FR-TB561 FR-TB562 FR-TB564 FR-TB567 FR-TB607 FR-TB568 FR-TB569
# FR-TB571 FR-TB572 FR-TB592 FR-TB593 FR-TB594]
@pytest.mark.parametrize("arg, val, expect, chk, more", [
    C("data", "0 rows", {"Param": [], "Value": []}, r"ok:Param\\cell"),
    C("data", "list of n", [_eb_df(), _eb_df()], r"ok:Weight\\cell"),
    # (Python's message names its own inputs, R's "a data.frame or a non-empty list")
    E("data", "length 0", [], "^`data` must be a pandas or polars DataFrame"),
    E("data", "NULL", None, "^`data` must be a pandas or polars DataFrame"),
    E("data", "frames of 2 widths", [_eb_df(), {"Param": ["Age", "Weight"]}],
      "^All data.frames in `data` must have the same number of columns"),
    C("col_header", "valid", ["Parameter", "Result"], r"ok:Result\\cell"),
    E("col_header", "wrong length", ["A", "B", "C"], "^`col_header` row 0 has 3 labels"),
    E("col_header", "another type", [1, 2], "^`col_header` must be None, character, or a list"),
    E("col_header_align", "unknown", "bogus", "^`col_header_align` values must be"),
    E("col_header_align", "NA", NA, "^`col_header_align` values must be"),
    E("col_header_align", "length 0", [], "^`col_header_align` must have length 1 or 2"),
    E("row_title", "-1", -1, r"^`row_title` indices must be within 0\.\.1"),
    E("row_title", "n", 2, r"^`row_title` indices must be within 0\.\.1"),
    E("row_title", "unknown name", "Z", r"^`row_title` column\(s\) not found in data: Z"),
    E("row_title", "NA", NA, "^`row_title` must be None, an integer vector, or column names"),
    E("border", "another case", "TFL", "^`border` must be"),
    E("border", "NA", NA, "^`border` must be"),
    # .blank_rows keeps R's numbering: 0 before the first row, k after row k
    C("blank_rows", "0", rr.BEFORE_FIRST, "ok", chk=lambda o: o.blank_rows == [0]),
    C("blank_rows", "-1", rr.AFTER_LAST, "ok", chk=lambda o: o.blank_rows == [2]),
    E("blank_rows", "n", 2, "^`blank_rows` position 2 out of range"),
    # R's NA is no number, "Unrecognised `blank_rows` specification"; Python's
    # nan is a float, refused as not whole
    E("blank_rows", "NA", NA, "^`blank_rows` positions must be whole numbers"),
    C("table_width_twips", "valid", 5000, r"ok:\\cellx5000[^0-9]"),
    E("table_width_twips", "NA", NA, "^`table_width_twips` must be a single non-negative integer"),
    E("table_width_twips", "Inf", float("inf"),
      "^`table_width_twips` must be a single non-negative integer"),
    E("table_width_twips", "length 2", [1, 2],
      "^`table_width_twips` must be a single non-negative integer"),
    C("table_width_pct_of_writable", "max", 1, r"ok:\\cellx13680[^0-9]"),
    C("table_width_pct_of_writable", "inside", 0.5, r"ok:\\cellx6840[^0-9]"),
    E("table_width_pct_of_writable", "just above max", 1.01,
      r"^`table_width_pct_of_writable` must be a number in \(0, 1\]"),
    E("table_width_pct_of_writable", "min (excluded)", 0,
      "^`table_width_pct_of_writable` must be a number"),
    E("table_width_pct_of_writable", "Inf", float("inf"),
      "^`table_width_pct_of_writable` must be a number"),
    E("table_width_pct_of_writable", "NA", NA, "^`table_width_pct_of_writable` must be a number"),
    C("table_width_pct", "max", 100, r"ok:\\cellx13680[^0-9]"),
    E("table_width_pct", "just above max", 100.1,
      r"^`table_width_pct` must be a number in \(0, 100\]"),
    E("table_width_pct", "min (excluded)", 0, "^`table_width_pct` must be a number"),
    C("table_align", "center", "center", r"ok:\\trqc"),
    C("table_align", "right", "right", r"ok:\\trqr"),
    E("table_align", "another case", "Center", "^`table_align` must be"),
    E("table_align", "prefix", "cent", "^`table_align` must be"),
    E("table_align", "NA", NA, "^`table_align` must be"),
    E("table_align", "length 2", ["left", "left"], "^`table_align` must be"),
    E("table_align", "length 0", [], "^`table_align` must be"),
    E("table_align", "NULL", None, "^`table_align` must be"),
    C("cell_valign", "valid", "top", r"ok:\\clvertalt"),
    E("cell_valign", "unknown", "middle", "^`cell_valign` must be"),
    E("cell_valign", "length 2", ["top", "top"], "^`cell_valign` must be"),
    E("cell_valign", "length 0", [], "^`cell_valign` must be"),
    C("row_height_exact", "TRUE", True, r"ok:\\trrh-[0-9]"),
    E("row_height_exact", "NA", NA, "^`row_height_exact` must be True or False"),
    E("row_height_exact", "length 2", [True, False], "^`row_height_exact` must be True or False"),
    E("row_height_exact", "a string", "TRUE", "^`row_height_exact` must be True or False"),
    E("read_attributes", "NA", NA, "^`read_attributes` must be True or False"),
    E("read_attributes", "a string", "yes", "^`read_attributes` must be True or False"),
    E("read_attributes", "length 2", [True, False], "^`read_attributes` must be True or False"),
    C("row_height_twips", "0 (automatic)", 0, r"no:\\trrh"),
    C("row_height_twips", "valid", 400, r"ok:\\trrh400[^0-9]"),
    E("row_height_twips", "Inf", float("inf"), RH),
    E("row_height_twips", "NaN", NA, RH),
    E("row_height_twips", "length 0", [], RH),
    E("row_height_twips", "above the integer range", 3e9, RH),
    C("font_size_half_points", "1 (min)", 1, r"ok:\\fs1[^0-9]"),
    E("font_size_half_points", "0", 0, FS),
    E("font_size_half_points", "Inf", float("inf"), FS),
    E("font_size_half_points", "NA", NA, FS),
    C("font", "non-ASCII", KANJI2, r"ok:\\fcharset128 \\'96\\'be\\'92\\'a9;"),
    E("font", "empty string", "", FNT),
    E("font", "NA", NA, FNT),
    E("font", "unnamed length 2", ["Arial", "Courier New"], FNT),
    E("font", "length 0", [], FNT),
    C("markup", "all", "all", r"ok:\\u8805"),
    C("markup", "length 0", [], r"ok:\^\\\{2\\\}"),
    E("markup", "prefix", "scr", "^`markup` must be a subset"),
    E("markup", "unknown", "bogus", "^`markup` must be a subset"),
    E("blank_row_normalize", "prefix", "det", "^`blank_row_normalize` must be a subset"),
    C("blank_row_normalize", "a repeat", ["detect", "detect"], "ok",
      chk=lambda o: list(o.blank_row_normalize) == ["detect"]),
    C("blank_row_normalize", "none", "none", "ok",
      chk=lambda o: list(o.blank_row_normalize) == []),
    C("col_rel_width", "valid", [3, 1], r"ok:\\cellx10260[^0-9]"),
    E("col_rel_width", "NA", [NA, 1], REL),
    E("col_rel_width", "a string", ["a", "b"], REL),
    E("col_rel_width", "Inf", [float("inf"), 1], REL),
    E("col_rel_width", "0", [0, 1], REL),
    E("col_rel_width", "wrong length", [1, 1, 1], r"^`col_rel_width` length \(3\) must match ncol \(2\)"),
    C("column_widths_twips", "valid", [2000, 1000], r"ok:\\cellx2000[^0-9].*\\cellx3000[^0-9]"),
    E("column_widths_twips", "negative", [-1, 1000], CW),
    E("column_widths_twips", "NA", [NA, 1000], CW),
    E("column_widths_twips", "0", [0, 1000], CW),
    E("column_widths_twips", "a fraction", [1.5, 1000], CW),
    E("column_widths_twips", "a string", ["a", "b"], CW),
    E("column_widths_twips", "Inf", [float("inf"), 1000], CW),
    E("column_widths_twips", "wrong length", [1000],
      r"^`column_widths_twips` length \(1\) must match ncol \(2\)"),
    E("cell_styles", "length 0", [], r"^`cell_styles` length \(0\) must equal"),
    E("cell_styles", "another type", "x", "^`cell_styles` must be a list"),
])
def test_rtftable_argument_classes_and_boundaries(arg, val, expect, chk, more):
    # (R's "a matrix" data case: Python has no matrix form of a table input)
    def run(args):
        if "data" not in args:
            args = {"data": _eb_df(), **args}
        tbl = rr.rtftable(**args)
        if chk is not None:
            return tbl
        return _eb_rtf(rr.rtf_tables(rr.rtf_document(), tbl))
    _eb_run(arg, val, expect, chk, more, run)


def _rows(n):
    return lambda p: [len(x.rows) for x in p] == list(n)


def _first(v):
    return lambda p: [x.rows[0][0] for x in p] == list(v)


def _gf(n):
    return {"split": "group_force", "max_rows": n}


GS = {"split": "group_safe", "max_rows": 3, "group_by": "indent"}
GS2 = {"split": "group_safe", "max_rows": 3}
MR = "^`max_rows` must be a single positive whole number"
SR = "^`split_rows` must be whole row positions"
CL = "^`cont_label` must be a single string"
MG = "^`min_group_rows` must be a single non-negative whole number"
G = _eb_grp()["G"]


# R: FT-TB774 [FR-TB114 FR-TB117 FR-TB124 FR-TB126 FR-TB127 FR-TB128 FR-TB131
# FR-TB135 FR-TB137 FR-TB141 FR-TB147 FR-TB149 FR-TB153 FR-TB154 FR-TB595
# FR-TB596 FR-TB597 FR-TB598 FR-TB599]
@pytest.mark.parametrize("arg, val, expect, chk, more", [
    # (Python's message names its own inputs, R's "`as_rtftables()` supports")
    E("x", "NULL", None, r"^as_rtftables\(\) input must be a pandas or polars DataFrame"),
    E("x", "a number", 1, r"^as_rtftables\(\) input must be a pandas or polars DataFrame"),
    C("x", "length 0", [], "ok", chk=lambda p: len(p) == 0),
    C("x", "0 rows", {"G": [], "V": []}, "ok", chk=_rows([0])),
    C("split", "prefix", "row", "ok", chk=_rows([3, 3]), more={"split_rows": 3}),
    E("split", "another case", "ROWS", "should be one of"),
    E("split", "empty string", "", "should be one of"),
    E("split", "NA", NA, "should be one of"),
    E("split", "length 2", ["rows", "none"], "should be one of"),
    C("max_rows", "1 (min), group_force", 1, "ok",
      chk=lambda p: _rows([1] * 6)(p) and _first(G)(p), more={"split": "group_force"}),
    C("max_rows", "1, group_safe", 1, "ok", chk=_rows([1] * 6), more={"split": "group_safe"}),
    C("max_rows", "valid", 2, "ok", chk=_rows([2, 2, 2, 2]), more={"split": "group_force"}),
    C("max_rows", "n", 6, "ok", chk=_rows([6]), more={"split": "group_force"}),
    C("max_rows", "n + 1", 7, "ok", chk=_rows([6]), more={"split": "group_force"}),
    E("max_rows", "0", 0, MR, more={"split": "group_force"}),
    E("max_rows", "negative", -1, MR, more={"split": "group_force"}),
    E("max_rows", "a fraction", 1.5, MR, more={"split": "group_force"}),
    E("max_rows", "NA", NA, MR, more={"split": "group_force"}),
    E("max_rows", "Inf", float("inf"), MR, more={"split": "group_safe"}),
    E("max_rows", "a string", "2", MR, more={"split": "group_force"}),
    E("max_rows", "logical", True, MR, more={"split": "group_force"}),
    E("max_rows", "length 2", [2, 3], MR, more={"split": "group_force"}),
    E("max_rows", "0 under split none", 0, MR),
    C("split_rows", "n - 1 (last row)", 5, "ok", chk=_rows([5, 1]), more={"split": "rows"}),
    C("split_rows", "0", 0, "ok", chk=_rows([6]), more={"split": "rows"}),
    C("split_rows", "-1", -1, "ok", chk=_rows([6]), more={"split": "rows"}),
    C("split_rows", "n", 6, "ok", chk=_rows([6]), more={"split": "rows"}),
    C("split_rows", "unsorted", [5, 3], "ok", chk=_rows([3, 2, 1]), more={"split": "rows"}),
    C("split_rows", "length 0", [], "ok", chk=_rows([6]), more={"split": "rows"}),
    E("split_rows", "NA", NA, SR, more={"split": "rows"}),
    E("split_rows", "a fraction", 1.5, SR, more={"split": "rows"}),
    E("split_rows", "a string", "4", SR, more={"split": "rows"}),
    C("group_col", "position", 0, "ok", chk=_rows([3, 3]), more=GS),
    E("group_col", "length 2", ["G", "V"], "^`group_col` must be one column", more=GS),
    E("group_col", "-1", -1, "^`group_col` index -1 out of range", more=GS),
    E("group_col", "NA", NA, "^`group_col` index NA out of range", more=GS),
    C("group_by", "prefix", "ind", "ok", chk=_rows([3, 3]), more={**GS2, "group_col": "G"}),
    E("group_by", "unknown", "bogus", "should be one of", more={**GS2, "group_col": "G"}),
    E("group_by", "NA", NA, "should be one of", more={**GS2, "group_col": "G"}),
    E("group_by", "length 2", ["indent", "value"], "should be one of",
      more={**GS2, "group_col": "G"}),
    C("cont_label", "empty string", "", "ok", chk=_first(["Age", "Age", "Sex", "Sex"]),
      more=_gf(2)),
    C("cont_label", "non-ASCII", "続き", "ok",
      chk=_first(["Age", "Age続き", "Sex", "Sex続き"]), more=_gf(2)),
    E("cont_label", "NA", NA, CL, more=_gf(2)),
    E("cont_label", "NULL", None, CL, more=_gf(2)),
    E("cont_label", "a number", 1, CL, more=_gf(2)),
    E("cont_label", "length 2", ["a", "b"], CL, more=_gf(2)),
    C("min_group_rows", "0 (min)", 0, "ok", chk=_rows([3, 3]), more=GS),
    E("min_group_rows", "negative", -1, MG, more=GS),
    E("min_group_rows", "NA", NA, MG, more=GS),
    E("min_group_rows", "a fraction", 1.5, MG, more=GS),
    E("min_group_rows", "Inf", float("inf"), MG, more=GS),
    E("min_group_rows", "a string", "2", MG, more=GS),
    E("min_group_rows", "length 2", [1, 2], MG, more=GS),
    C("blank_row_first", "TRUE", True, "ok", chk=lambda p: 0 in p[0].blank_rows),
    E("blank_row_first", "NA", NA, "^`blank_row_first` must be True or False"),
    E("blank_row_first", "a string", "yes", "^`blank_row_first` must be True or False"),
    E("blank_row_first", "length 2", [True, False], "^`blank_row_first` must be True or False"),
    E("blank_row_first", "NULL", None, "^`blank_row_first` must be True or False"),
    E("blank_row_end", "NA", NA, "^`blank_row_end` must be True or False"),
    E("blank_row_end", "a number", 1, "^`blank_row_end` must be True or False"),
    E("count_blank_rows", "NA", NA, "^`count_blank_rows` must be True or False"),
    E("count_blank_rows", "a string", "yes", "^`count_blank_rows` must be True or False"),
    E("auto_width", "NA", NA, "^`auto_width` must be True or False"),
    E("auto_width", "length 2", [True, False], "^`auto_width` must be True or False"),
    C("na", "valid", "-", "ok", chk=lambda p: p[0].rows[1][1] == "-",
      more={"x": {"G": ["a", "b"], "V": ["1", None]}}),
    E("na", "NA", NA, "^`na` must be a single string"),
    E("na", "length 0", [], "^`na` must be a single string"),
    C("drop_cols", "position", 1, "ok", chk=lambda p: len(p[0].column_names) == 1),
    E("drop_cols", "-1", -1, "^`drop_cols` index -1 out of range"),
    E("drop_cols", "unknown name", "Z", "^`drop_cols` column 'Z' not found"),
    E("sort_desc", "NA", NA, "^`sort_desc` must be TRUE / FALSE", more={"sort_by": "V"}),
    E("sort_desc", "length 2 for one key", [True, False], "^`sort_desc` must have length",
      more={"sort_by": "V"}),
    C("page_by", "valid", "G", "ok", chk=lambda p: len(p) == 6),
    E("page_by", "NA", NA, "^`page_by` index NA out of range"),
    E("collapse_repeats", "NA", NA, "^`collapse_repeats` index NA out of range"),
])
def test_as_rtftables_argument_classes_and_boundaries(arg, val, expect, chk, more):
    # (R's "a matrix" x case: Python has no matrix form of a table input)
    def run(args):
        if "x" not in args:
            args = {"x": _eb_grp(), **args}
        return rr.as_rtftables(**args)
    _eb_run(arg, val, expect, chk, more, run)


RH_ = r"^`row_height_twips` must be a single non-negative integer \(twips\)"
RH2 = r"row_height_twips\)?` must be a single non-negative integer \(twips\)"
FS2 = r"font_size_half_points\)?` must be a single positive integer"


# R: FT-TB775 [FR-TB600 FR-TB601]
@pytest.mark.parametrize("v", [240.7, "240", True, NA],
                         ids=["fraction", "string", "logical", "NA"])
def test_twips_and_font_size_arguments_take_whole_numbers_only(v):
    # (R's factor("240") has no Python form; NA and NA_real_ are both nan)
    def doc():
        return rr.rtf_tables(rr.rtf_document(), _eb_df())
    for call, pat in [
        (lambda: rr.rtftable(_eb_df(), row_height_twips=v), RH_),
        (lambda: rr.rtftable(_eb_df(), font_size_half_points=v), FS),
        (lambda: rr.rtf_style(row_height_twips=v), RH2),
        (lambda: rr.rtf_style(font_size_half_points=v), FS2),
        (lambda: rr.rtf_table_style(row_height_twips=v), RH2),
        (lambda: rr.rtf_header(rows=[{"l": "STUDY-01"}], row_height_twips=v), RH2),
        (lambda: rr.rtf_footer(rows=[{"l": "STUDY-01"}], font_size_half_points=v), FS2),
        (lambda: rr.rtf_titles(doc(), "Table 1", row_height_twips=v), RH2),
        (lambda: rr.rtf_footnotes(doc(), "Note.", font_size_half_points=v), FS2),
    ]:
        with pytest.raises((TypeError, ValueError)) as e:
            call()
        assert re.search(pat, str(e.value)), str(e.value)


# R: FT-TB775 [FR-TB600 FR-TB601] (the fixed cases)
def test_whole_numbers_as_floats_and_markup_refusals():
    for kw, pat in [({"cell_padding_left_twips": 0.5},
                     "^`cell_padding_left_twips` must be a single non-negative integer"),
                    ({"font_size_half_points": 18.5}, FS),
                    ({"font_size_half_points": 0.5}, FS)]:
        with pytest.raises((TypeError, ValueError)) as e:
            rr.rtftable(_eb_df(), **kw)
        assert re.search(pat, str(e.value)), str(e.value)
    # a whole number as a float or an int is valid and written the same
    dbl = _eb_rtf(rr.rtf_tables(rr.rtf_document(), rr.rtftable(
        _eb_df(), row_height_twips=240.0, font_size_half_points=18.0)))
    int_ = _eb_rtf(rr.rtf_tables(rr.rtf_document(), rr.rtftable(
        _eb_df(), row_height_twips=240, font_size_half_points=18)))
    assert re.search(r"\\trrh240[^0-9]", dbl)
    assert re.search(r"\\fs18[^0-9]", dbl)
    assert dbl == int_
    assert rr.rtftable(_eb_df(), row_height_twips=0.0).row_height_twips == 0
    assert isinstance(rr.rtftable(_eb_df(), row_height_twips=0.0).row_height_twips, int)
    v = rr.rtf_style(row_height_twips=240.0).shared["row_height_twips"]
    assert v == 240 and isinstance(v, int)
    # markup and blank_row_normalize: NA, "" and another type are errors
    for v in (NA, "", ["script", NA], 1, True):
        for fn, kw, pat in [(rr.rtftable, "markup", "^`markup` must be a subset"),
                            (rr.rtf_style, "markup", "^`markup` must be a subset"),
                            (rr.rtftable, "blank_row_normalize",
                             "^`blank_row_normalize` must be a subset")]:
            args = (_eb_df(),) if fn is rr.rtftable else ()
            with pytest.raises((TypeError, ValueError)) as e:
                fn(*args, **{kw: v})
            assert re.search(pat, str(e.value)), (v, str(e.value))
    # the documented ways to turn them off still work
    assert not rr.rtftable(_eb_df(), markup="none").markup
    assert not rr.rtftable(_eb_df(), markup=[]).markup
    assert list(rr.rtftable(_eb_df(), blank_row_normalize=None).blank_row_normalize) == []
    assert list(rr.rtftable(_eb_df(), blank_row_normalize="none").blank_row_normalize) == []


# R: FT-DC283 [FR-DC353]
def test_margins_that_leave_no_writable_area_stop_the_writing():
    def w(page):
        return _eb_rtf(rr.rtf_tables(rr.rtf_document(page=page), _eb_df()))

    def err(page, pat):
        with pytest.raises(ValueError) as e:
            w(page)
        assert re.search(pat, str(e.value)), str(e.value)
    # landscape Letter: 11 x 8.5 in
    err(rr.rtf_page(margin_left_in=6, margin_right_in=6),
        r"^The margins \(L \+ R = 12 in\) leave no writable width on a 11 in wide page")
    err(rr.rtf_page(margin_left_in=5.5, margin_right_in=5.5),
        "leave no writable width on a 11 in wide page")
    err(rr.rtf_page(margin_top_in=4.25, margin_bottom_in=4.25),
        r"^The margins \(T \+ B = 8\.5 in\) leave no writable height on a 8\.5 in high page")
    err({"paper_size": "A4", "orientation": "portrait", "margin_left_in": 4.2,
         "margin_right_in": 4.2},
        r"leave no writable width on a 8\.2[0-9]* in wide page")
    err(rr.rtf_page(header_dist_in=9), r"^`header_dist_in` \(9 in\) is not on the 8\.5 in high page")
    err(rr.rtf_page(footer_dist_in=8.5),
        r"^`footer_dist_in` \(8\.5 in\) is not on the 8\.5 in high page")
    # from an option
    old = rr.rtfreporter_options(**{"page.margin_left_in": 10.5})
    try:
        err(rr.rtf_page(), "leave no writable width")
    finally:
        rr.rtfreporter_options(**old)
    # just inside: a writable width of 0.1 in is written, with positive cells
    out = w(rr.rtf_page(margin_left_in=5.45, margin_right_in=5.45))
    assert "\\cellx-" not in out
    assert "\\paperw15840" in out

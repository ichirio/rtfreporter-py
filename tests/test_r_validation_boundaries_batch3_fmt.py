"""R tests/testthat/test-validation-boundaries-batch3.R, ported (P5d batch d).

The listing blocks (FT-LS154..FT-LS159) and the number-format blocks
(FT-FM102..FT-FM106); the assemble blocks are ported elsewhere and the ARD
and plan_* blocks are out of scope in 0.8.x.

Each case is (argument, class, value, check[, other arguments]): check is a
function of the result, the regex of the error, or ("warning", regex).  R's
cases with no Python form are left out, each with a comment: an R ``NA``
argument (Python has no NA; ``None`` is R's ``NULL``), a factor, R's list
(a Python list is the vector).  Positions are 0-based.
"""

import re
import warnings

import pandas as pd
import pytest

import rtfreporter as rr
from rtfreporter import format_count_pct as fcp

ERR = (TypeError, ValueError)
NAN, INF = float("nan"), float("inf")


def _run(cases, run):
    for arg, cls, val, chk, *more in cases:
        args = {arg: val, **(more[0] if more else {})}
        lab = f"{arg} = <{cls}>"
        if isinstance(chk, str):
            with pytest.raises(ERR) as e:
                run(args)
            assert re.search(chk, str(e.value)), (lab, str(e.value))
        elif isinstance(chk, tuple):
            with pytest.warns(UserWarning, match=chk[1]):
                run(args)
        else:
            res = run(args)
            assert chk(res), (lab, res)


def _is(v):
    return lambda x: x == v


# ---- the number formatters ---------------------------------------------------------

EB3_X = [0.5, 1.5, 2.5, -0.5, -1.5, -2.5, 0.0, -0.0]
RD = r'^`rounding` must be "r"'
NA = r"^`na` must be a single string"
NB = r"^`nbsp` must be a single string"


# R: FT-FM102 [FR-FM114 FR-FM115 FR-FM116 FR-FM117 FR-FM118 FR-FM121 FR-FM122 FR-FM124 FR-FM125 FR-FM126 FR-FM127 FR-FM128 FR-FM251 FR-FM252 FR-FM253]
def test_fmt_round_classes_and_boundaries():
    dg = r"^`fmt_round\(digits = \)` must be a single non-negative integer"
    nt = r"^`fmt_round\(\)` formats numeric input"
    r0 = {"digits": 0, "rounding": "r"}
    s0 = {"digits": 0, "rounding": "sas"}
    x123 = {"x": 1.23456}
    xna = {"x": [1, None, NAN]}
    cases = [
        ("x", "halves, r", EB3_X, _is(["0", "2", "2", "0", "-2", "-2", "0", "0"]), r0),
        ("x", "halves, sas", EB3_X, _is(["1", "2", "3", "-1", "-2", "-3", "0", "0"]), s0),
        ("x", "a half at 2 digits", [0.125, 2.675, -2.675, 23.445],
         _is(["0.12", "2.67", "-2.67", "23.44"]), {"rounding": "r"}),
        ("x", "a half at 2 digits, sas", [0.125, 2.675, -2.675, 23.445],
         _is(["0.13", "2.68", "-2.68", "23.45"]), {"rounding": "sas"}),
        ("x", "very large, r", [1e15, 123456789.125], _is(["1000000000000000", "123456789"]), r0),
        ("x", "very large, sas", [1e15, 123456789.125],
         _is(["1000000000000000", "123456789"]), s0),
        ("x", "very large at 2, sas", 123456789.125, _is("123456789.13"), {"rounding": "sas"}),
        ("x", "very small", [1e-15, -1e-300], _is(["0.00", "0.00"]), {"rounding": "sas"}),
        ("x", "just below a half, sas", 1.00499999, _is("1.00"), {"rounding": "sas"}),
        ("x", "just below a half, r", 1.00499999, _is("1.00"), {"rounding": "r"}),
        ("x", "None / NaN / Inf / -Inf", [None, NAN, INF, -INF], _is(["", "", "Inf", "-Inf"])),
        ("x", "length 0", [], _is([])),
        ("x", "integer", 1, _is("1.00")),
        ("x", "text", "1", nt),
        ("x", "logical", True, nt),
        # (a factor: no Python form)
        ("x", "None (R NULL)", None, nt),
        # (R list(1): a Python list is the vector)
        ("digits", "0 (min)", 0, _is("1"), x123),
        ("digits", "15", 15, _is("1.234560000000000"), x123),
        ("digits", "22", 22, lambda x: len(x.split(".")[1]) == 22, x123),
        ("digits", "negative", -1, dg),
        ("digits", "a fraction", 1.5, dg),
        ("digits", "Inf", INF, dg),
        ("digits", "length 2", [1, 2], dg),
        ("digits", "length 0", [], dg),
        ("digits", "None", None, dg),
        ("digits", "a string", "2", dg),
        ("digits", "True", True, dg),
        ("rounding", "r", "r", _is("0.12"), {"x": 0.125}),
        ("rounding", "sas", "sas", _is("0.13"), {"x": 0.125}),
        ("rounding", "another case", "SAS", _is("0.13"), {"x": 0.125}),
        ("rounding", "prefix", "s", RD),
        ("rounding", "unknown", "bogus", RD),
        ("rounding", "a number", 1, RD),
        ("rounding", "length 2", ["r", "sas"], RD),
        ("rounding", "empty string", "", RD),
        ("na", "valid", "-", _is(["1.00", "-", "-"]), xna),
        ("na", "empty string", "", _is(["1.00", "", ""]), xna),
        ("na", "non-ASCII", "欠測", _is(["1.00", "欠測", "欠測"]), xna),
        ("na", "None", None, _is(["1.00", "", ""]), xna),
        ("na", "a number", 1, NA, {"x": [1, None]}),
        ("na", "length 2", ["a", "b"], NA, {"x": [1, None]}),
        ("na", "length 0", [], NA, {"x": [1, None]}),
    ]
    _run(cases, lambda a: rr.fmt_round(**({"x": 1} | a)))


# R: FT-FM103 [FR-FM129 FR-FM131 FR-FM135 FR-FM136 FR-FM137 FR-FM138 FR-FM139 FR-FM141 FR-FM142 FR-FM145 FR-FM146 FR-FM147 FR-FM251 FR-FM252 FR-FM253]
def test_fmt_signif_classes_and_boundaries():
    dg = r"^`fmt_signif\(digits = \)` must be a single positive integer"
    r2 = {"digits": 2, "rounding": "r"}
    s2 = {"digits": 2, "rounding": "sas"}
    two = {"x": [123.456, 0.012345]}
    sm = {"x": 0.012345, "digits": 2}
    xna = {"x": [1, None]}
    cases = [
        ("x", "halves, r", EB3_X,
         _is(["0.50", "1.5", "2.5", "-0.50", "-1.5", "-2.5", "0.0", "0.0"]), r2),
        ("x", "x.x5, r / sas", 0.125, _is("0.12"), r2),
        ("x", "x.x5, sas", 0.125, _is("0.13"), s2),
        ("x", "very large, sas", [1e15, 123456789.125],
         _is(["1000000000000000", "123456789"]), s2),
        ("x", "very small", 1e-15, _is("0.0000000000000010"), s2),
        ("x", "very small, fixed", 1e-15, _is("0.0"), s2 | {"small": "fixed"}),
        ("x", "just below a half, sas", 1.00499999, _is("1.00"),
         {"digits": 3, "rounding": "sas"}),
        ("x", "None / NaN / Inf", [None, NAN, INF, -INF], _is(["-", "-", "Inf", "-Inf"]),
         {"na": "-"}),
        ("x", "text", "1", r"^`fmt_signif\(\)` formats numeric input"),
        ("digits", "1", 1, _is(["123", "0.01"]), two),
        ("digits", "22", 22, lambda x: len(x) == 2, two),
        ("digits", "negative", -1, dg),
        ("digits", "a fraction", 1.5, dg),
        ("digits", "Inf", INF, dg),
        ("digits", "length 2", [1, 2], dg),
        ("digits", "a string", "2", dg),
        ("digits", "True", True, dg),
        ("small", "fixed", "fixed", _is("0.0"), sm),
        ("small", "prefix", "fix", _is("0.0"), sm),
        ("small", "another case", "Fixed", "should be one of"),
        # (R's match.arg() has its own message for a non-string; Python one)
        ("small", "a number", 1, "should be one of"),
        ("na", "None", None, _is(["1.00", ""]), xna),
        ("na", "a number", 1, NA, xna),
        ("na", "length 2", ["a", "b"], NA, xna),
    ]
    _run(cases, lambda a: rr.fmt_signif(**({"x": 1} | a)))


# R: FT-FM104 [FR-FM149 FR-FM151 FR-FM152 FR-FM153 FR-FM154 FR-FM155 FR-FM162 FR-FM164 FR-FM165 FR-FM167 FR-FM172 FR-FM173 FR-FM252 FR-FM253]
def test_fmt_numeric_classes_and_boundaries():
    df = {"g": ["Mean", "SD", "x"], "v": [1.25, 2.35, None], "s": ["a", "b", "c"]}

    def v_is(v):
        return lambda x: x["v"] == v

    dg = r"^`fmt_numeric\(digits = \)` must be a single non-negative integer"
    sg = r"^`fmt_numeric\(signif = \)` must be a single positive integer"
    one = r"^Give exactly one of `signif` or `digits`"
    d1 = {"digits": 1}
    cases = [
        ("digits", "1", 1, v_is(["1.2", "2.4", ""])),
        ("signif", "2", 2, v_is(["1.2", "2.4", ""])),
        ("signif", "both", 2, one, d1),
        ("digits", "neither", None, one),
        ("digits", "negative", -1, dg),
        ("digits", "a fraction", 1.5, dg),
        ("digits", "a string", "1", dg),
        ("digits", "True", True, dg),
        ("signif", "a string", "2", sg),
        ("cols", "a name", "v", v_is(["1.2", "2.4", ""]), d1),
        ("cols", "a position", 1, v_is(["1.2", "2.4", ""]), d1),
        ("cols", "two, one not numeric", ["v", "s"], lambda x: x["s"] == df["s"], d1),
        ("cols", "length 0", [], v_is(df["v"]), d1),
        ("cols", "unknown", "nope", r"^`fmt_numeric\(cols\)` column 'nope' not found", d1),
        ("cols", "-1", -1, r"^`fmt_numeric\(cols\)` index -1 out of range", d1),
        ("cols", "n", 3, r"^`fmt_numeric\(cols\)` index 3 out of range", d1),
        ("cols", "NaN", NAN, r"^`fmt_numeric\(cols\)` must be a column name or a whole position .*not NA", d1),
        ("by", "valid", "g", v_is(["1.2", "2.35", ""]),
         {"formats": {"Mean": {"digits": 1}, ".default": {"digits": 2}}}),
        ("by", "no formats", "g", r"^`fmt_numeric\(by=\)` needs a `formats` dict"),
        ("formats", "without by", {"Mean": {"digits": 1}}, one),
        ("na", "valid", "-", v_is(["1.2", "2.4", "-"]), d1),
        ("na", "a number", 1, NA, d1),
        ("na", "length 2", ["a", "b"], NA, d1),
        ("data", "0 rows", {"g": [], "v": [], "s": []},
         lambda x: all(len(v) == 0 for v in x.values()) and list(x) == list(df), d1),
        # (R as.list(df): a dict of columns is a data frame in Python)
    ]

    def run(a):
        a = {"data": df} | a
        a.setdefault("cols", "v")
        return rr.fmt_numeric(**a)

    _run(cases, run)


# R: FT-FM105 [FR-FM175 FR-FM176 FR-FM177 FR-FM178 FR-FM183 FR-FM184 FR-FM185 FR-FM186 FR-FM187 FR-FM189 FR-FM190 FR-FM191 FR-FM192 FR-FM193 FR-FM194 FR-FM195 FR-FM196 FR-FM249 FR-FM254 FR-FM255]
def test_fmt_count_pct_classes_and_boundaries():
    sp = {"nbsp": " "}
    ps = r"^`pct_sign` must be True or False"
    p50 = {"count": 1, "pct": 0.5}
    c1p50 = {"count": 1, "pct": 50}
    cases = [
        ("count", "0 / 1 / 10 / 100 / None / NaN / Inf", [0, 1, 10, 100, None, NAN, INF],
         _is(["  0       ", "  1  (6.2)", " 10 (50.0)", "100  (100)", "", "", "Inf       "]),
         sp | {"pct": [0, 0.0625, 0.5, 1, 0.5, 0.5, 0.5], "rounding": "r"}),
        ("pct", "x.x5, sas", 0.0625, _is(["  1  (6.3)"]), sp | {"count": 1, "rounding": "sas"}),
        ("pct", "99.95 rounds into the 100 branch", 0.9995, _is(["1999  (100)"]),
         sp | {"count": 1999, "rounding": "sas"}),
        ("pct", "0.05 rounds to 0.0 (r)", 0.0005, _is(["  1  (0.0)"]),
         sp | {"count": 1, "rounding": "r"}),
        ("pct", "a bare None", None, _is(["  1       "]), sp | {"count": 1}),
        ("count", "a bare None", None, _is(["  -       "]), sp | {"pct": 0.5, "na": "-"}),
        ("count", "large", 123456, _is(["123456 (50.0)"]), sp | {"pct": 0.5}),
        ("count", "a fraction", 1.5, r"^`count` must be whole numbers", {"pct": 0.1}),
        ("count", "text", "1", r"^`count` and `pct` must both be numeric", {"pct": 0.1}),
        ("count", "length 0", [], _is([]), {"pct": []}),
        ("count", "mismatched length", [1, 2, 3], r"^`count` and `pct` must have the same length",
         {"pct": [0.1, 0.2]}),
        ("pct", "above 1 as a fraction", 5, ("warning", "`pct` has values above 1"),
         sp | {"count": 1}),
        ("pct_unit", "percent", "percent", _is(["  1 (50.0)"]), sp | c1p50),
        ("pct_unit", "prefix", "per", _is(["  1 (50.0)"]), sp | c1p50),
        ("pct_unit", "another case", "Percent", "should be one of", c1p50),
        ("pct_unit", "a number", 1, "should be one of", c1p50),
        ("nbsp", "a space", " ", _is(["  1 (50.0)", " 10 (50.0)"]),
         {"count": [1, 10], "pct": 0.5}),
        ("nbsp", "empty string", "", _is(["1(50.0)", "10(50.0)"]), {"count": [1, 10], "pct": 0.5}),
        ("nbsp", "non-ASCII", "　", _is(["　　1　(50.0)"]), p50),
        ("nbsp", "length 2", ["a", "b"], NB, p50),
        ("nbsp", "a number", 1, NB, p50),
        ("pct_sign", "True", True, _is(["  1 (50.0%)"]), sp | p50),
        ("pct_sign", "a string", "yes", ps, p50),
        ("pct_sign", "a number", 1, ps, p50),
        ("pct_sign", "length 2", [True, False], ps, p50),
        ("na", "valid", "NE", _is([" NE       ", " 10 (50.0)"]), sp | {"count": [None, 10], "pct": 0.5}),
        ("na", "None", None, _is(["", " 10 (50.0)"]), sp | {"count": [None, 10], "pct": 0.5}),
        ("na", "a number", 1, NA, {"count": NAN, "pct": 0.5}),
        ("na", "length 2", ["a", "b"], NA, {"count": NAN, "pct": 0.5}),
        ("rounding", "unknown", "bogus", RD, {"count": 1, "pct": 0.0625}),
    ]
    # the warning is said once a session (R .warn_once()): forget it first
    fcp._warned_once.discard("fmt_count_pct_fraction")
    with warnings.catch_warnings():
        warnings.simplefilter("always")
        _run(cases, lambda a: rr.fmt_count_pct(**a))


# R: FT-FM106 [FR-FM228 FR-FM233 FR-FM235 FR-FM237 FR-FM238 FR-FM239 FR-FM248 FR-FM254]
def test_fmt_value_paren_classes_and_boundaries():
    x2 = {"x": ["12 (3.4)", "1 (0.5)"]}
    xna = {"x": ["12 (3.4)", None], "nbsp": " "}
    cases = [
        ("x", "shapes", ["12 (3.4)", "1 (0.5)", "123", None, "-1.5 (-0.25)"],
         _is(["  12   (3.4)", "   1   (0.5)", " 123        ", "", "-1.5 (-0.25)"]),
         {"nbsp": " "}),
        ("x", "length 0", [], _is([])),
        ("nbsp", "a space", " ", _is(["12 (3.4)", " 1 (0.5)"]), x2),
        ("nbsp", "empty string", "", _is(["12(3.4)", "1(0.5)"]), x2),
        ("nbsp", "length 2", ["a", "b"], NB, x2),
        ("nbsp", "a number", 1, NB, x2),
        ("na", "valid", "-", _is(["12 (3.4)", " -      "]), xna),
        ("na", "None", None, _is(["12 (3.4)", ""]), xna),
        ("na", "a number", 1, NA, x2),
        ("na", "length 2", ["a", "b"], NA, x2),
        ("rounding", "sas (a half up)", "sas", _is(["6 (101)"]), {"x": "6 (100.5)", "nbsp": " "}),
        ("rounding", "r (a half to even)", "r", _is(["6 (100)"]), {"x": "6 (100.5)", "nbsp": " "}),
        ("rounding", "unknown", "bogus", RD, x2),
    ]
    _run(cases, lambda a: rr.fmt_value_paren(**a))



# ---- listing -----------------------------------------------------------------

def _eb3_ae():
    return {"USUBJID": ["S-01", "S-01", "S-02"], "AGE": [30.0, 30.0, 41.0],
            "AETERM": ["Headache", "Nausea and vomiting", None]}


def _col(frame, j):
    if isinstance(j, str):
        j = frame.column_names.index(j)
    return [r[j] for r in frame.rows]


MA = "should be one of"


# R: FT-LS154 [FR-LS115 FR-LS143 FR-LS144 FR-LS145 FR-LS146 FR-LS151 FR-LS152 FR-LS153 FR-LS154 FR-LS158 FR-LS159 FR-LS160 FR-LS161 FR-LS162 FR-LS163 FR-LS164 FR-LS165 FR-LS251]
def test_listing_col_classes_and_boundaries():
    vr = r"^`vars` must be one or more non-empty source column names"
    sp = r"^`sep` must be a single string, or None"
    wd = r"^`width` must be a single positive number of characters, or None"
    lb = r"^`label` must be a string, or a list of header lines, or None"
    nm = r"^`name` must be a single non-empty string, or None"
    rw = r"^`rel_width` must be a single positive number, or None"
    cr = r"^`collapse_repeats` must be True or False"

    def col1(fld, v):
        return lambda x: getattr(x["spec"].cols[0], fld) == v

    def cell(v):
        return lambda x: _col(x["body"], 0)[:len(v)] == v

    def first_name(v):
        return lambda x: x["body"].column_names[0] == v

    two = {"vars": ["USUBJID", "AGE"]}
    ae = {"vars": "AETERM"}
    cases = [
        ("vars", "one", "USUBJID", cell(["S-01", "S-01", "S-02"])),
        ("vars", "n", ["USUBJID", "AGE"], cell(["S-01/30"])),
        ("vars", "length 0", [], vr),
        ("vars", "empty string", "", vr),
        ("vars", "a number", 1, vr),
        ("vars", "None", None, vr),
        ("vars", "not in data", "NOPE", r'^Column "NOPE" not in `data`'),
        ("sep", "empty string", "", cell(["S-0130"]), two),
        ("sep", "spaced", " / ", cell(["S-01 / 30"]), two),
        ("sep", "non-ASCII", "／", cell(["S-01／30"]), two),
        ("sep", "length 2", ["/", "-"], sp, two),
        ("sep", "a number", 1, sp, two),
        ("width", "1 (min)", 1, cell(["H", "e", "a"]), ae),
        ("width", "10", 10, cell(["Headache", "Nausea", "and", "vomiting"]), ae),
        ("width", "0", 0, wd, ae),
        ("width", "negative", -1, wd, ae),
        ("width", "a string", "10", wd, ae),
        ("width", "length 2", [5, 6], wd, ae),
        ("width", "length 0", [], wd, ae),
        ("width", "True", True, wd, ae),
        ("width", "a fraction", 1.5, wd, ae),
        ("width", "Inf", INF, wd, ae),
        ("label", "valid", "Subject", col1("label", "Subject")),
        ("label", "empty string", "", col1("label", "")),
        ("label", "n lines", ["Unique", "Subject ID"], col1("label", "Unique\nSubject ID")),
        ("label", "non-ASCII", "被験者", col1("label", "被験者")),
        ("label", "long", "l" * 300, col1("label", "l" * 300)),
        ("label", "a number", 1, lb),
        ("label", "length 0", [], lb),
        ("name", "valid", "ID", first_name("ID")),
        ("name", "non-ASCII", "番号", first_name("番号")),
        ("name", "empty string", "", nm),
        ("name", "length 2", ["a", "b"], nm),
        ("name", "a number", 1, nm),
        ("rel_width", "a fraction", 0.5, col1("rel_width", 0.5)),
        ("rel_width", "0", 0, rw),
        ("rel_width", "negative", -1, rw),
        ("rel_width", "a string", "2", rw),
        ("rel_width", "length 2", [1, 2], rw),
        ("rel_width", "True", True, rw),
        ("rel_width", "Inf", INF, rw),
        ("align", "center", "center", col1("align", "center")),
        ("align", "prefix", "r", col1("align", "right")),
        ("align", "another case", "Center", MA),
        ("align", "empty string", "", MA),
        # (R's match.arg() says "must be of length 1"; Python's one message)
        ("align", "length 2", ["left", "right"], MA),
        ("layout", "flow", "flow", col1("layout", "flow")),
        ("layout", "prefix", "st", col1("layout", "stack")),
        ("layout", "unknown", "bogus", MA),
        ("collapse_repeats", "True", True, col1("collapse_repeats", True)),
        ("collapse_repeats", "False", False, col1("collapse_repeats", False)),
        ("collapse_repeats", "a string", "yes", cr),
        ("collapse_repeats", "a number", 1, cr),
        ("collapse_repeats", "length 2", [True, True], cr),
        ("collapse_repeats", "length 0", [], cr),
    ]

    def run(a):
        a = {"vars": "USUBJID"} | a
        spec = rr.listing_spec([rr.listing_col(**a)], spacer=False, blank_row=False)
        return {"spec": spec, "body": rr.build_listing(_eb3_ae(), spec)}

    _run(cases, run)


def _eb3_cols():
    return [rr.listing_col(["USUBJID", "AGE"]), rr.listing_col("AETERM", width=8)]


def _rows_text(frame):
    return [[str(v) for v in r] for r in frame.rows]


# R: FT-LS155 [FR-LS119 FR-LS120 FR-LS121 FR-LS122 FR-LS123 FR-LS124 FR-LS125 FR-LS126 FR-LS127 FR-LS128 FR-LS129 FR-LS131 FR-LS133 FR-LS134 FR-LS135 FR-LS136 FR-LS137 FR-LS138 FR-LS139 FR-LS140 FR-LS141 FR-LS171 FR-LS251]
def test_listing_spec_classes_and_boundaries():
    ty = r"^`type` must be a single listing-template name"
    sp = r"^`sep` must be a single string"

    def lg(a):
        return rf"^`{a}` must be True or False, or None"

    sr = r"^`spacer_rel_width` must be a single positive number, or None"
    rc = r"^`record` must be True, False, or a single column name"
    wf = r"^`wrap` must be a function\(text, width, sep, layout\)"
    base = rr.build_listing(_eb3_ae(), rr.listing_spec(_eb3_cols()))

    def fld(f, v):
        return lambda x: getattr(x["spec"], f) == v

    def nms(v):
        return lambda x: x["body"].column_names == v

    def same(x):
        return (x["body"].column_names == base.column_names
                and _rows_text(x["body"]) == _rows_text(base))

    def first(v):
        return lambda x: _col(x["body"], 0)[0] == v

    cases = [
        ("cols", "strings", ["USUBJID", "AGE"], nms(["USUBJID", ".sp1", "AGE", ".rtf_record"])),
        ("cols", "a duplicate", ["USUBJID", "USUBJID"],
         nms(["USUBJID", ".sp1", "USUBJID_1", ".rtf_record"])),
        ("cols", "None", None, r"^`cols` is required"),
        ("cols", "length 0", [], r"^`cols` must be a non-empty list"),
        ("cols", "a number", 1, r"^`cols` must be a non-empty list"),
        ("cols", "a list of a number", [1], r"^`cols\[0\]` must be a listing_col\(\)"),
        ("type", "valid", "multiline", fld("type", "multiline")),
        ("type", "prefix", "multi", r'^Unknown listing type "multi"'),
        ("type", "another case", "Multiline", r"^Unknown listing type"),
        ("type", "unknown", "bogus", r"^Unknown listing type"),
        ("type", "a number", 1, ty),
        ("type", "length 2", ["multiline", "multiline"], ty),
        ("type", "empty string", "", ty),
        ("sep", "valid", "-", first("S-01-30")),
        ("sep", "empty string", "", first("S-0130")),
        ("sep", "a number", 1, sp),
        ("sep", "length 2", ["/", "-"], sp),
        ("spacer", "False", False, nms(["USUBJID", "AETERM", ".rtf_record"])),
        ("spacer", "a string", "yes", lg("spacer")),
        ("spacer", "a number", 1, lg("spacer")),
        ("spacer", "length 2", [True, False], lg("spacer")),
        ("blank_row", "False", False, lambda x: len(x["body"].rows) == 5),
        ("blank_row", "True", True, lambda x: len(x["body"].rows) == 8),
        ("blank_row_first", "False", False, fld("blank_row_first", False)),
        ("blank_row_first", "a number", 1, lg("blank_row_first")),
        ("spacer_rel_width", "a fraction", 0.25, fld("spacer_rel_width", 0.25)),
        ("spacer_rel_width", "0", 0, sr),
        ("spacer_rel_width", "negative", -1, sr),
        ("spacer_rel_width", "a string", "1", sr),
        ("spacer_rel_width", "length 2", [1, 2], sr),
        ("spacer_rel_width", "Inf", INF, sr),
        ("align", "prefix", "r", fld("align", "right")),
        ("align", "unknown", "bogus", MA),
        ("layout", "flow", "flow", fld("layout", "flow")),
        ("layout", "unknown", "bogus", MA),
        ("wrap", "listing_wrap", rr.listing_wrap, same),
        ("wrap", "a *args function", lambda *a: rr.listing_wrap(*a), same),
        ("wrap", "two arguments", lambda a, b: a, r"^`wrap` must accept four arguments"),
        ("wrap", "a string", "x", wf),
        ("record", "True", True, nms(["USUBJID", ".sp1", "AETERM", ".rtf_record"])),
        ("record", "False", False, nms(["USUBJID", ".sp1", "AETERM"])),
        ("record", "a name", "REC", nms(["USUBJID", ".sp1", "AETERM", "REC"])),
        ("record", "non-ASCII", "記録", nms(["USUBJID", ".sp1", "AETERM", "記録"])),
        ("record", "empty string", "", rc),
        ("record", "a number", 1, rc),
        ("record", "length 2", ["a", "b"], rc),
    ]

    def run(a):
        a = {"cols": _eb3_cols()} | a
        spec = rr.listing_spec(**a)
        return {"spec": spec, "body": rr.build_listing(_eb3_ae(), spec)}

    _run(cases, run)


# R: FT-LS156 [FR-LS101 FR-LS102 FR-LS109 FR-LS112 FR-LS113 FR-LS114]
def test_build_listing_classes_and_boundaries():
    spec = rr.listing_spec(_eb3_cols())

    def dm(r, c):
        return lambda x: (len(x.rows), len(x.column_names)) == (r, c)

    sp = r"^`spec` must be a listing_spec\(\)"
    ae = _eb3_ae()
    na_row = {"USUBJID": [None], "AGE": [None], "AETERM": [None]}
    cases = [
        ("data", "0 rows", {k: [] for k in ae}, dm(0, 4)),
        ("data", "1 row", {k: v[:1] for k, v in ae.items()}, dm(2, 4)),
        ("data", "all None", na_row,
         lambda x: _col(x, "USUBJID")[0] == "" and _col(x, "AETERM")[0] == ""),
        ("data", "non-ASCII", {"USUBJID": ["被験者"], "AGE": [1.0], "AETERM": ["頭痛"]},
         lambda x: _col(x, "USUBJID")[0] == "被験者/1" and _col(x, "AETERM")[0] == "頭痛"),
        # (R's as.list(df): a dict of columns is a data frame in Python)
        # (Python takes more kinds of data than R, and names them)
        ("data", "None", None, r"^`data` must be a pandas or polars DataFrame"),
        ("data", "already built", rr.build_listing(ae, spec),
         r"already been through build_listing\(\)"),
        ("data", "a pandas DataFrame (R: a tibble)", pd.DataFrame(ae), dm(8, 4)),
        ("spec", "None", None, sp),
        ("spec", "a list", [], sp),
        ("spec", "a listing_col()", rr.listing_col("AGE"), sp),
    ]
    _run(cases, lambda a: rr.build_listing(**({"data": ae, "spec": spec} | a)))


# R: FT-LS157 [FR-LS205 FR-LS206 FR-LS212 FR-LS214 FR-LS216 FR-LS217 FR-LS219 FR-LS224 FR-LS225 FR-LS226 FR-LS227 FR-LS228 FR-LS229 FR-LS230 FR-LS232 FR-LS252]
def test_fit_listing_widths_classes_and_boundaries():
    spec = rr.listing_spec([rr.listing_col(["USUBJID", "AGE"]), rr.listing_col("AETERM")])
    tw = r"^`total_width` must be a single positive number of characters"
    mw = r"^`min_width` must be a single positive integer"
    pr = r"^`probs` must be a single number in \[0, 1\]"
    hl = r"^`header_lines` must be a single number >= 1, or math\.inf"
    fs = r"^`font_size_half_points` must be a single positive integer \(half-points\)"
    cm = r"^Could not measure the width of one character"
    fn = r"^`font` must be a single font family name"
    lb = r"^`labels` must be a dict"

    def w(x):
        return [c.width for c in x.cols]

    def adds(n):
        return lambda x: sum(w(x)) + 1 == n

    def wide(x):
        return all(v >= 6 for v in w(x))

    def wider(x):
        return sum(w(x)) > 124            # 18 half-points on the default page: 125

    def lab(v):
        return lambda x: x.cols[0].label == v

    t60 = {"total_width": 60}
    cases = [
        ("total_width", "60", 60, adds(60)),
        ("total_width", "20 (the least that fits two of 6)", 20, adds(20)),
        ("total_width", "1", 1, r"^A total width of 1 character\(s\)"),
        ("total_width", "True", True, tw),
        ("total_width", "0", 0, tw),
        ("total_width", "negative", -1, tw),
        ("total_width", "Inf", INF, tw),
        ("total_width", "length 2", [60, 70], tw),
        ("total_width", "a fraction", 100.7, tw),
        ("total_width", "a string", "100", tw),
        ("min_width", "1 (min)", 1, adds(60), t60),
        ("min_width", "6 (default)", 6, wide, t60),
        ("min_width", "0", 0, mw, t60),
        ("min_width", "Inf", INF, mw, t60),
        ("min_width", "length 2", [6, 7], mw, t60),
        ("min_width", "a fraction", 6.5, mw, t60),
        ("min_width", "a string", "6", mw, t60),
        ("min_width", "True", True, mw, t60),
        ("min_width", "30 (too wide for 60)", 30, r"^A total width of 60", t60),
        ("probs", "0 (min)", 0, adds(60), t60),
        ("probs", "0.5", 0.5, adds(60), t60),
        ("probs", "1 (max)", 1, adds(60), t60),
        ("probs", "just below 0", -0.1, pr, t60),
        ("probs", "just above 1", 1.1, pr, t60),
        ("probs", "a string", "0.9", pr, t60),
        ("probs", "length 2", [0.5, 0.9], pr, t60),
        ("header_lines", "1 (min)", 1, adds(60), t60),
        ("header_lines", "a fraction", 2.5, adds(60), t60),
        ("header_lines", "Inf", INF, adds(60), t60),
        ("header_lines", "0", 0, hl, t60),
        ("header_lines", "just below 1", 0.5, hl, t60),
        ("header_lines", "negative", -1, hl, t60),
        ("header_lines", "a string", "4", hl, t60),
        ("font_size_half_points", "16", 16, wider),
        ("font_size_half_points", "1 (min)", 1, wider),
        ("font_size_half_points", "0", 0, cm),
        ("font_size_half_points", "negative", -1, cm),
        ("font_size_half_points", "NaN (R NA)", NAN, cm),
        ("font_size_half_points", "Inf", INF, cm),
        ("font_size_half_points", "a fraction", 17.5, fs),
        ("font_size_half_points", "a string", "18", fs),
        ("font_size_half_points", "True", True, fs),
        ("font_size_half_points", "length 2", [16, 18], fs),
        ("font_size_half_points", "None", None, fs),
        ("font", "valid", "Arial", lambda x: len(w(x)) == 2),
        ("font", "named slots", {"latin": "Arial", "east_asian": "MS Mincho"},
         lambda x: len(w(x)) == 2),
        ("font", "empty string", "", fn),
        ("font", "a number", 1, fn),
        ("font", "unnamed length 2", ["Arial", "Courier New"], fn),
        ("page", "rtf_page()", rr.rtf_page(orientation="portrait"), lambda x: sum(w(x)) < 124),
        ("page", "an empty dict", {}, lambda x: len(w(x)) == 2),
        ("page", "a string", "a4", r"^`page` must be an rtf_page\(\) object"),
        ("page", "a number", 1, r"^`page` must be an rtf_page\(\) object"),
        ("labels", "named", {"USUBJID": "Subject"}, lab("Subject/AGE"), t60),
        ("labels", "another", {"USUBJID": "S"}, lab("S/AGE"), t60),
        ("labels", "an unknown name", {"NOPE": "x"}, lab("USUBJID/AGE"), t60),
        ("labels", "unnamed", "Subject", lb, t60),
        ("labels", "None name (R NA name)", {None: "x"}, lb, t60),
        ("labels", "a number", 1, lb, t60),
        ("labels", "length 0", {}, lb, t60),
        ("data", "0 rows", {"USUBJID": [], "AGE": [], "AETERM": []}, adds(60), t60),
    ]
    _run(cases, lambda a: rr.fit_listing_widths(**({"data": _eb3_ae()} | a), spec=spec))


# R: FT-LS158 [FR-LS170 FR-LS172 FR-LS174 FR-LS175 FR-LS176 FR-LS177 FR-LS178 FR-LS179 FR-LS180 FR-LS181]
def test_listing_wrap_classes_and_boundaries():
    wd = r"^`width` must be a single positive number, or None"
    sp = r"^`sep` must be a single string, or None"
    txt = {"text": "Nausea/and vomiting"}
    t8 = txt | {"width": 8}
    abc = {"text": "a/b/c", "width": 5}
    w4 = {"width": 4}
    cases = [
        ("width", "1 (min)", 1, lambda x: all(len(s) == 1 for s in x) and len(x) == 18, txt),
        ("width", "5", 5, _is(["Nause", "a/", "and", "vomit", "ing"]), txt),
        ("width", "a fraction (display width)", 1.5, lambda x: all(len(s) == 1 for s in x), txt),
        ("width", "Inf (no limit)", INF, _is(["Nausea/", "and vomiting"]), txt),
        ("width", "None (no limit)", None, _is(["Nausea/and vomiting"]), txt),
        ("width", "0", 0, wd, txt),
        ("width", "negative", -1, wd, txt),
        ("width", "a string", "5", wd, txt),
        ("width", "length 2", [5, 6], wd, txt),
        ("width", "True", True, wd, txt),
        ("sep", "valid", "/", _is(["Nausea/", "and", "vomiting"]), t8),
        ("sep", "empty string", "", _is(["Nausea/a", "nd", "vomiting"]), t8),
        ("sep", "None", None, _is(["Nausea/a", "nd", "vomiting"]), t8),
        ("sep", "a number", 1, sp, t8),
        ("sep", "length 2", ["/", "-"], sp, t8),
        ("layout", "flow", "flow", _is(["a/b/c"]), abc),
        ("layout", "prefix", "fl", _is(["a/b/c"]), abc),
        ("layout", "stack (default)", "stack", _is(["a/", "b/", "c"]), abc),
        ("layout", "unknown", "bogus", MA, abc),
        ("text", "empty string", "", _is([""]), w4),
        ("text", "None (R NA)", None, _is([""]), w4),
        ("text", "length 0", [], _is([]), w4),
        ("text", "n", ["a b c", "dd"], _is([["a b", "c"], ["dd"]]), w4),
        ("text", "non-ASCII (two columns a glyph)", "試験の/頭痛", _is(["試験", "の/", "頭痛"]), w4),
        ("text", "long", "x" * 20, _is(["xxxx"] * 5), w4),
    ]
    _run(cases, lambda a: rr.listing_wrap(**a))


# R: FT-LS159 [FR-LS233 FR-LS235 FR-LS236 FR-LS238 FR-LS239]
def test_collapse_repeats_classes_and_boundaries():
    tb = rr.rtftable({"A": ["x", "x", "y"], "B": ["1", "1", "2"]})

    def a_is(v):
        return lambda x: _col(x, "A") == v

    # (a blanked repeat is None, R's NA: it prints as an empty cell)
    blank = a_is(["x", None, "y"])
    rg = r"^`collapse_repeats` index"
    cases = [
        ("cols", "a name", "A", blank),
        ("cols", "a position", 0, blank),
        ("cols", "a list of name and position", ["A", 1],
         lambda x: _col(x, "A") == ["x", None, "y"] and _col(x, "B") == ["1", None, "2"]),
        ("cols", "two names", ["A", "B"], blank),
        ("cols", "length 0", [], a_is(["x", "x", "y"])),
        ("cols", "None", None, a_is(["x", "x", "y"])),
        ("cols", "-1 (R 0)", -1, rg),
        ("cols", "n", 2, rg),
        ("cols", "negative", -2, rg),
        ("cols", "NaN (R NA)", NAN, r"^`collapse_repeats` must be a column name or a whole position .*not NA"),
        ("cols", "unknown", "NOPE", r"^`collapse_repeats` column 'NOPE' not found"),
        ("cols", "another case", "a", r"^`collapse_repeats` column 'a' not found"),
        ("x", "a list of pages", [tb, tb],
         lambda x: len(x) == 2 and _col(x[1], "A") == ["x", None, "y"]),
        ("x", "an empty list", [], _is([])),
        ("x", "a dict of columns (R a data.frame)", {"A": [1]},
         r"^`collapse_repeats\(\)` expects an RtfTable"),
        ("x", "None", None, r"^`collapse_repeats\(\)` expects an RtfTable"),
    ]
    _run(cases, lambda a: rr.collapse_repeats(**({"x": tb, "cols": "A"} | a)))

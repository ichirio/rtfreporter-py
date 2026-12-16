"""Port of R tests/testthat/test-tm-thicken-8.R (the listing tools and the
assembly tools): one test per R block, named after it.  Not ported:
FT-AS5801 (EMF through R's devEMF) and FT-AS5802 (rtfreporter_ai_manual()),
which are R-only.  listing_code() and listing_wrap_code() write Python
source (docs/r-differences.md): their blocks check the same settings and the
round trip in Python."""

import contextlib
import inspect
import re

import pytest

import rtfreporter as rr
from test_r_assemble_toc_title import _asm, _headings, _input, _inputs, _labels, _paras


def _col(page, name):
    j = page.column_names.index(name)
    return [r[j] for r in page.rows]


def _msg(fn, *a, **kw):
    with pytest.raises((ValueError, TypeError)) as e:
        fn(*a, **kw)
    return str(e.value)


def _df():
    return {"A": ["Alpha", "Beta"], "B": ["one two three", "x"], "C": ["c1", "c2"]}


def _label(b, i=0):
    return b.listing.cols[i].label


# ------------------------------------------------------------------- LS

# R: FT-LS5801 [FR-LS118]
def test_listing_spec_holds_every_setting_and_prints_them():
    sp = rr.listing_spec([rr.listing_col(["A", "B"], width=8, name="AB"), rr.listing_col("C")])
    assert isinstance(sp, rr.ListingSpec)
    assert [c.name for c in sp.cols] == ["AB", "C"]
    assert sp.type == "multiline"
    assert sp.sep == "/"
    assert sp.spacer is True
    assert sp.spacer_rel_width == 1
    assert sp.blank_row is True
    assert sp.blank_row_first is True
    assert sp.align == "left"
    assert sp.layout == "stack"
    assert callable(sp.wrap)
    assert sp.record_col == ".rtf_record"
    over = rr.listing_spec([rr.listing_col("C")], sep="-", spacer=False, align="right")
    assert (over.sep, over.align) == ("-", "right")
    assert over.spacer is False
    out = str(sp).split("\n")
    assert out[:6] == ["<rtf_listing_spec>", "  type    : multiline", "  columns : 2 (+ gutters)",
                       "    - AB  <- A / B  [wrap 8]", "    - C  <- C", "  record  : .rtf_record"]
    assert str(over).split("\n")[2] == "  columns : 1"


# R: FT-LS5802 [FR-LS129]
def test_custom_wrap_lays_out_cells_and_headers():
    d = _df()
    calls = []

    def spy(text, width, sep, layout):
        calls.append({"text": text, "width": width, "sep": sep, "layout": layout})
        return [f"<{text}>"]

    def texts():
        return [c["text"] for c in calls]
    sp = rr.listing_spec([rr.listing_col(["A", "C"], width=12, name="AC")], wrap=spy,
                         spacer=False, blank_row=False)
    b = rr.build_listing(d, sp)
    assert _col(b, "AC") == ["<Alpha/>", "<c1>", "<Beta/>", "<c2>"]
    assert all(t in texts() for t in ("Alpha/", "c1", "Beta/", "c2"))
    assert _label(b) == "<A/>\n<C>"
    assert all(t in texts() for t in ("A/", "C"))
    calls.clear()
    rr.build_listing(d, rr.listing_spec([rr.listing_col(["A", "C"], width=12, layout="flow")],
                                        wrap=spy))
    assert "Alpha/c1" in texts()
    assert "Alpha/" not in texts()
    calls.clear()
    rr.build_listing(d, rr.listing_spec([rr.listing_col(["A", "C"])], wrap=spy))
    assert "Alpha/c1" in texts()
    assert calls[0]["width"] is None
    cols = [rr.listing_col(["A", "B"], width=8, name="AB"), rr.listing_col("C", width=3)]
    assert rr.listing_spec(cols).wrap_custom is False
    assert rr.listing_spec(cols, wrap=spy).wrap_custom is True
    via = _col(rr.build_listing(d, rr.listing_spec(cols, wrap=rr.listing_wrap)), "AB")
    assert via == _col(rr.build_listing(d, rr.listing_spec(cols)), "AB")
    assert via[:5] == ["Alpha/", "one two", "three", "", "Beta/"]
    assert (rr.build_listing(d, rr.listing_spec(cols, wrap=None)).rows
            == rr.build_listing(d, rr.listing_spec(cols)).rows)


# R: FT-LS5803 [FR-LS130]
def test_custom_wrap_is_called_positionally():
    d = {"A": ["x1", "p1"], "B": ["y", "q"]}
    seen = []

    def fn(a, b, c, d):
        seen.append({"text": a, "width": b, "sep": c, "layout": d})
        return [a, "second"]
    sp = rr.listing_spec([rr.listing_col(["A", "B"], width=10, name="AB", sep="+")], wrap=fn,
                         spacer=False, blank_row=False)
    b = rr.build_listing(d, sp)
    assert _col(b, "AB") == ["x1+", "second", "y", "second", "p1+", "second", "q", "second"]
    assert all(isinstance(z["text"], str) for z in seen)
    assert all(isinstance(z["width"], (int, float)) and z["width"] > 0 for z in seen)
    assert all(z["sep"] == "+" for z in seen)
    assert all(z["layout"] in ("stack", "flow") for z in seen)
    assert [z["layout"] for z in seen][:3] == ["flow", "flow", "flow"]
    seen.clear()
    rr.build_listing(d, rr.listing_spec([rr.listing_col("A")], wrap=fn, layout="flow", sep="|"))
    assert seen[0]["width"] is None
    assert seen[0]["layout"] == "flow"
    assert seen[0]["sep"] == "|"
    seen.clear()
    rr.build_listing(d, rr.listing_spec([rr.listing_col("A", layout="stack")], wrap=fn,
                                        layout="flow"))
    assert seen[0]["layout"] == "stack"


# R: FT-LS5804 [FR-LS131]
def test_record_column_and_a_record_kept_on_one_page():
    d = {"A": ["x1", "p1", "r1"], "B": ["y", "q", "s"]}
    cols = [rr.listing_col(["A", "B"], width=5, name="AB")]
    sp = rr.listing_spec(cols, spacer=False, blank_row_first=False)
    assert sp.record_col == ".rtf_record"
    assert rr.build_listing(d, sp).column_names == ["AB", ".rtf_record"]
    assert rr.build_listing(d, rr.listing_spec(cols, spacer=False, record="REC")).column_names == [
        "AB", "REC"]
    assert rr.build_listing(d, rr.listing_spec(cols, spacer=False,
                                               record=False)).column_names == ["AB"]
    assert rr.listing_spec(cols, record=False).record_col is None
    for rc in (True, "REC"):
        pages = rr.as_rtftables(d, listing=rr.listing_spec(cols, spacer=False,
                                                           blank_row_first=False, record=rc),
                                max_rows=7)
        assert [len(p.rows) for p in pages] == [6, 3], rc
        assert pages[0].column_names == ["AB"], rc
        assert _col(pages[1], "AB") == ["r1/", "s", ""], rc


# R: FT-LS5805 [FR-LS142]
def test_listing_col_defaults_and_print():
    cl = rr.listing_col("USUBJID")
    assert isinstance(cl, rr.ListingCol)
    assert cl.vars == ["USUBJID"]
    assert cl.name == "USUBJID"
    for k in ("width", "label", "sep", "align", "layout"):
        assert getattr(cl, k) is None, k
    assert str(cl).split("\n") == ["<rtf_listing_col>", "  name  : USUBJID",
                                   "  vars  : USUBJID", "  width : (no wrap)"]
    d = _df()
    sp = rr.listing_spec([rr.listing_col(["A", "C"], name="AC")], sep="-", align="right",
                         layout="flow", spacer=False)
    assert _col(rr.build_listing(d, sp), "AC")[0] == "Alpha-c1"
    assert rr.as_rtftables(d, listing=sp)[0].col_spec[0].align == "right"
    long = {"A": ["word " * 30]}
    assert _col(rr.build_listing(long, rr.listing_spec([rr.listing_col("A")], spacer=False)),
                "A")[0] == ("word " * 30).strip()


# R: FT-LS5806 [FR-LS148]
def test_a_one_string_label_wraps_to_width():
    d = {"PT": ["x"], "AGESEX": ["y"]}

    def lab(*a, **kw):
        sp = rr.listing_spec([rr.listing_col(*a, **kw)], spacer=False)
        return _label(rr.build_listing(d, sp))
    assert lab("PT", label="Preferred term of the event", width=16) == (
        "Preferred term\nof the event")
    assert lab("PT", label="Preferred term of the event") == "Preferred term of the event"
    assert lab("AGESEX", label="Age/Sex", width=10) == "Age/Sex"
    assert lab("AGESEX", label="Age/Sex", width=5) == "Age/\nSex"
    sp = rr.listing_spec([rr.listing_col("PT", label="Preferred term of the event", width=16)],
                         spacer=False)
    assert rr.as_rtftables(d, listing=sp)[0].col_header[0].labels[0] == (
        "Preferred term\nof the event")


# R: FT-LS5807 [FR-LS149] (R's label attribute: pandas attrs["labels"])
def test_label_none_derives_the_header():
    pd = pytest.importorskip("pandas")
    d = pd.DataFrame({"A": ["Alpha"], "B": ["x"]})
    d.attrs["labels"] = {"A": "Subject ID"}

    def lab(width=None, **kw):
        sp = rr.listing_spec([rr.listing_col(["A", "B"], width=width, name="AB", **kw)],
                             spacer=False)
        return _label(rr.build_listing(d, sp))
    assert lab() == "Subject ID/B"
    assert lab(sep=" | ") == "Subject ID | B"
    assert lab(8) == "Subject\nID/\nB"

    def one(v):
        return _label(rr.build_listing(d, rr.listing_spec([rr.listing_col(v)], spacer=False)))
    assert one("A") == "Subject ID"
    assert one("B") == "B"
    tb = rr.as_rtftables(d, listing=rr.listing_spec(
        [rr.listing_col(["A", "B"], width=8, name="AB")], spacer=False))[0]
    assert tb.col_header[0].labels[0] == "Subject\nID/\nB"
    plain = {"USUBJID": ["A1", "A2"]}
    sp = rr.listing_spec([rr.listing_col("USUBJID")])
    assert rr.fit_listing_widths(plain, sp, labels={"USUBJID": "Unique Subject ID"},
                                 total_width=60).cols[0].label == "Unique Subject ID"
    assert rr.fit_listing_widths(plain, sp, total_width=60).cols[0].label == "USUBJID"


# R: FT-LS5808 [FR-LS152]
def test_listing_col_name():
    d = _df()

    def nm(cl):
        return rr.build_listing(d, rr.listing_spec([cl], spacer=False, record=False)).column_names
    assert nm(rr.listing_col("A", name="COL01")) == ["COL01"]
    assert nm(rr.listing_col(["B", "A"], name="COL01")) == ["COL01"]
    assert nm(rr.listing_col("A")) == ["A"]
    assert nm(rr.listing_col(["B", "A"])) == ["B"]
    assert rr.listing_col(["B", "A"], name="COL01").name == "COL01"
    assert rr.listing_col(["B", "A"]).name == "B"
    assert _col(rr.build_listing(d, rr.listing_spec([rr.listing_col(["A", "C"], name="COL01")],
                                                    spacer=False)), "COL01")[0] == "Alpha/c1"
    sp = rr.listing_spec([rr.listing_col("A", name="X"), rr.listing_col("A", name="Y")],
                         spacer=False, record=False)
    assert rr.build_listing(d, sp).column_names == ["X", "Y"]


# R: FT-LS5809 [FR-LS153]
def test_rel_width_fallbacks():
    d = {"A": ["a"]}

    def rw(cl):
        return rr.as_rtftables(d, listing=rr.listing_spec([cl], spacer=False))[0].col_rel_width
    assert rw(rr.listing_col("A", rel_width=12, width=5)) == [12]
    assert rw(rr.listing_col("A", rel_width=0.5)) == [0.5]
    assert rw(rr.listing_col("A", width=5, label="a long label")) == [5]
    assert rw(rr.listing_col("A", label="ab\nabcdef")) == [6]
    assert rw(rr.listing_col("A", label="abc")) == [3]
    assert rw(rr.listing_col("A", label="")) == [10]
    two = rr.listing_spec([rr.listing_col("A", rel_width=7),
                           rr.listing_col("A", name="A2", width=4)])
    assert rr.as_rtftables(d, listing=two)[0].col_rel_width == [7, 1, 4]


# R: FT-LS5810 [FR-LS154]
def test_listing_col_align_or_the_listings():
    d = _df()

    def al(spec):
        return [s.align for s in rr.as_rtftables(d, listing=spec)[0].col_spec]
    cols = [rr.listing_col("A", align="right"), rr.listing_col("B", align="center"),
            rr.listing_col("C")]
    assert al(rr.listing_spec(cols)) == ["right", "left", "center", "left", "left"]
    assert al(rr.listing_spec(cols, align="center")) == ["right", "center", "center", "center",
                                                         "center"]
    assert rr.listing_col("A", align="left").align == "left"
    assert rr.listing_col("A").align is None
    assert rr.listing_spec([rr.listing_col("A")]).align == "left"


# R: FT-LS5811 [FR-LS171]
def test_listing_wrap_is_the_multiline_rule():
    d = {"A": ["Alpha", "Beta"], "B": ["one two three", "x"], "C": ["a/b/c", "d"]}

    def cols():
        return [rr.listing_col(["A", "B"], width=8, name="AB"), rr.listing_col("C", width=20)]
    base = rr.build_listing(d, rr.listing_spec(cols())).rows
    assert rr.build_listing(d, rr.listing_spec(cols(), wrap=rr.listing_wrap)).rows == base
    assert rr.build_listing(d, rr.listing_spec(
        cols(), wrap=lambda *a: rr.listing_wrap(*a))).rows == base
    assert rr.listing_wrap("a/b/c", 20, "/") == ["a/", "b/", "c"]
    assert rr.listing_wrap("a/b/c", 20, "/", layout="stack") == ["a/", "b/", "c"]
    assert rr.listing_wrap("a/b/c", 20, "/", layout="flow") == ["a/b/c"]
    assert _col(rr.build_listing(d, rr.listing_spec(cols(), spacer=False)), "C")[:2] == [
        "a/b/c", ""]
    seen = []

    def spy(text, width, sep, layout):
        if text == "a/b/c":
            seen.append(layout)
        return rr.listing_wrap(text, width, sep, layout)
    rr.build_listing(d, rr.listing_spec(cols(), wrap=spy))
    assert seen == ["flow"]


# R: FT-LS5812 [FR-LS172]
def test_listing_wrap_breaks_after_the_separator_first():
    w = rr.listing_wrap
    assert w("Nausea/and vomiting", 8, "/") == ["Nausea/", "and", "vomiting"]
    assert w("Nausea/and vomiting", 8) == ["Nausea/", "and", "vomiting"]
    assert w("Nausea/and vomiting", 8, "") == ["Nausea/a", "nd", "vomiting"]
    assert w("Nausea/and vomiting", 8, None) == ["Nausea/a", "nd", "vomiting"]
    assert w("A.BBBBBBBB", 4, ".") == ["A.", "BBBB", "BBBB"]
    assert w("AxBBBBBBBB", 4, ".") == ["AxBB", "BBBB", "BB"]
    assert w("A|B|C", 3, "|") == ["A|", "B|", "C"]


# R: FT-LS5813 [FR-LS173]
def test_listing_wrap_breaks_after_a_space_comma_or_hyphen():
    w = rr.listing_wrap
    assert w("aa bb cc dd", 6, "") == ["aa bb", "cc dd"]
    assert w("ab,cd,ef,gh", 6, "") == ["ab,cd,", "ef,gh"]
    assert w("ab-cd-ef-gh", 6, "") == ["ab-cd-", "ef-gh"]
    assert w("aa bb", 6, "") == ["aa bb"]
    lines = w("UPPER RESPIRATORY TRACT INFECTION", 16, "/")
    assert lines == ["UPPER", "RESPIRATORY", "TRACT INFECTION"]
    assert all(x <= 16 for x in rr.listing_disp_width(lines))
    b = rr.build_listing({"A": ["aa bb cc dd"]}, rr.listing_spec(
        [rr.listing_col("A", width=6)], spacer=False, record=False, blank_row=False))
    assert _col(b, "A") == ["aa bb", "cc dd"]


# R: FT-LS5814 [FR-LS185] (Python source: its header names the version, the
# entry and the contract; the rule's comments are kept)
def test_listing_wrap_code_header_and_comments():
    src = rr.listing_wrap_code("house_rule").split("\n")
    assert src[0] == (f'# The "multiline" wrapping rule from rtfreporter {rr.__version__}, '
                      "to edit.")
    assert src[2] == "#   listing_spec(cols, wrap=house_rule)"
    head = "\n".join(src[:7])
    assert "(text, width, sep, layout)" in head
    assert "`width` may" in head and "None" in head
    assert '"stack" or "flow"' in head
    assert rr.listing_wrap_code("other_rule").split("\n")[2] == (
        "#   listing_spec(cols, wrap=other_rule)")
    assert any("# A token wider than the column on its own." in x for x in src)


def _exec(code):
    ns = {}
    exec("from rtfreporter import listing_col, listing_spec\nspec = " + code, ns)
    return ns["spec"]


# R: FT-LS5815 [FR-LS189] (Python source, a string, rather than R's lines)
def test_listing_code_round_trips_the_spec():
    d = {"USUBJID": ["S-001", "S-002"], "AGE": ["30", "41"],
         "AETERM": ["Headache", "Nausea and vomiting"]}
    sp = rr.listing_spec([rr.listing_col(["USUBJID", "AGE"]), rr.listing_col("AETERM")])
    fitted = rr.fit_listing_widths(d, sp, total_width=50, labels={
        "USUBJID": "Unique Subject ID", "AGE": "Age", "AETERM": "Preferred Term"})
    code = rr.listing_code(fitted)
    assert isinstance(code, str)
    lines = code.split("\n")
    assert lines[0] == "listing_spec(["
    assert lines[-1] == "])"
    again = _exec(code)
    assert isinstance(again, rr.ListingSpec)
    assert [c.width for c in again.cols] == [c.width for c in fitted.cols]
    assert [c.label for c in again.cols] == [c.label for c in fitted.cols]
    assert [c.name for c in again.cols] == [c.name for c in fitted.cols]
    a, b = rr.as_rtftables(d, listing=again), rr.as_rtftables(d, listing=fitted)
    assert [p.rows for p in a] == [p.rows for p in b]
    assert [p.col_rel_width for p in a] == [p.col_rel_width for p in b]
    assert _exec(rr.listing_code(sp)).cols == sp.cols


# R: FT-LS5816 [FR-LS191]
def test_listing_code_writes_each_columns_settings():
    sp = rr.listing_spec([
        rr.listing_col(["A", "B"], width=12, sep=" | ", layout="flow", name="X", rel_width=7,
                       align="center", collapse_repeats=True, label="L1\nL2"),
        rr.listing_col("C")])
    code = rr.listing_code(sp)
    b1 = _exec(code).cols[0]
    assert b1.vars == ["A", "B"]
    assert b1.width == 12
    assert b1.sep == " | "
    assert b1.layout == "flow"
    assert b1.name == "X"
    assert b1.rel_width == 7
    assert b1.align == "center"
    assert b1.collapse_repeats is True
    assert b1.label == "L1\nL2"
    assert "    listing_col('C')," in code.split("\n")


# R: FT-LS5817 [FR-LS247] (a missing sep is Python's own TypeError; R's NA has
# no Python form)
def test_catx_sep_checks():
    msg = "`sep` must be a single string."
    for bad in (1, True, ["/", "-"], [], None):
        assert _msg(rr.catx, bad, "a") == msg, bad
    assert rr.catx("-", "a", "b") == ["a-b"]
    assert rr.catx("", "a", "b") == ["ab"]


# R: FT-LS5818 [FR-LS251]
def test_fractional_or_infinite_widths_stop():
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        wd = "`width` must be a single positive number of characters, or None."
        assert _msg(rr.listing_col, "A", width=1.5) == wd
        assert _msg(rr.listing_col, "A", width=float("inf")) == wd
        assert _msg(rr.listing_col, "A", rel_width=float("inf")) == (
            "`rel_width` must be a single positive number, or None.")
        assert _msg(rr.listing_spec, [rr.listing_col("A")], spacer_rel_width=float("inf")) == (
            "`spacer_rel_width` must be a single positive number, or None.")
    assert rr.listing_col("A", width=2).width == 2
    assert rr.listing_col("A", rel_width=1.5).rel_width == 1.5


# R: FT-LS5819 [FR-LS252]
def test_fit_argument_checks_and_a_named_font():
    d = {"A": ["aaaa", "bb"], "B": ["c", "dddddd"]}
    sp = rr.listing_spec([rr.listing_col("A"), rr.listing_col("B")])
    f = rr.fit_listing_widths
    for bad in (100.7, "100", True):
        assert _msg(f, d, sp, total_width=bad) == (
            "`total_width` must be a single positive number of characters."), bad
    for bad in (6.5, "6", True):
        assert _msg(f, d, sp, total_width=60, min_width=bad) == (
            "`min_width` must be a single positive integer."), bad
    fs = "`font_size_half_points` must be a single positive integer (half-points)."
    for bad in (17.5, "18", True, [16, 18], None):
        assert _msg(f, d, sp, font_size_half_points=bad) == fs, bad
    for bad in (0, -1, float("inf")):
        assert "Could not measure the width of one character" in _msg(
            f, d, sp, font_size_half_points=bad), bad
    for bad in ("", 12, ["Arial", "Courier New"]):
        assert _msg(f, d, sp, font=bad).startswith(
            "`font` must be a single font family name, or a "), bad
    by_latin = f(d, sp, font="Arial")
    assert f(d, sp, font={"latin": "Arial", "east_asian": "SimSun"}) == by_latin
    assert f(d, sp, font={"east_asian": "SimSun", "latin": "Arial"}) == by_latin


def _fit_df():
    return {"ID": ["S1", "S2", "S3"], "AGE": ["30", "41", "5"],
            "TERM": ["Headache", "Nausea and vomiting", "Rash"]}


def _fit_spec(**kw):
    return rr.listing_spec([rr.listing_col("ID"), rr.listing_col("AGE"), rr.listing_col("TERM")],
                           **kw)


def _w(spec):
    return [c.width for c in spec.cols]


# R: FT-LS5820 [FR-LS205]
def test_fit_returns_the_spec_with_widths_and_the_measurement():
    d, sp = _fit_df(), _fit_spec()
    f = rr.fit_listing_widths(d, sp, total_width=60)
    assert isinstance(f, rr.ListingSpec)
    assert [c.name for c in f.cols] == ["ID", "AGE", "TERM"]
    for k in ("type", "sep", "spacer", "spacer_rel_width", "blank_row", "blank_row_first",
              "align", "layout", "wrap", "wrap_custom", "record_col"):
        assert getattr(f, k) == getattr(sp, k), k
    assert all(c.width is None for c in sp.cols)
    assert all(isinstance(c.width, int) and c.width > 0 for c in f.cols)
    fit = f.fit
    assert fit["total_width"] == 60
    assert fit["gutter"] == 2
    assert fit["demand"] == {"ID": 6, "AGE": 6, "TERM": pytest.approx(16.8)}
    assert fit["fixed"] == [False, False, False]
    assert _w(f) == [12, 12, 34]
    out = str(f).split("\n")
    assert "  fitted  : 58 + 2 gutter of 60 characters" in out
    assert "    ID    width =  12 fit (demand 6.0)" in out
    assert "    TERM  width =  34 fit (demand 16.8)" in out


# R: FT-LS5821 [FR-LS207]
def test_gutters_come_out_of_the_budget_first():
    d = _fit_df()

    def fit_w(**kw):
        f = rr.fit_listing_widths(d, _fit_spec(**kw), total_width=60)
        return _w(f), f.fit["gutter"]
    for kw, g, total in (({}, 2, 58), ({"spacer_rel_width": 0.5}, 1, 59),
                         ({"spacer_rel_width": 2}, 4, 56), ({"spacer": False}, 0, 60)):
        w, gut = fit_w(**kw)
        assert gut == g, kw
        assert sum(w) == total, kw
    one = rr.fit_listing_widths(d, rr.listing_spec([rr.listing_col("TERM")]), total_width=60)
    assert _w(one) == [60]


# R: FT-LS5822 [FR-LS208]
def test_widths_the_author_set_are_kept():
    d = _fit_df()
    sp = rr.listing_spec([rr.listing_col("ID", width=10), rr.listing_col("AGE"),
                          rr.listing_col("TERM")])
    f = rr.fit_listing_widths(d, sp, total_width=60)
    assert _w(f) == [10, 13, 35]
    assert sum(_w(f)) + 2 == 60
    assert f.fit["fixed"] == [True, False, False]
    small = rr.fit_listing_widths(d, rr.listing_spec([rr.listing_col("ID"), rr.listing_col("AGE"),
                                                      rr.listing_col("TERM", width=3)]),
                                  total_width=60)
    assert _w(small)[2] == 3
    all_set = rr.listing_spec([rr.listing_col("ID", width=10), rr.listing_col("AGE", width=4),
                               rr.listing_col("TERM", width=30)])
    for tw in (60, 20):
        g = rr.fit_listing_widths(d, all_set, total_width=tw)
        assert _w(g) == [10, 4, 30], tw
        assert g.fit["fixed"] == [True, True, True], tw


# R: FT-LS5823 [FR-LS209]
def test_a_columns_demand():
    d = {"Q": ["a", "a", "a", "q" * 20], "H": ["x"] * 4, "T": ["y"] * 4, "M": ["z"] * 4}
    labs = {"Q": "Q", "H": "aaaa bbbb cccc dddd", "T": "abcdefghijkl mn", "M": "M"}
    sp = rr.listing_spec([rr.listing_col(v) for v in "QHTM"], spacer=False)

    def dem(tw=45, **kw):
        return rr.fit_listing_widths(d, sp, total_width=tw, labels=labs, **kw).fit["demand"]
    inf = float("inf")
    assert dem(probs=1, header_lines=2, min_width=3) == {"Q": 20, "H": 10, "T": 12, "M": 3}
    assert dem(probs=0, header_lines=2, min_width=3) == {"Q": 3, "H": 10, "T": 12, "M": 3}
    assert dem(probs=0, header_lines=4, min_width=3) == {"Q": 3, "H": 5, "T": 12, "M": 3}
    assert dem(probs=0, header_lines=inf, min_width=3) == {"Q": 3, "H": 4, "T": 12, "M": 3}
    assert dem(probs=0, header_lines=inf, min_width=8) == {"Q": 8, "H": 8, "T": 12, "M": 8}
    kw = {"labels": labs, "probs": 1, "header_lines": 2, "min_width": 3}
    assert _w(rr.fit_listing_widths(d, sp, total_width=45, **kw)) == [20, 10, 12, 3]
    assert _w(rr.fit_listing_widths(d, sp, total_width=90, **kw)) == [40, 20, 24, 6]


# R: FT-LS5824 [FR-LS211]
def test_the_fit_writes_rel_width_and_a_frozen_label():
    pd = pytest.importorskip("pandas")
    d = pd.DataFrame({"A": ["aaa", "bbb"], "B": ["cc", "dd"], "C": ["e", "f"]})
    d.attrs["labels"] = {"A": "Alpha label words", "B": "Beta\nline2"}
    sp = rr.listing_spec([rr.listing_col(["A", "B"], name="AB"),
                          rr.listing_col("C", rel_width=40, label="MINE")])
    f = rr.fit_listing_widths(d, sp, total_width=50)
    assert f.cols[0].rel_width == float(_w(f)[0])
    assert f.cols[0].label == "Alpha label words/\nBeta\nline2"
    assert f.cols[1].rel_width == 40
    assert f.cols[1].label == "MINE"
    d.attrs["labels"] = {"A": "Alpha label words", "B": "Beta"}
    f2 = rr.fit_listing_widths(d, sp, total_width=50)
    assert f2.cols[0].label == "Alpha label words/Beta"
    w2 = _w(f2)
    by_hand = rr.listing_spec([rr.listing_col(["A", "B"], name="AB", width=w2[0]),
                               rr.listing_col("C", width=w2[1], rel_width=40, label="MINE")])
    a, b = rr.as_rtftables(d, listing=f2), rr.as_rtftables(d, listing=by_hand)
    assert [p.rows for p in a] == [p.rows for p in b]
    assert [p.col_rel_width for p in a] == [p.col_rel_width for p in b]
    assert [[h.labels for h in p.col_header] for p in a] == [
        [h.labels for h in p.col_header] for p in b]


# R: FT-LS5825 [FR-LS212]
def test_fit_page_takes_the_page_the_listing_is_rendered_on():
    d, sp = _fit_df(), _fit_spec(spacer=False)

    def total(**kw):
        return sum(_w(rr.fit_listing_widths(d, sp, **kw)))
    land = total(page=rr.rtf_page(orientation="landscape", paper_size="a4"))
    port = total(page=rr.rtf_page(orientation="portrait", paper_size="a4"))
    assert land > port
    assert land > total(page=rr.rtf_page(orientation="landscape", paper_size="letter"))
    assert total(page=rr.rtf_page(orientation="landscape", paper_size="a4", margin_left_in=2,
                                  margin_right_in=2)) < land
    assert total(page={"orientation": "portrait", "paper_size": "a4"}) == port
    assert total(page=None) == total()
    assert total(page=rr.rtf_page()) == total()
    assert (rr.fit_listing_widths(d, sp, total_width=50, page=rr.rtf_page(orientation="portrait"))
            == rr.fit_listing_widths(d, sp, total_width=50))
    assert total(total_width=50, page=rr.rtf_page(margin_left_in=4)) == 50


# R: FT-LS5826 [FR-LS217]
def test_fit_labels_give_the_words():
    d = {"USUBJID": ["S-001", "S-002"], "AGE": ["30", "41"]}
    sp = rr.listing_spec([rr.listing_col(["USUBJID", "AGE"], name="UA"),
                          rr.listing_col("AGE", name="A2")], spacer=False)
    labs = {"USUBJID": "Unique Subject Identifier", "AGE": "Age"}
    f = rr.fit_listing_widths(d, sp, total_width=60, labels=labs)
    assert f.cols[0].label == "Unique Subject Identifier/Age"
    assert f.cols[1].label == "Age"
    hdr = _label(rr.build_listing(d, f)).split("\n")
    assert hdr[-1] == "Age"
    assert all(x <= f.cols[0].width for x in rr.listing_disp_width(hdr))
    with_labs = f.fit["demand"]["UA"]
    no_labs = rr.fit_listing_widths(d, sp, total_width=60).fit["demand"]["UA"]
    assert with_labs >= 10
    assert no_labs < with_labs
    pd = pytest.importorskip("pandas")
    dl = pd.DataFrame(d)
    dl.attrs["labels"] = {"AGE": "Age at baseline"}
    g = rr.fit_listing_widths(dl, sp, total_width=60, labels={"USUBJID": "Subject"})
    assert g.cols[0].label == "Subject/Age at baseline"


# R: FT-LS5827 [FR-LS218]
def test_header_lines():
    assert inspect.signature(rr.fit_listing_widths).parameters["header_lines"].default == 4
    d = {"H": ["x"], "F": ["y"]}
    labs = {"H": "aaaa bbbb cccc dddd", "F": "f"}
    sp = rr.listing_spec([rr.listing_col("H"), rr.listing_col("F")], spacer=False)

    def dem(**kw):
        return rr.fit_listing_widths(d, sp, total_width=60, labels=labs, min_width=1,
                                     **kw).fit["demand"]["H"]
    assert dem(header_lines=1) == 19
    assert dem(header_lines=2) == 10
    assert dem(header_lines=4) == 5
    assert dem() == 5
    assert dem(header_lines=10) == 4
    assert dem(header_lines=float("inf")) == 4

    def w(h):
        return _w(rr.fit_listing_widths(d, sp, total_width=60, labels=labs, min_width=1,
                                        header_lines=h))[0]
    assert w(1) > w(4)
    fixed = rr.listing_spec([rr.listing_col("H", width=8), rr.listing_col("F")], spacer=False)
    assert _w(rr.fit_listing_widths(d, fixed, total_width=60, labels=labs,
                                    header_lines=1))[0] == 8


# R: FT-LS5828 [FR-LS236] (covered: extends tests/test_phase4_helpers.py with
# the comparison to as_rtftables(collapse_repeats=) and the whole-table case)
def test_collapse_repeats_on_pages_and_as_the_argument():
    df = {"g": ["A", "A", "A", "A", "B"], "v": [1, 2, 3, 4, 5]}
    pages = rr.as_rtftables(df, split="rows", split_rows=[2, 4])
    assert [len(p.rows) for p in pages] == [2, 2, 1]
    out = rr.collapse_repeats(pages, cols="g")
    assert len(out) == 3
    assert _col(out[0], "g") == ["A", None]
    assert _col(out[1], "g") == ["A", None]
    assert _col(out[2], "g") == ["B"]
    whole = rr.collapse_repeats(rr.rtftable(df), cols="g")
    assert _col(whole, "g") == ["A", None, None, None, "B"]
    via = rr.as_rtftables(df, split="rows", split_rows=[2, 4], collapse_repeats="g")
    assert [_col(p, "g") for p in out] == [_col(p, "g") for p in via]
    assert [_col(p, "v") for p in out] == [_col(p, "v") for p in via]
    assert all(isinstance(p, rr.RtfTable) for p in out)


# ------------------------------------------------------------------- AS

# R: FT-AS5803 [FR-AS253] (the EMF half is R's devEMF: not in Python)
def test_rtf_figures_hands_the_render_arguments_to_each_plot_object(tmp_path):
    pytest.importorskip("matplotlib")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    def fn():
        plt.plot([1])

    def blk(doc):
        return [p["content"] for p in doc._pages]

    def same(a, b):
        return all(getattr(a, k) == getattr(b, k) for k in ("img_type", "img_width", "img_height"))
    assert blk(rr.rtf_figures(rr.rtf_document(), [fn, fn]))[0].img_type == "png"
    b = blk(rr.rtf_figures(rr.rtf_document(), [fn, fn], render_width=4, render_height=3,
                           render_dpi=100, png_device="auto"))
    ref = rr.rtfplot(fn, render_width=4, render_height=3, render_dpi=100, png_device="auto")
    assert same(b[0], ref)
    assert same(b[1], ref)
    assert (ref.img_width, ref.img_height) == (400, 300)
    other = blk(rr.rtf_figures(rr.rtf_document(), fn, render_width=6, render_height=2,
                               render_dpi=100))
    assert (other[0].img_width, other[0].img_height) == (600, 200)
    png = str(tmp_path / "p.png")
    plt.figure(figsize=(6, 4), dpi=100)
    plt.plot([1])
    plt.savefig(png)
    made = rr.rtfplot(fn)
    fs = blk(rr.rtf_figures(rr.rtf_document(), [png, made], render_format="png",
                            render_width=5))
    assert [x.img_type for x in fs] == ["png", "png"]
    assert (fs[0].img_width, fs[0].img_height) == (600, 400)
    plt.close("all")


# R: FT-AS5804 [FR-AS258]
def test_toc_label_missing_takes_the_title(tmp_path):
    f = _inputs(tmp_path, {"t_14_1_1": "Table 14.1.1 Demographics",
                           "t_14_2_1": "Table 14.2.1 Adverse Events"})
    f = f + [_input(tmp_path, "untitled_listing.rtf", title=None)]
    auto = _asm(f, toc="auto")
    none = _asm(f, toc=[{"file": x} for x in f])
    assert _labels(none) == ["Table 14.1.1 Demographics", "Table 14.2.1 Adverse Events",
                             "untitled_listing"]
    assert _labels(none) == _labels(auto)
    some = _asm(f, toc=[{"file": x, "label": lb}
                        for x, lb in zip(f, [None, "Safety AEs", None], strict=True)])
    assert _labels(some) == ["Table 14.1.1 Demographics", "Safety AEs", "untitled_listing"]
    all_given = _asm(f, toc=[{"file": x, "label": lb}
                             for x, lb in zip(f, ["a", "b", "c"], strict=True)])
    assert _labels(all_given) == ["a", "b", "c"]

    def outline(lines, pat):
        return any(re.search(pat, x) for x in lines)
    assert outline(some, r"outlinelevel0 Table 14\.1\.1 Demographics\\par")
    assert outline(some, r"outlinelevel0 Safety AEs\\par")
    assert outline(some, r"outlinelevel0 untitled_listing\\par")
    assert outline(none, r"outlinelevel0 Table 14\.1\.1 Demographics\\par")
    assert not outline(all_given, r"outlinelevel0 Table 14\.1\.1")


# R: FT-AS5805 [FR-AS267]
def test_toc_heading_printed_where_it_changes(tmp_path):
    f = _inputs(tmp_path, {f"t_14_{i}_1": t for i, t in enumerate("ABCDEF", start=1)})

    def toc(heading=None):
        rows = [{"file": x, "label": lb} for x, lb in zip(f, "ABCDEF", strict=True)]
        if heading is not None:
            for r, h in zip(rows, heading, strict=True):
                r["heading"] = h
        return _asm(f, toc=rows)
    x = toc(["X", "X", None, "", "Y", "X"])
    assert _headings(x) == ["X", "Y", "X"]
    p = _paras(x)
    want = {2: "X\\par}", 3: "fldrslt A}", 4: "fldrslt B}", 5: "fldrslt C}", 6: "fldrslt D}",
            7: "Y\\par}", 8: "fldrslt E}", 9: "X\\par}", 10: "fldrslt F}"}
    for i, s in want.items():
        assert s in p[i], i
    assert len(p) == 11
    assert _headings(toc(["Same"] * 6)) == ["Same"]
    assert _headings(toc([None, "", None, "", None, ""])) == []
    assert _headings(toc()) == []


@contextlib.contextmanager
def _opts(**kw):
    old = rr.rtfreporter_options(**kw)
    try:
        yield
    finally:
        rr.rtfreporter_options(**old)


# R: FT-AS5806 [FR-AS255]
def test_toc_title_fills_the_session_tokens(tmp_path):
    f = [_input(tmp_path, "t_14_1_1.rtf", "Table 14.1.1 {STUDY} Demographics",
                tokens={"STUDY": "DOC-7"}),
         _input(tmp_path, "t_14_2_1.rtf", "Table 14.2.1 B")]
    with _opts(tokens={"STUDY_ID": "XYZ-101", "ODD": "a{b}c"},
               render_time="2026-11-12 09:30:00", program="work/tfl/t_toc.py"):
        def title(t):
            return _paras(_asm(f, toc="auto", toc_title=t))[0]
        assert title("Study {STUDY_ID}") == "{\\pard\\qc\\b\\fs28 Study XYZ-101\\par}"
        assert title("{ODD}") == "{\\pard\\qc\\b\\fs28 a\\{b\\}c\\par}"
        prog = title("On {DATETIME:%Y-%m-%d} by {PROGRAM}")
        assert re.fullmatch(r"\{\\pard\\qc\\b\\fs28 On 2026-11-12 by [^{}]+\\par\}", prog)
        assert "PROGRAM" not in prog
        assert "t_toc.py" in prog
        assert re.search(r"Page \\chpgn \\par\}$", title("Page {AUTO_PAGE}"))
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            x = _asm(f, toc="auto", toc_title="Contents {NO_SUCH_TOKEN}")
        assert _paras(x)[0] == "{\\pard\\qc\\b\\fs28 Contents \\{NO_SUCH_TOKEN\\}\\par}"
        assert title("Contents {STUDY}") == "{\\pard\\qc\\b\\fs28 Contents \\{STUDY\\}\\par}"
        assert _labels(_asm(f, toc="auto"))[0] == "Table 14.1.1 DOC-7 Demographics"


# R: FT-AS5807 [FR-AS256]
def test_toc_title_alignment_and_checks(tmp_path):
    f = _inputs(tmp_path, {"t_14_1_1": "A", "t_14_2_1": "B"})

    def title(t):
        return _paras(_asm(f, toc="auto", toc_title=t))[0]
    assert title({"l": "Contents"}) == "{\\pard\\ql\\b\\fs28 Contents\\par}"
    assert title({"c": "Contents"}) == "{\\pard\\qc\\b\\fs28 Contents\\par}"
    assert title({"r": "Contents"}) == "{\\pard\\qr\\b\\fs28 Contents\\par}"
    assert title("Contents") == "{\\pard\\qc\\b\\fs28 Contents\\par}"
    out = str(tmp_path / "assembled.rtf")
    for bad in (["A", "B"], {"l": "A", "r": "B"}, 1, []):
        assert "`toc_title` must be a single string." in _msg(
            rr.assemble_rtf, f, out, toc="auto", toc_title=bad, overwrite=True), bad
    assert "`assemble_rtf()` row 1: a cell may only be named l, c or r" in _msg(
        rr.assemble_rtf, f, out, toc="auto", toc_title={"x": "Contents"}, overwrite=True)

"""R tests/testthat/test-validation-ls.R, ported (P5d batch d).

The listing area's leaf requirements.  A built listing is a Frame here: R's
``attr(b, "rtf_listing")`` is ``b.listing``; a variable's ``label``
attribute is the pandas frame's ``attrs["labels"]``; listing_code() writes
Python source (one string; a trailing comma after every column).
"""

import pandas as pd
import pytest

import rtfreporter as rr


def _ls_ae():
    return {"USUBJID": [f"XP-01-{i:03d}" for i in range(1, 7)],
            "AEDECOD": ["HEADACHE", "NAUSEA", "DIZZINESS"] * 2}


def _ls_spec(**kw):
    return rr.listing_spec([rr.listing_col("USUBJID"), rr.listing_col("AEDECOD")], **kw)


def _col(frame, j):
    """A built listing's column, by name or position."""
    if isinstance(j, str):
        j = frame.column_names.index(j)
    return [r[j] for r in frame.rows]


def _body(d, *cols):
    return rr.build_listing(d, rr.listing_spec(list(cols), spacer=False, blank_row=False,
                                               record=False))


# R: FT-LS147 [FR-LS231 FR-LS232]
def test_fit_stops_on_no_writable_width_and_unmeasurable_character():
    d = _ls_ae()
    msg = "The page's margins leave no writable width."
    # 6 + 6 inches of margin: more than the sheet is wide
    for page in (rr.rtf_page(margin_left_in=6, margin_right_in=6),
                 {"margin_left_in": 6, "margin_right_in": 6}):
        with pytest.raises(ValueError) as e:
            rr.fit_listing_widths(d, _ls_spec(), page=page)
        assert str(e.value) == msg
    # a size of 0 (or NaN, R's NA) gives no width to one character, whatever the font
    with pytest.raises(ValueError) as e:
        rr.fit_listing_widths(d, _ls_spec(), font="Arial", font_size_half_points=0)
    assert str(e.value) == 'Could not measure the width of one character in font "Arial".'
    with pytest.raises(ValueError) as e:
        rr.fit_listing_widths(d, _ls_spec(), font="Courier New",
                              font_size_half_points=float("nan"))
    assert str(e.value) == ('Could not measure the width of one character in font '
                            '"Courier New".')


# R: FT-LS148 [FR-LS126]
def test_spec_blank_row_first_is_passed_on_to_every_page():
    d = _ls_ae()

    def blanks(spec):
        return [p.blank_rows for p in rr.as_rtftables(d, listing=spec, max_rows=3)]

    # None takes the template's True
    assert _ls_spec().blank_row_first is True
    on = blanks(_ls_spec())
    assert len(on) > 1
    for b in on:
        assert b == [0]                    # every page, not only the first
    assert _ls_spec(blank_row_first=False).blank_row_first is False
    off = blanks(_ls_spec(blank_row_first=False))
    assert len(off) == len(on)
    for b in off:
        assert 0 not in b


# R: FT-LS149 [FR-LS194]
def test_listing_code_indent_spaces_before_each_listing_col_two_by_default():
    spec = _ls_spec()

    def cols(code):
        return [ln for ln in code.split("\n") if "listing_col(" in ln]

    assert cols(rr.listing_code(spec)) == ["  listing_col('USUBJID'),", "  listing_col('AEDECOD'),"]
    assert cols(rr.listing_code(spec, indent=4)) == [
        "    listing_col('USUBJID'),", "    listing_col('AEDECOD'),"]
    assert cols(rr.listing_code(spec, indent=0)) == [
        "listing_col('USUBJID'),", "listing_col('AEDECOD'),"]
    # the first and last lines are not indented
    code = rr.listing_code(spec, indent=4).split("\n")
    assert code[0] == "listing_spec(["
    assert code[-1] == "])"


# R: FT-LS150 [FR-LS213]
def test_fit_font_turns_the_page_into_characters_none_is_the_option():
    d = _ls_ae()

    def tw(**kw):
        return rr.fit_listing_widths(d, _ls_spec(), **kw).fit["total_width"]

    courier = tw(font="Courier New")
    arial = tw(font="Arial")
    # Arial's digit is narrower than Courier's, so more of them fit
    assert arial > courier
    old = rr.rtfreporter_options(font="Courier New")
    try:
        assert tw() == courier
        rr.rtfreporter_options(font="Arial")
        assert tw() == arial
    finally:
        rr.rtfreporter_options(**old)


# R: FT-LS164 [FR-LS256 FR-LS155 FR-LS148]
def test_one_variable_column_keeps_a_fitting_value_too_wide_breaks_after_sep():
    x = {"AGESEX": ["64/M", "41/F"]}

    # #910's repro, through the default type
    b = rr.build_listing(x, rr.listing_spec(
        type="multiline", cols=[rr.listing_col("AGESEX", label="Age/Sex", width=10)]))
    assert _col(b, "AGESEX") == ["64/M", "", "41/F", ""]
    assert b.listing.cols[0].label == "Age/Sex"

    # the value fits exactly, and one character short
    assert _col(_body(x, rr.listing_col("AGESEX", width=4)), 0) == ["64/M", "41/F"]
    assert _col(_body(x, rr.listing_col("AGESEX", width=3)), 0) == ["64/", "M", "41/", "F"]

    # too wide: the separator is still a place to break, and the line fills
    w = {"T": ["COMPLETED/UPPER/HYPERGLYCAEMIA"]}
    assert _col(_body(w, rr.listing_col("T", width=22)), 0) == [
        "COMPLETED/UPPER/", "HYPERGLYCAEMIA"]
    assert _col(_body(w, rr.listing_col("T", width=10)), 0) == [
        "COMPLETED/", "UPPER/", "HYPERGLYCA", "EMIA"]

    # full-width characters count as two columns: the value below is 7 wide
    fw = {"V": ["６４/男"]}
    assert _col(_body(fw, rr.listing_col("V", width=7)), 0) == ["６４/男"]
    assert _col(_body(fw, rr.listing_col("V", width=6)), 0) == ["６４/", "男"]

    # the header of a one-variable column: one line when it fits, the same
    # rule when it does not; a list is the author's layout and is left alone
    def lab(width, label):
        return _body(x, rr.listing_col("AGESEX", width=width, label=label)).listing.cols[0].label

    assert lab(10, "Age/Sex") == "Age/Sex"
    assert lab(5, "Age/Sex") == "Age/\nSex"
    assert lab(10, ["Age/", "Sex"]) == "Age/\nSex"
    assert lab(10, "Age/\nSex") == "Age/\nSex"
    # derived from the variable's own label
    xl = pd.DataFrame(x)
    xl.attrs["labels"] = {"AGESEX": "Age/Sex"}
    assert _body(xl, rr.listing_col("AGESEX", width=10)).listing.cols[0].label == "Age/Sex"

    # layout = "flow" is what it was
    assert _col(_body(x, rr.listing_col("AGESEX", width=10, layout="flow")), 0) == [
        "64/M", "41/F"]
    assert _col(_body(w, rr.listing_col("T", width=22, layout="flow")), 0) == rr.listing_wrap(
        w["T"][0], 22, layout="flow")


# R: FT-LS165 [FR-LS257 FR-LS155 FR-LS150]
def test_two_variable_column_starts_each_variable_on_a_line_sep_in_value_is_data():
    d = pd.DataFrame({"A": ["A/B", "A/B", None, "", "COMPLETED/UPPER/HYPERGLYCAEMIA"],
                      "B": ["C", None, "C/D", "C", "X"]})
    b = _body(d, rr.listing_col(["A", "B"], width=20, name="AB"))
    # per record: the lines of one cell (cells are padded with "")
    ab = _col(b, "AB")
    cells, at = [], 0
    for n in (2, 1, 1, 1, 3):
        cells.append(ab[at:at + n])
        at += n
    assert cells[0] == ["A/B/", "C"]
    assert cells[1] == ["A/B"]            # B missing: no trailing "/"
    assert cells[2] == ["C/D"]            # A missing: a value, not a join
    assert cells[3] == ["C"]              # A empty
    assert cells[4] == ["COMPLETED/UPPER/", "HYPERGLYCAEMIA/", "X"]

    # the same variables under "flow": one joined text, as before
    bf = _body(d.iloc[0:3], rr.listing_col(["A", "B"], width=20, layout="flow", name="AB"))
    assert _col(bf, "AB") == ["A/B/C", "A/B", "C/D"]

    # a derived header stacks the labels of the variables, as the cell does,
    # and a "/" inside one label is words
    d.attrs["labels"] = {"A": "Age/Sex", "B": "Term"}

    def hdr(**kw):
        return _body(d, rr.listing_col(["A", "B"], **kw)).listing.cols[0].label

    assert hdr(width=20) == "Age/Sex/\nTerm"
    assert hdr(width=20, layout="flow") == "Age/Sex/Term"
    assert hdr() == "Age/Sex/Term"         # no width: one line


# R: FT-LS166 [FR-LS129 FR-LS171 FR-LS257]
def test_wrap_listing_wrap_changes_nothing_custom_wrap_called_per_value():
    d = {"A": ["A/B", "64/M", None], "B": ["C", "HEADACHE", "D/E"]}
    cols = [rr.listing_col(["A", "B"], width=12, name="AB"),
            rr.listing_col("A", width=4, name="A1")]
    default = rr.build_listing(d, rr.listing_spec(cols))
    same = rr.build_listing(d, rr.listing_spec(cols, wrap=rr.listing_wrap))
    assert same.column_names == default.column_names
    assert same.rows == default.rows
    assert same.listing.cols[0].label == default.listing.cols[0].label

    seen = []

    def spy(text, width, sep, layout):
        seen.append({"text": text, "layout": layout})
        return rr.listing_wrap(text, width, sep, layout)

    rr.build_listing({"A": ["A/B"], "B": ["C"]},
                     rr.listing_spec([rr.listing_col(["A", "B"], width=12, label="")], wrap=spy))
    assert [s["text"] for s in seen] == ["", "A/B/", "C"]   # the header, then the two values
    assert all(s["layout"] == "flow" or s["text"] == "" for s in seen)

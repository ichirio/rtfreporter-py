"""Port of R tests/testthat/test-dots-check.R (R #301 / #302): a misspelt
argument of a verb is never silently dropped.  R's verbs take `...` and warn
about an unknown name; Python's take keyword arguments, and an unknown one is
a TypeError -- stricter, the same intent.  Python 3.13+ adds the near miss
("Did you mean 'cols'?") to that message; it is checked only there.  R's partial
matching (`col =` for `cols =`) does not exist in Python (docs/r-differences.md).
R's internal `.check_dots()` / `.valid_args()` are not ported."""

import sys

import pytest

import rtfreporter as rr


HINT = sys.version_info >= (3, 13)   # "Did you mean" for keywords: 3.13+


def _unknown(arg, near):
    """The TypeError's message: the unknown keyword on every version, and the
    near miss too where Python names it."""
    msg = f"unexpected keyword argument '{arg}'"
    return msg + (f".*Did you mean '{near}'" if HINT else "")


def _mk():
    return rr.rtftable({"P": ["a", "b"], "Q": ["x", "y"], "V1": ["12.5", "3.45"],
                        "V2": ["100.25", "7.5"]}, border="tfl", row_title=[0, 1])


def test_the_301_typo_is_an_error_naming_the_argument():
    with pytest.raises(TypeError, match=_unknown("colS", "cols")):
        rr.set_decimal_split(_mk(), colS=[2, 3])


def test_a_missing_cols_is_an_error_not_a_silent_clear():
    with pytest.raises(ValueError, match="`cols` is required"):
        rr.set_decimal_split(_mk())


def test_an_explicit_cols_none_still_clears():
    tbl = rr.set_decimal_split(_mk(), cols=[2, 3])
    assert tbl.decimal_split is not None
    assert rr.set_decimal_split(tbl, cols=None).decimal_split is None


def test_the_correct_spelling_is_unaffected():
    assert rr.set_decimal_split(_mk(), cols=[2, 3]).decimal_split["cols"] == [2, 3]


def test_a_page_list_with_the_correct_spelling():
    pages = rr.paginate_cols(_mk(), at=3, keep=[0, 1])
    assert len(pages) == 2
    out = rr.set_decimal_split(pages, cols=[2])
    assert out[0].decimal_split["cols"] == [2]
    with pytest.raises(TypeError, match="colS"):
        rr.set_decimal_split(pages, colS=[2])


def test_a_positional_call_through_a_page_list():
    pages = rr.paginate_cols(_mk(), at=3, keep=[0, 1])
    assert len(rr.add_header_row(pages, ["A", "B", "C"])) == 2


@pytest.mark.parametrize("call,arg,near", [
    (lambda t: rr.style_cols(t, cols=0, alignn="right"), "alignn", "align"),
    (lambda t: rr.style_body(t, rows=0, bolt=True), "bolt", "bold"),
    (lambda t: rr.style_zone(t, headr={"bold": True}), "headr", "header"),
    (lambda t: rr.paginate_cols(t, at=3, kepp=[0, 1]), "kepp", "keep"),
    (lambda t: rr.add_header_row(t, row=["A", "B", "C", "D"], positon="top"), "positon",
     "position"),
])
def test_each_verb_names_the_unknown_argument(call, arg, near):
    with pytest.raises(TypeError, match=_unknown(arg, near)):
        call(_mk())


def test_set_col_header_takes_its_rows_positionally():
    assert len(rr.set_col_header(_mk(), ["A", "B", "C", "D"]).col_header) == 1


def test_existing_pipelines_are_unaffected():
    out = rr.paginate_cols(
        rr.style_body(rr.style_cols(rr.set_decimal_split(_mk(), cols=[2, 3]),
                                    cols=0, align="left"), rows=0, bold=True),
        at=3, keep=[0, 1])
    assert len(out) == 2

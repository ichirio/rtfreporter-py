"""R tests/testthat/test-validation-boundaries-batch4.R, ported (P5d batch d).

The number-format block (FT-FM107) only; FT-AS142 is ported with the
assemble blocks, and the plan_* blocks are out of scope in 0.8.x.  Each
case is (argument, class, value, check), check a function of the result or
the regex of the error.
"""

import re

import pytest

import rtfreporter as rr

ERR = (TypeError, ValueError)


def _run(cases, run):
    for arg, cls, val, chk, *more in cases:
        args = {arg: val, **(more[0] if more else {})}
        lab = f"{arg} = <{cls}>"
        if isinstance(chk, str):
            with pytest.raises(ERR) as e:
                run(args)
            assert re.search(chk, str(e.value)), lab
        else:
            assert chk(run(args)), lab


def _is(v):
    return lambda x: x == v


# R: FT-FM107 [FR-FM146 FR-FM173]
def test_zero_significant_digits_minimum_of_digits_and_signif():
    dg = r"^`fmt_signif\(digits = \)` must be a single positive integer\."
    x = [123.456, 0.012345]
    cases = [
        ("digits", "1 (the minimum)", 1, _is(["123", "0.01"])),
        ("digits", "1.0", 1.0, _is(["123", "0.01"])),
        ("digits", "0", 0, dg),
        ("digits", "0.0", 0.0, dg),
        ("digits", "-0", -0.0, dg),
        ("digits", "0.5 (between 0 and 1)", 0.5, dg),
    ]
    _run(cases, lambda a: rr.fmt_signif(x, **a))

    df = {"g": ["a", "b"], "v": [0.012345, 5.678]}

    def v_is(v):
        return lambda r: r["v"] == v

    sg = r"^`fmt_numeric\(signif = \)` must be a single positive integer\."
    dn = r"^`fmt_numeric\(digits = \)` must be a single non-negative integer\."
    by = {"by": "g"}
    cases = [
        ("signif", "1 (the minimum)", 1, v_is(["0.01", "6"])),
        ("signif", "0", 0, sg),
        ("signif", "0.0", 0.0, sg),
        ("digits", "0 (the minimum)", 0, v_is(["0", "6"])),
        ("digits", "-1", -1, dn),
        ("formats", "a rule's signif 0", {"a": {"signif": 0}, "b": {"digits": 1}}, sg, by),
        ("formats", "a rule's signif 1", {"a": {"signif": 1}, "b": {"digits": 0}},
         v_is(["0.01", "6"]), by),
        ("formats", "a rule's digits 0", {"a": {"digits": 0}, "b": {"signif": 2}},
         v_is(["0", "5.7"]), by),
        ("formats", "a rule's digits -1", {"a": {"digits": -1}, "b": {"digits": 1}}, dn, by),
    ]
    _run(cases, lambda a: rr.fmt_numeric(df, cols="v", **a))

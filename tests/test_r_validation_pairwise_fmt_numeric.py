"""R tests/testthat/test-validation-pairwise-fmt-numeric.R, ported (P5d batch d).

fmt_numeric(): its mode (one rule for every cell, or a carrier column and a
formats dict) with cols, small, rounding and na, pairwise; the help's own
anchors; and a decision table of the calls it refuses.  R's data.frame is a
dict of columns; positions are 0-based (R's c(2, 3) is [1, 2]).
"""

import itertools

import pytest

import rtfreporter as rr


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


def _fn_df():
    return {"stat": ["n", "Mean", "SD", "Hdr", "  Mean"],
            "A": [24, 902.3312, 230.1234, None, 12.5],
            "B": [30, 0.0004567, 23.445, None, None],
            "C": ["a", "b", "c", "d", "e"]}


def _fn_one(v, rule, small, rounding, na):
    """The formatter a rule stands for."""
    if rule.get("small") is not None:
        small = rule["small"]
    if rule.get("signif") is not None:
        return rr.fmt_signif(v, rule["signif"], rounding=rounding, small=small, na=na)
    return rr.fmt_round(v, rule["digits"], rounding=rounding, na=na)


def _fn_formats(kind):
    if kind == "by_all":
        return {"n": {"digits": 0}, "Mean": {"signif": 4}, "SD": {"signif": 3},
                "Hdr": {"digits": 1}}
    return {".default": {"digits": 2}}


# R: FT-FM108 [FR-FM148 FR-FM149 FR-FM151 FR-FM152 FR-FM153 FR-FM154 FR-FM155 FR-FM156 FR-FM157 FR-FM158 FR-FM160 FR-FM161 FR-FM162 FR-IX404]
def test_pairwise_mode_cols_small_rounding_na_rule_small():
    cand = _expand_grid(mode=["signif", "digits", "by_all", "by_default"],
                        cols=["A", "AB", "pos", "AC"], small=["signif", "fixed"],
                        rounding=["NULL", "r", "sas"], na=["empty", "dash"],
                        rule=["none", "ruled"])
    cand = [r for r in cand if r["rule"] == "none" or r["mode"] in ("by_all", "by_default")]
    rows, need, covered = _allpairs(cand)
    assert covered == need
    assert len(rows) < 40
    colsets = {"A": ["A"], "AB": ["A", "B"], "pos": [1, 2], "AC": ["A", "C"]}
    d = _fn_df()
    names = list(d)
    for r in rows:
        na = "-" if r["na"] == "dash" else ""
        rounding = None if r["rounding"] == "NULL" else r["rounding"]
        cols = colsets[r["cols"]]
        args = {"cols": cols, "small": r["small"], "rounding": rounding, "na": na}
        if r["mode"] == "signif":
            args["signif"] = 3

            def rule_of(key):
                return {"signif": 3}
        elif r["mode"] == "digits":
            args["digits"] = 1

            def rule_of(key):
                return {"digits": 1}
        else:
            f = _fn_formats(r["mode"])
            if r["rule"] == "ruled":
                f["SD"] = {"signif": 3, "small": "fixed"}
            args["by"] = "stat"
            args["formats"] = f

            def rule_of(key, f=f):
                return f.get(key) or f[".default"]
        out = rr.fmt_numeric(d, **args)
        label = "/".join(r.values())
        assert list(out) == names, label
        assert out["stat"] == d["stat"], label
        assert out["C"] == d["C"], label
        chosen = [names[c] if isinstance(c, int) else c for c in cols]
        numcols = [c for c in chosen if c in ("A", "B")]
        for nm in {"A", "B"} - set(numcols):
            assert out[nm] == d[nm], (label, nm)
        for nm in numcols:
            want = [na if v is None else
                    _fn_one(v, rule_of(d["stat"][k].strip()), r["small"], rounding, na)
                    for k, v in enumerate(d[nm])]
            assert out[nm] == want, (label, nm)


# R: fmt_numeric() anchors: the help's own values for small and rounding, per mode
def test_anchors_small_and_rounding_per_mode():
    v = {"k": ["a", "b"], "x": [0.0004567, 23.445]}
    assert rr.fmt_numeric(v, "x", signif=4)["x"][0] == "0.0004567"
    assert rr.fmt_numeric(v, "x", signif=4, small="fixed")["x"][0] == "0.000"
    assert rr.fmt_numeric(v, "x", by="k", formats={"a": {"signif": 4, "small": "fixed"},
                                                   "b": {"signif": 4}})["x"][0] == "0.000"
    assert rr.fmt_numeric(v, "x", digits=2)["x"][1] == "23.44"
    assert rr.fmt_numeric(v, "x", digits=2, rounding="sas")["x"][1] == "23.45"


# R: FT-FM109 [FR-FM152 FR-FM159 FR-FM165 FR-FM166 FR-FM167 FR-FM169 FR-FM170 FR-FM171 FR-IX404]
def test_decision_table_refused_accepted_returned_whole():
    d = _fn_df()
    full = {"n": {"digits": 0}, "Mean": {"signif": 4}, "SD": {"signif": 3}}

    def err(*args, msg, **kw):
        with pytest.raises((TypeError, ValueError)) as e:
            rr.fmt_numeric(d, *args, **kw)
        assert msg in str(e.value)

    err("A", msg="Give exactly one of `signif` or `digits`")
    err("A", signif=3, digits=1, msg="Give exactly one of `signif` or `digits`")
    err("A", by="stat", signif=3, formats=full,
        msg="Give either `by` + `formats`, or `signif` / `digits` -- not both.")
    err("A", by="stat", digits=1, formats=full,
        msg="Give either `by` + `formats`, or `signif` / `digits` -- not both.")
    err("A", by="stat", msg="`fmt_numeric(by = )` needs a `formats` dict.")
    err("A", by="stat", formats={}, msg="`fmt_numeric(by = )` needs a `formats` dict.")
    # the keys "Mean" and "SD" have non-missing cells and no rule
    err(["A", "B"], by="stat", formats={"n": full["n"]}, msg="no format for 'Mean', 'SD'")
    err("A", by="stat", formats=full | {"Hdr": {"digits": 1, "signif": 2}},
        msg="must give exactly one of `signif` or `digits`")
    err("A", by="stat", formats=full | {"Hdr": {"small": "fixed"}},
        msg="must give exactly one of `signif` or `digits`")
    err("A", by="stat", formats=full | {"Hdr": 1}, msg="must be a dict")
    # accepted: the unmatched key is on a row with nothing to format, or .default covers it
    ok = rr.fmt_numeric(d, ["A", "B"], by="stat", formats=full)
    assert ok["A"][3] == ""
    ok = rr.fmt_numeric(d, "A", by="stat",
                        formats={"n": full["n"], ".default": {"digits": 3}})
    assert ok["A"][1] == "902.331"
    # nothing numeric selected: the data comes back whole, whatever the mode arguments
    assert rr.fmt_numeric(d, "C") == d
    assert rr.fmt_numeric(d, "C", by="stat", formats={}) == d

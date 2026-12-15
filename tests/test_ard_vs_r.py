"""ard(Summary, Count) compared with R's cards (``data-raw/ard_oracle/ard_oracle_r.R``
writes ``tests/ard_golden/``).

Compared in this order: keys and row count, missing values, integers exactly,
then decimals with ``abs(py - r) <= 1e-12 * max(1, abs(r))``.  Row order is a
separate test, since a comparison on sorted keys cannot see an order change.
"""

import json
import math
from pathlib import Path

import pytest

import rtfreporter as rr

HERE = Path(__file__).parent
GOLDEN = HERE / "ard_golden"
if not (HERE.parent / "data-raw" / "ard_oracle" / "cases.json").is_file():
    pytest.skip("data-raw/ard_oracle/ is not here (an sdist): the R oracle inputs are "
                "in the repository only", allow_module_level=True)
CASES = json.loads((HERE.parent / "data-raw" / "ard_oracle" / "cases.json").read_text())
NAMES = sorted(CASES)
INTEGER_STATS = {"N", "n"}
KEY = ("group1", "group1_level", "variable", "variable_level", "context", "stat_name")


def _operations(cs):
    if "operations" not in cs:
        return [rr.Summary(cs["variables"])]
    ops = []
    for op in cs["operations"]:
        if op["type"] == "summary":
            ops.append(rr.Summary(op["variables"]))
            continue
        den = op.get("denominator", None if cs.get("ard_denominator") else "column")
        if den == "frame":
            den = cs["denominator_frame"]
        ops.append(rr.Count(op["variables"], values=op.get("values"), denominator=den))
    return ops


def _py(name):
    cs = CASES[name]
    extra = {}
    if cs.get("ard_denominator"):
        extra = {"denominator": cs["denominator_frame"], "subject": cs.get("subject")}
    return rr.ard(cs["data"], by=cs["by"], operations=_operations(cs),
                  levels=cs.get("levels"), **extra).to_records()


def _r(name):
    return json.loads((GOLDEN / f"{name}.json").read_text())


def _key(r):
    return tuple(r[k] for k in KEY)


def _missing(v):
    return v is None or (isinstance(v, float) and math.isnan(v))


def test_golden_records_the_versions():
    for name in NAMES:
        g = _r(name)
        assert g["cards_version"] and g["r_version"].startswith("R version")


@pytest.mark.parametrize("name", NAMES)
def test_keys_and_row_count(name):
    py, r = _py(name), _r(name)["rows"]
    assert len(py) == len(r)
    assert sorted(map(_key, py), key=str) == sorted(map(_key, r), key=str)


@pytest.mark.parametrize("name", NAMES)
def test_missing_values(name):
    py = {_key(x): x["stat"] for x in _py(name)}
    for x in _r(name)["rows"]:
        assert _missing(py[_key(x)]) == _missing(x["stat"]), _key(x)


@pytest.mark.parametrize("name", NAMES)
def test_integers_exact(name):
    py = {_key(x): x["stat"] for x in _py(name)}
    for x in _r(name)["rows"]:
        if x["stat_name"] in INTEGER_STATS:
            assert py[_key(x)] == x["stat"], _key(x)


@pytest.mark.parametrize("name", NAMES)
def test_decimals_within_1e_12(name):
    py = {_key(x): x["stat"] for x in _py(name)}
    for x in _r(name)["rows"]:
        r = x["stat"]
        if x["stat_name"] in INTEGER_STATS or _missing(r):
            continue
        assert abs(py[_key(x)] - r) <= 1e-12 * max(1, abs(r)), (_key(x), py[_key(x)], r)


@pytest.mark.parametrize("name", NAMES)
def test_row_order(name):
    assert [_key(x) for x in _py(name)] == [_key(x) for x in _r(name)["rows"]]

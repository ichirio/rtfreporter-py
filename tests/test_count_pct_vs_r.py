"""fmt_count_pct rounding and width branches, compared with the R package.

The expected values are what R v0.9.0 returned for the same input
(``data-raw/xcheck/count_pct_r.R`` writes ``tests/xcheck_golden/count_pct.json``).
"""

import json
import math
import warnings
from pathlib import Path

import pytest

from rtfreporter import fmt_count_pct

GOLDEN = json.loads(
    (Path(__file__).parent / "xcheck_golden" / "count_pct.json").read_text(encoding="utf-8")
)


def _vals(xs):
    special = {"NaN": math.nan, "Inf": math.inf, "-Inf": -math.inf}
    return [None if v is None else special.get(v, v) if isinstance(v, str) else float(v)
            for v in xs]


@pytest.mark.parametrize(
    "case", GOLDEN["cases"],
    ids=lambda c: "-".join(str(v) for v in c["args"].values()),
)
def test_fmt_count_pct_matches_r(case):
    count, pct = _vals(GOLDEN["count"]), _vals(GOLDEN["pct"])
    if case["args"]["pct_unit"] == "fraction":
        keep = [i for i, p in enumerate(pct) if p is not None and p <= 100]
        assert len(keep) == GOLDEN["n_fraction"]
        count = [count[i] for i in keep]
        pct = [None if pct[i] is None else pct[i] / 100 for i in keep]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        assert fmt_count_pct(count, pct, **case["args"]) == case["out"]

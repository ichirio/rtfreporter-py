"""Statistic names, labels and the number routines (R-compatible)."""

from __future__ import annotations

import math
import numbers
import sys

#: The statistics of :class:`Summary`, in cards' order, with cards' labels.
SUMMARY_STATS = ("N", "mean", "sd", "median", "p25", "p75", "min", "max")
LABELS = {"N": "N", "mean": "Mean", "sd": "SD", "median": "Median", "p25": "Q1",
          "p75": "Q3", "min": "Min", "max": "Max"}
#: cards' `fmt_fun` for each statistic: the number of decimals.
DIGITS = {"N": 0, "mean": 1, "sd": 1, "median": 1, "p25": 1, "p75": 1, "min": 1, "max": 1}
#: The statistics of :class:`Count`, with cards' labels and `fmt_fun` digits
#: (cards formats ``p`` as a percent with one decimal; here ``p`` stays a fraction).
COUNT_STATS = (("n", "n", 0), ("N", "N", 0), ("p", "%", 1))
DENOMINATORS = ("column", "row", "cell")


def _quantile2(xs, p):
    """R ``quantile(xs, p, type = 2)`` for sorted ``xs``."""
    n = len(xs)
    nppm = n * p
    j = math.floor(nppm + 4 * sys.float_info.epsilon)
    h = 1.0 if nppm > j else 0.5
    pad = [xs[0], xs[0], *xs, xs[-1], xs[-1]]
    lo, hi = pad[j + 1], pad[j + 2]
    if h == 1.0:
        return hi
    if lo == hi:
        return lo
    return (1 - h) * lo + h * hi


def stats(vals, names) -> dict:
    n = len(vals)
    xs = sorted(vals)
    out = {}
    for s in names:
        if s == "N":
            out[s] = n
        elif n == 0:
            out[s] = None
        elif s == "mean":
            out[s] = math.fsum(xs) / n
        elif s == "sd":
            if n < 2:
                out[s] = None
            else:
                m = math.fsum(xs) / n
                out[s] = math.sqrt(math.fsum((x - m) ** 2 for x in xs) / (n - 1))
        elif s == "median":
            out[s] = xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2
        elif s == "p25":
            out[s] = _quantile2(xs, 0.25)
        elif s == "p75":
            out[s] = _quantile2(xs, 0.75)
        elif s == "min":
            out[s] = xs[0]
        elif s == "max":
            out[s] = xs[-1]
    return out


def is_missing(v) -> bool:
    return v is None or (isinstance(v, float) and math.isnan(v))


def sort_key(v):
    return (0, v) if isinstance(v, numbers.Real) and not isinstance(v, bool) else (1, str(v))

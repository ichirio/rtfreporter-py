"""Build an analysis results data set (ARD) from a data frame.

``ard()`` takes a data frame and an ordered list of typed operations and
returns an :class:`Ard`: rows in the shape R rtfreporter's plan engine reads
(the columns and ``stat_name`` values of the R ``cards`` package), computed in
pure Python.  This release has one operation, :func:`summary`; counts,
confidence intervals and hierarchies are added as further operation types.

The functions and arguments are this package's own; the data vocabulary
(column names, ``context``, ``stat_name``, the ``..ard_total_n..`` marker) is
cards', because the R engine reads those names.  Values follow R: quartiles by
``quantile(type = 2)``, ``sd`` with ``n - 1`` (missing below two values),
missing values left out and ``N`` the count of the rest.
"""

from __future__ import annotations

import math
import sys

from ._inputs import Read, read_input

#: The ID columns, in the order they are placed first.
ID_COLUMNS = ("output_id", "analysis_id", "population_id")
_VALUE_COLUMNS = ("variable", "variable_level", "context", "stat_name", "stat_label",
                  "stat", "fmt_fun", "warning", "error")
TOTAL_N = "..ard_total_n.."

#: The statistics of :func:`summary`, in cards' order, with cards' labels.
SUMMARY_STATS = ("N", "mean", "sd", "median", "p25", "p75", "min", "max")
_LABELS = {"N": "N", "mean": "Mean", "sd": "SD", "median": "Median", "p25": "Q1",
           "p75": "Q3", "min": "Min", "max": "Max"}
#: cards' `fmt_fun` for each statistic: the number of decimals.
_DIGITS = {"N": 0, "mean": 1, "sd": 1, "median": 1, "p25": 1, "p75": 1, "min": 1, "max": 1}


# ---------------------------------------------------------------- container

class Ard:
    """An ARD: ``columns`` and ``rows`` (tuples, one per result).

    Backend-neutral.  ``to_records()`` gives a list of dicts, ``to_dict()`` a
    dict of columns, ``to_pandas()`` a DataFrame (pandas needed only then).  An
    ``Ard`` is also accepted wherever a table input is (``rtftable()``,
    ``as_rtftables()``).
    """

    __slots__ = ("columns", "rows")

    def __init__(self, columns, rows):
        self.columns = tuple(columns)
        self.rows = [tuple(r) for r in rows]
        for r in self.rows:
            if len(r) != len(self.columns):
                raise ValueError("Every ARD row needs one value per column.")

    def __len__(self):
        return len(self.rows)

    def __iter__(self):
        return iter(self.to_records())

    def __repr__(self):
        return f"Ard({len(self.rows)} rows x {len(self.columns)} columns: {list(self.columns)})"

    def to_records(self) -> list[dict]:
        return [dict(zip(self.columns, r, strict=True)) for r in self.rows]

    def to_dict(self) -> dict[str, list]:
        return {c: [r[i] for r in self.rows] for i, c in enumerate(self.columns)}

    def to_pandas(self):
        import pandas as pd  # optional dependency

        return pd.DataFrame(self.to_dict(), columns=list(self.columns))

    def _as_read(self) -> Read:
        return Read(list(self.columns), [list(r) for r in self.rows])


# ---------------------------------------------------------------- operations

class Summary:
    """The summary operation: continuous statistics of one or more variables.

    ``Summary("AGE")`` or ``Summary(["AGE", "HEIGHT"], stats=["N", "mean"])``.
    ``variables`` is a column name or a list of names; ``stats`` selects (and
    orders) the statistics from ``N, mean, sd, median, p25, p75, min, max``,
    default all eight.
    """

    __slots__ = ("variables", "stats")

    def __init__(self, variables, stats=None):
        vs = _names(variables, "`variables`")
        if stats is None:
            st = SUMMARY_STATS
        else:
            st = tuple([stats] if isinstance(stats, str) else stats)
            bad = [s for s in st if s not in SUMMARY_STATS]
            if bad or not st:
                raise ValueError(f"`stats` must be from {list(SUMMARY_STATS)}; got {list(st)}.")
        object.__setattr__(self, "variables", vs)
        object.__setattr__(self, "stats", st)

    def __setattr__(self, name, value):
        raise AttributeError("A Summary operation cannot be changed; make a new one.")

    def __eq__(self, other):
        return (isinstance(other, Summary)
                and (self.variables, self.stats) == (other.variables, other.stats))

    def __hash__(self):
        return hash((Summary, self.variables, self.stats))

    def __repr__(self):
        return f"Summary(variables={list(self.variables)!r}, stats={list(self.stats)!r})"


def _names(x, what) -> tuple:
    if isinstance(x, str):
        return (x,)
    if isinstance(x, (list, tuple)) and x and all(isinstance(v, str) for v in x):
        return tuple(x)
    raise TypeError(f"{what} must be a column name or a non-empty list of names.")


# ------------------------------------------------------------------ numbers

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


def _stats(vals, names) -> dict:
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


def _is_missing(v) -> bool:
    return v is None or (isinstance(v, float) and math.isnan(v))


def _sort_key(v):
    return (0, v) if isinstance(v, (int, float)) and not isinstance(v, bool) else (1, str(v))


# --------------------------------------------------------------------- ard()

def ard(data, *, by=None, operations, levels=None, output_id=None, analysis_id=None,
        population_id=None) -> Ard:
    """Build an :class:`Ard` from ``data``.

    Args:
        data: a pandas or polars DataFrame, a dict of columns, or a list of row
            dicts (what the table entry points read).
        by: the grouping column (one, as a name or a one-item list).
        operations: an ordered list of operations, e.g.
            ``[summary("AGE"), summary(["BMI"], stats=["N", "mean"])]``.  Rows come out
            in this order, then the header-N rows.
        levels: ``{column: [level, ...]}``, the level order of a column and the
            levels with no rows (reported with ``N = 0``).  Without it the order
            of a pandas Categorical / polars Enum is kept, else the sorted
            observed values.  A value outside a given ``levels`` is an error.
        output_id, analysis_id, population_id: optional ID columns, placed first
            and only when given.

    Header N rows are always added, in the shape R reads: the ``by``
    variable's own ``n`` / ``N`` / ``p`` per level (``context = "tabulate"``)
    and ``..ard_total_n..`` (``context = "total_n"``, the rows kept).  Rows with a missing
    ``by`` value are left out of the groups, as cards does.
    """
    ops = list(operations) if isinstance(operations, (list, tuple)) else [operations]
    if not ops or not all(isinstance(o, Summary) for o in ops):
        raise TypeError("`operations` must be a non-empty list of operations, such as Summary('AGE').")
    by_cols = () if by is None else _names(by, "`by`")
    if len(by_cols) > 1:
        raise ValueError("Only one `by` column is supported for now (the header N of "
                         "several columns is not defined yet).")
    rd = read_input(data)
    pos = {c: i for i, c in enumerate(rd.column_names)}
    need = list(by_cols) + [v for o in ops for v in o.variables]
    for c in need:
        if c not in pos:
            raise ValueError(f"Column `{c}` is not in `data` (columns: {rd.column_names}).")
    levels = dict(levels or {})
    for c in levels:
        if c not in pos:
            raise ValueError(f"`levels` names column `{c}`, which is not in `data`.")

    # the groups: the rows with a non-missing `by`, and the level order
    rows = rd.rows
    if by_cols:
        b = pos[by_cols[0]]
        kept = [r for r in rows if not _is_missing(r[b])]
        observed = []
        seen = set()
        for r in kept:
            if r[b] not in seen:
                seen.add(r[b])
                observed.append(r[b])
        declared = levels.get(by_cols[0], rd.levels.get(by_cols[0]))
        if declared is not None:
            declared = list(declared)
            if by_cols[0] in levels:
                extra = [v for v in observed if v not in declared]
                if extra:
                    raise ValueError(f"`data` has values of `{by_cols[0]}` outside `levels`: "
                                     f"{extra}.  Add them to `levels` or remove those rows.")
            glevels = declared + [v for v in observed if v not in declared]
        else:
            glevels = sorted(observed, key=_sort_key)
        groups = [(lv, [r for r in kept if r[b] == lv]) for lv in glevels]
    else:
        groups = [(None, rows)]

    out = []

    def add(g, g_lv, variable, vlevel, context, name, label, value, digits):
        out.append((g, g_lv, variable, vlevel, context, name, label, value, digits, None, None))

    gname = by_cols[0] if by_cols else None
    for op in ops:
        # cards' order within one operation: group outer, variable inner
        for lv, grows in groups:
            for var in op.variables:
                j = pos[var]
                vals = []
                for r in grows:
                    v = r[j]
                    if _is_missing(v):
                        continue
                    if isinstance(v, bool) or not isinstance(v, (int, float)):
                        raise TypeError(f"`Summary` needs numbers; `{var}` has {v!r}.")
                    vals.append(v)
                res = _stats(vals, op.stats)
                for s in op.stats:
                    add(gname, lv, var, None, "summary", s, _LABELS[s], res[s], _DIGITS[s])
    # header N: the by variable's own counts, then the study total
    if by_cols:
        total = sum(len(g) for _, g in groups)
        for lv, grows in groups:
            n = len(grows)
            add(None, None, gname, lv, "tabulate", "n", "n", n, 0)
            add(None, None, gname, lv, "tabulate", "N", "N", total, 0)
            add(None, None, gname, lv, "tabulate", "p", "%", n / total if total else None, None)
    # cards counts the rows kept after the missing `by` values are removed
    add(None, None, TOTAL_N, None, "total_n", "N", "N",
        sum(len(g) for _, g in groups) if by_cols else len(rows), 0)

    ids = [(k, v) for k, v in zip(ID_COLUMNS, (output_id, analysis_id, population_id),
                                  strict=True) if v is not None]
    cols = [k for k, _ in ids]
    if by_cols:
        cols += ["group1", "group1_level"]
    cols += list(_VALUE_COLUMNS)
    final = []
    for g, g_lv, var, vlevel, ctx, name, label, value, digits, warn, err in out:
        row = [v for _, v in ids]
        if by_cols:
            row += [g, g_lv]
        row += [var, vlevel, ctx, name, label, value, digits, warn, err]
        final.append(row)
    return Ard(cols, final)

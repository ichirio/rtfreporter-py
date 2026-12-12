"""Build an analysis results data set (ARD) from a data frame.

``ard()`` takes a data frame and an ordered list of typed operations and
returns an :class:`Ard`: rows in the shape R rtfreporter's plan engine reads
(the columns and ``stat_name`` values of the R ``cards`` package), computed in
pure Python.  The operations are :class:`Summary` (continuous statistics) and
:class:`Count` (counts and percents of categories); confidence intervals and
hierarchies are added as further operation types.

The functions and arguments are this package's own; the data vocabulary
(column names, ``context``, ``stat_name``, the ``..ard_total_n..`` marker) is
cards', because the R engine reads those names.  Values follow R: quartiles by
``quantile(type = 2)``, ``sd`` with ``n - 1`` (missing below two values),
missing values left out and ``N`` the count of the rest; counts as
``cards::ard_tabulate`` (``N`` is the denominator, ``p`` a fraction).
"""

from __future__ import annotations

import math
import sys
from types import MappingProxyType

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
#: The statistics of :class:`Count`, with cards' labels and `fmt_fun` digits
#: (cards formats ``p`` as a percent with one decimal; here ``p`` stays a fraction).
_COUNT_STATS = (("n", "n", 0), ("N", "N", 0), ("p", "%", 1))
_DENOMINATORS = ("column", "row", "cell")


# ---------------------------------------------------------------- container

class Ard:
    """An ARD: ``columns`` and ``rows`` (tuples, one per result).

    Backend-neutral.  ``to_records()`` gives a list of dicts, ``to_dict()`` a
    dict of columns, ``to_pandas()`` a DataFrame (pandas needed only then).  An
    ``Ard`` is also accepted wherever a table input is (``rtftable()``,
    ``as_rtftables()``).

    ``levels`` is the level definitions, like an R attribute: a read-only mapping
    ``{column_name: (level, ...)}`` from each counted variable and each ``by``
    variable to all its levels in order, unobserved ones included.  A ``Summary``
    variable has no levels and is not a key.  The cells of ``rows`` stay plain
    values.  The mapping is plain (str to tuple), so it converts to JSON as is.
    """

    __slots__ = ("columns", "rows", "_levels")

    def __init__(self, columns, rows, levels=None):
        self._levels = {str(k): tuple(v) for k, v in dict(levels or {}).items()}
        self.columns = tuple(columns)
        self.rows = [tuple(r) for r in rows]
        for r in self.rows:
            if len(r) != len(self.columns):
                raise ValueError("Every ARD row needs one value per column.")

    @property
    def levels(self):
        """The level definitions: a read-only ``{column_name: tuple(levels)}``."""
        return MappingProxyType(self._levels)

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

        df = pd.DataFrame(self.to_dict(), columns=list(self.columns))
        if self._levels:
            df.attrs["ard_levels"] = {k: list(v) for k, v in self._levels.items()}
        return df

    def _as_read(self) -> Read:
        return Read(list(self.columns), [list(r) for r in self.rows])


def _merge_levels(a, b) -> dict:
    """Union two level-definition mappings (for ``ard_bind()``).

    A variable in only one side is kept.  A variable in both must have the
    identical levels in the identical order; a different order, or a subset in
    the same order, is a ``ValueError`` naming the variable and both orders.
    """
    out = {k: tuple(v) for k, v in dict(a).items()}
    for k, v in dict(b).items():
        v = tuple(v)
        if k in out and out[k] != v:
            raise ValueError(f"The level definitions of `{k}` differ: {list(out[k])} "
                             f"and {list(v)}.  Give `{k}` the same levels in the same order.")
        out[k] = v
    return out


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


class Count:
    """The count operation: counts and percents of categorical variables.

    ``Count("SEX")``, ``Count(["SEX", "RACE"])`` or
    ``Count("AESER", values={"AESER": "Y"})``.  Each level of a variable gives
    three rows, ``n`` (the count), ``N`` (the denominator) and ``p`` (``n / N``,
    a fraction in 0 to 1), as ``cards::ard_tabulate`` does.

    Args:
        variables: a column name or a list of names.
        values: ``None`` (every level) or ``{variable: value}`` /
            ``{variable: [value, ...]}``, the levels to output (like
            ``cards::ard_tabulate_value``).  Variables not in it give every
            level.  ``N`` and ``p`` still use all the rows of the group.  A value
            that is not a level of the variable is an error.
        denominator: what ``N`` counts.  ``"column"`` (default): the rows of the
            group with a non-missing value.  ``"row"``: the rows of the level
            over all groups.  ``"cell"``: all rows with a non-missing value.  Or
            a data frame (the analysis population): the rows of the group in it.

    A missing value is not a level and is not in ``N``.  A declared level with no
    rows (see ``levels=`` of :func:`ard`, or a pandas Categorical) has ``n = 0``.
    A ``bool`` column always has the levels ``False`` and ``True``.  When ``N``
    is 0, ``p`` is missing.
    """

    __slots__ = ("variables", "values", "denominator")

    def __init__(self, variables, *, values=None, denominator="column"):
        vs = _names(variables, "`variables`")
        sel = ()
        if values is not None:
            if not isinstance(values, dict) or not values:
                raise TypeError("`values` must be a dict of variable -> value or list of values.")
            extra = [k for k in values if k not in vs]
            if extra:
                raise ValueError(f"`values` names {extra}, which are not in `variables` {list(vs)}.")
            items = []
            for k, v in values.items():
                lst = tuple(v) if isinstance(v, (list, tuple)) else (v,)
                if not lst or any(_is_missing(x) for x in lst):
                    raise ValueError(f"`values` for `{k}` must be one or more non-missing values.")
                if len(set(lst)) != len(lst):
                    raise ValueError(f"`values` for `{k}` repeats a value: {list(lst)}.")
                items.append((k, lst))
            sel = tuple(items)
        if not (isinstance(denominator, str) and denominator in _DENOMINATORS):
            if isinstance(denominator, str) or denominator is None:
                raise ValueError(f"`denominator` must be one of {list(_DENOMINATORS)} or a data "
                                 f"frame; got {denominator!r}.")
        object.__setattr__(self, "variables", vs)
        object.__setattr__(self, "values", sel)
        object.__setattr__(self, "denominator", denominator)

    def __setattr__(self, name, value):
        raise AttributeError("A Count operation cannot be changed; make a new one.")

    def __eq__(self, other):
        return (isinstance(other, Count) and self.variables == other.variables
                and self.values == other.values
                and (self.denominator == other.denominator
                     if isinstance(self.denominator, str) else self.denominator is other.denominator))

    def __hash__(self):
        den = self.denominator if isinstance(self.denominator, str) else id(self.denominator)
        return hash((Count, self.variables, self.values, den))

    def __repr__(self):
        den = self.denominator if isinstance(self.denominator, str) else "<data frame>"
        sel = {k: list(v) for k, v in self.values}
        return f"Count(variables={list(self.variables)!r}, values={sel or None!r}, denominator={den!r})"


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


def _domain(rd, rows, var, j, declared):
    """The levels of a counted variable: ``levels=``, the Categorical / Enum
    order, ``False`` and ``True`` for a bool column, else the observed values
    sorted.  A missing value is never a level.  ``rows`` are the rows after those
    with a missing ``by`` are left out (cards' ``ard_stack()`` does that first)."""
    seen = []
    have = set()
    for r in rows:
        v = r[j]
        if not _is_missing(v) and v not in have:
            have.add(v)
            seen.append(v)
    if var in declared:
        dom = list(declared[var])
        extra = [v for v in seen if v not in dom]
        if extra:
            raise ValueError(f"`data` has values of `{var}` outside `levels`: {extra}.  "
                             f"Add them to `levels` or remove those rows.")
        return dom
    if var in rd.levels:
        dom = list(rd.levels[var])
        return dom + [v for v in seen if v not in dom]
    if seen and all(isinstance(v, bool) for v in seen):
        return [False, True]
    return sorted(seen, key=_sort_key)


def _selected(op, var, dom):
    """The levels of ``var`` that ``op`` outputs, in output order."""
    chosen = dict(op.values).get(var)
    if chosen is None:
        return dom
    sel = []
    for want in chosen:
        hit = [d for d in dom if d == want]
        if not hit:
            raise ValueError(f"`Count` value {want!r} is not a level of `{var}` (levels: {dom}).")
        sel.append(hit[0])
    return sel


def _count_rows(op, col, sel, grows, groups, frame_n):
    """The (level, stat name, label, value, digits) rows of one variable in one group."""
    mine = [r[col] for r in grows if not _is_missing(r[col])]
    out = []
    for level in sel:
        n = sum(1 for v in mine if v == level)
        if frame_n is not None:
            big = frame_n
        elif op.denominator == "row":
            big = sum(1 for _, g in groups for r in g
                      if not _is_missing(r[col]) and r[col] == level)
        elif op.denominator == "cell":
            big = sum(1 for _, g in groups for r in g if not _is_missing(r[col]))
        else:
            big = len(mine)
        values = {"n": n, "N": big, "p": n / big if big else None}
        for name, label, digits in _COUNT_STATS:
            out.append((level, name, label, values[name], digits))
    return out


# --------------------------------------------------------------------- ard()

def ard(data, *, by=None, operations, levels=None, output_id=None, analysis_id=None,
        population_id=None) -> Ard:
    """Build an :class:`Ard` from ``data``.

    Args:
        data: a pandas or polars DataFrame, a dict of columns, or a list of row
            dicts (what the table entry points read).
        by: the grouping column (one, as a name or a one-item list).
        operations: an ordered list of operations, e.g.
            ``[Summary("AGE"), Count("SEX"), Summary(["BMI"], stats=["N", "mean"])]``.
            Rows come out in this order, then the header-N rows.
        levels: ``{column: [level, ...]}``, the level order of a column and the
            levels with no rows (``N = 0`` for a ``by`` level, ``n = 0`` for a
            counted variable).  Without it the order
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
    if not ops or not all(isinstance(o, (Summary, Count)) for o in ops):
        raise TypeError("`operations` must be a non-empty list of operations, such as "
                        "Summary('AGE') or Count('SEX').")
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

    deflevels = {}
    if by_cols:
        deflevels[by_cols[0]] = tuple(lv for lv, _ in groups)
    used = [r for r in rows if not _is_missing(r[pos[by_cols[0]]])] if by_cols else rows
    # counts: the levels to output per variable, and the denominator frame's group sizes
    cplan = {}
    for k, op in enumerate(ops):
        if not isinstance(op, Count):
            continue
        for var in op.variables:
            dom = _domain(rd, used, var, pos[var], levels)
            deflevels.setdefault(var, tuple(dom))
            cplan[(k, var)] = (pos[var], _selected(op, var, dom))
        if not isinstance(op.denominator, str):
            den = read_input(op.denominator)
            if by_cols:
                if by_cols[0] not in den.column_names:
                    raise ValueError(f"The `denominator` frame has no column `{by_cols[0]}` "
                                     f"(columns: {den.column_names}).")
                dj = den.column_names.index(by_cols[0])
                cplan[(k, None)] = {lv: sum(1 for r in den.rows
                                            if not _is_missing(r[dj]) and r[dj] == lv)
                                    for lv, _ in groups}
            else:
                cplan[(k, None)] = {None: len(den.rows)}

    out = []

    def add(g, g_lv, variable, vlevel, context, name, label, value, digits):
        out.append((g, g_lv, variable, vlevel, context, name, label, value, digits, None, None))

    gname = by_cols[0] if by_cols else None
    for k, op in enumerate(ops):
        # cards' order within one operation: group outer, variable inner
        for lv, grows in groups:
            for var in op.variables:
                if isinstance(op, Count):
                    col, sel = cplan[(k, var)]
                    ctx = "tabulate_value" if var in dict(op.values) else "tabulate"
                    fn = cplan[(k, None)][lv] if (k, None) in cplan else None
                    for level, name, label, value, digits in _count_rows(
                            op, col, sel, grows, groups, fn):
                        add(gname, lv, var, level, ctx, name, label, value, digits)
                    continue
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
            add(None, None, gname, lv, "tabulate", "p", "%", n / total if total else None, 1)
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
    return Ard(cols, final, levels=deflevels)

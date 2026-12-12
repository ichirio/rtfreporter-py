"""``ard()``: build an :class:`Ard` from a data frame and operations."""

from __future__ import annotations

from ._core import Ard
from ._ops import Count, Summary, _names
from ._reader import Frame, read_frame
from ._schema import ID_COLUMNS, TOTAL_N, VALUE_COLUMNS
from ._stats import COUNT_STATS, DIGITS, LABELS, is_missing, sort_key, stats


def _domain(rd: Frame, rows, var, j, declared):
    """The levels of a counted variable: ``levels=``, the Categorical / Enum
    order, ``False`` and ``True`` for a bool column, else the observed values
    sorted.  A missing value is never a level.  ``rows`` are the rows after those
    with a missing ``by`` are left out (cards' ``ard_stack()`` does that first)."""
    seen = []
    have = set()
    for r in rows:
        v = r[j]
        if not is_missing(v) and v not in have:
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
    return sorted(seen, key=sort_key)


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
    mine = [r[col] for r in grows if not is_missing(r[col])]
    out = []
    for level in sel:
        n = sum(1 for v in mine if v == level)
        if frame_n is not None:
            big = frame_n
        elif op.denominator == "row":
            big = sum(1 for _, g in groups for r in g
                      if not is_missing(r[col]) and r[col] == level)
        elif op.denominator == "cell":
            big = sum(1 for _, g in groups for r in g if not is_missing(r[col]))
        else:
            big = len(mine)
        values = {"n": n, "N": big, "p": n / big if big else None}
        for name, label, digits in COUNT_STATS:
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
    rd = read_frame(data)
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
        kept = [r for r in rows if not is_missing(r[b])]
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
            glevels = sorted(observed, key=sort_key)
        groups = [(lv, [r for r in kept if r[b] == lv]) for lv in glevels]
    else:
        groups = [(None, rows)]

    deflevels = {}
    if by_cols:
        deflevels[by_cols[0]] = tuple(lv for lv, _ in groups)
    used = [r for r in rows if not is_missing(r[pos[by_cols[0]]])] if by_cols else rows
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
            den = read_frame(op.denominator)
            if by_cols:
                if by_cols[0] not in den.column_names:
                    raise ValueError(f"The `denominator` frame has no column `{by_cols[0]}` "
                                     f"(columns: {den.column_names}).")
                dj = den.column_names.index(by_cols[0])
                cplan[(k, None)] = {lv: sum(1 for r in den.rows
                                            if not is_missing(r[dj]) and r[dj] == lv)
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
                    if is_missing(v):
                        continue
                    if isinstance(v, bool) or not isinstance(v, (int, float)):
                        raise TypeError(f"`Summary` needs numbers; `{var}` has {v!r}.")
                    vals.append(v)
                res = stats(vals, op.stats)
                for s in op.stats:
                    add(gname, lv, var, None, "summary", s, LABELS[s], res[s], DIGITS[s])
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
    cols += list(VALUE_COLUMNS)
    final = []
    for g, g_lv, var, vlevel, ctx, name, label, value, digits, warn, err in out:
        row = [v for _, v in ids]
        if by_cols:
            row += [g, g_lv]
        row += [var, vlevel, ctx, name, label, value, digits, warn, err]
        final.append(row)
    return Ard(cols, final, levels=deflevels)

"""Clinical indented-stub construction (the R ``stub_cols()`` verb).

Ported from ``R/stub.R``.  Merges a hierarchy of columns (parent-first,
leaf-last) into a single indented "stub" column: each parent level emits its own
un-indented label row when its value changes, and every data row becomes an
indented leaf under it.  A *group-summary* row (an empty or parent-repeating
leaf) folds its statistics onto the group's label row instead of an indented
leaf row.  Non-breaking spaces are used for the indent so viewers preserve it.
"""

from __future__ import annotations

import numbers
from dataclasses import dataclass

from ._rtext import match_arg
from .pagination import Frame

_NBSP = " "


def _resolve_group_summary(group_summary) -> set[str]:
    """Resolve the ``group_summary`` argument to a set of active modes (R
    ``.resolve_group_summary()``): ``""`` or another type stops, as in R."""
    if group_summary is None:
        return set()
    head = ('`group_summary` must be a subset of c("empty", "parent") '
            '(or "all" / "none" / None); got: ')
    vals = [group_summary] if isinstance(group_summary, str) else group_summary
    # R .check_token_vector(): another type, or a None / "" token, is an error
    if not isinstance(vals, (list, tuple)) or not all(isinstance(v, str) for v in vals):
        if isinstance(vals, (list, tuple)) and all(v is None or isinstance(v, str)
                                                    for v in vals):
            got = ", ".join("None" if v is None else f'"{v}"' for v in vals)
        else:
            got = "a " + ("logical" if isinstance(vals, bool) else
                          "numeric" if isinstance(vals, numbers.Real) else
                          "list" if isinstance(vals, (list, tuple)) else
                          type(vals).__name__)
        raise ValueError(head + got)
    if not all(vals):
        raise ValueError(head + ", ".join(f'"{v}"' for v in vals))
    if not vals or list(vals) == ["none"]:
        return set()
    if list(vals) == ["all"]:
        return {"empty", "parent"}
    bad = [v for v in dict.fromkeys(vals) if v not in ("empty", "parent")]
    if bad:
        raise ValueError(head + ", ".join(bad))
    return set(vals)


def stub_cols(
    data,
    vars,
    label: str | None = None,
    indent: int = 4,
    group_summary=("empty", "parent"),
    layout: str = "merged",
    label_span: bool = False,
) -> Frame:
    """Merge hierarchy columns into one indented clinical stub column.

    Args:
        data: A ``(column_names, rows)`` pair, dict of columns, list of row
            dicts, or a pandas/polars DataFrame.
        vars: The hierarchy columns to merge, **parent first, leaf last**, as
            0-based indices and/or names.  One column is the stub as it is,
            named ``label`` (and moved first under ``layout="merged"``).
        label: Name for the merged stub column.  ``None`` (default) joins the
            merged column names with ``" / "``.
        indent: Non-breaking spaces prepended per nesting level (default 4).
        group_summary: Which leaf values mark a row as its group's summary
            (folded onto the label row): a subset of ``("empty", "parent")`` --
            ``"empty"`` for an empty leaf, ``"parent"`` for a leaf equal to its
            deepest non-empty parent.  Also accepts ``"all"`` / ``"none"`` /
            ``None``.
        layout: ``"merged"`` (default) replaces the hierarchy columns with one
            indented stub column; ``"columns"`` keeps them where they were --
            a group value moves onto its own row, blank on its member rows,
            whose leaf is indented in the leaf column.
        label_span: Render each group label row as one cell spanning the table
            (``layout="merged"`` only).  A group-summary row folded onto a
            label row is never spanned: it carries statistics.

    Returns:
        A :class:`~rtfreporter.pagination.Frame`: under ``"merged"`` the stub
        column first, then every non-``vars`` column of ``data`` in order;
        under ``"columns"`` every column in its place.  Label rows hold
        ``None`` in the other columns.  ``stub_src`` gives each row's source
        row (``None`` for an inserted label row) and ``label_rows`` the rows
        to span, which :func:`~rtfreporter.rtftable` reads.
    """
    from .adapters import _resolve_indices
    from .table import _coerce_data

    layout = match_arg(layout, ("merged", "columns"), "layout")
    if not isinstance(label_span, bool):
        raise ValueError("`label_span` must be True or False.")
    if layout == "columns":
        if label_span:
            raise ValueError('`label_span` applies to layout = "merged" only; with '
                             'layout = "columns" the group value stays in its own column.')
        if label is not None:
            raise ValueError('`label` names the merged stub column, which '
                             'layout = "columns" does not create.')

    names, rows = _coerce_data(data)
    idx = _resolve_indices(vars, names, "vars")
    if len(set(idx)) != len(idx):
        raise ValueError("`vars` must name distinct columns.")
    if not idx:
        raise ValueError("`vars` names no column.")
    if label is not None and not isinstance(label, str):
        raise ValueError("`label` must be None or a single string.")
    from ._rtext import _is_whole

    if not _is_whole(indent) or indent < 0:
        raise ValueError("`indent` must be a single non-negative integer.")
    indent = int(indent)

    modes = _resolve_group_summary(group_summary)
    # one column: nothing to fold; it is the stub as it is, first and named
    # `label` (merged), every row its own (R)
    if len(idx) == 1:
        src1 = list(range(len(rows)))
        if layout == "columns":
            return Frame(column_names=list(names), rows=[list(r) for r in rows], stub_src=src1)
        from .adapters import _frame_labels
        from .catx import _as_text

        j0 = idx[0]
        if label is None:
            label = _frame_labels(data, list(names))[j0]
        keep1 = [j for j in range(len(names)) if j != j0]
        return Frame(column_names=[label] + [names[j] for j in keep1],
                     rows=[[_as_text(r[j0])] + [r[j] for j in keep1] for r in rows],
                     stub_src=src1)
    empty_mode = "empty" in modes
    parent_mode = "parent" in modes

    leaf_i = idx[-1]
    par_i = idx[:-1]
    n_par = len(par_i)
    pad = _NBSP * indent

    def as_chr(v) -> str:
        from .catx import _as_text

        return _as_text(v)

    parents = [[as_chr(r[j]) for r in rows] for j in par_i]
    leafv = [as_chr(r[leaf_i]) for r in rows]

    stub: list[str] = []
    src: list[int | None] = []
    lvl_of: list[int | None] = []   # the parent level of a label row, None for a leaf
    prev: list[str] | None = None
    label_pos: list[int | None] = [None] * n_par

    for i in range(len(rows)):
        cur = [parents[lvl][i] for lvl in range(n_par)]
        if prev is None:
            restart: int | None = 0
        else:
            changed = [lvl for lvl in range(n_par) if cur[lvl] != prev[lvl]]
            restart = changed[0] if changed else None
        if restart is not None:
            for lvl in range(restart, n_par):
                if not cur[lvl]:
                    label_pos[lvl] = None
                    continue
                depth_l = sum(1 for v in cur[:lvl] if v)
                stub.append(pad * depth_l + cur[lvl])
                src.append(None)
                lvl_of.append(lvl)
                label_pos[lvl] = len(stub) - 1

        nz = [lvl for lvl in range(n_par) if cur[lvl]]
        d_idx = nz[-1] if nz else None

        is_summary = d_idx is not None and (
            (empty_mode and not leafv[i])
            or (parent_mode and leafv[i] and leafv[i] == cur[d_idx])
        )

        if is_summary and label_pos[d_idx] is not None and src[label_pos[d_idx]] is None:
            src[label_pos[d_idx]] = i
        else:
            depth = sum(1 for v in cur if v)
            stub.append(pad * depth + leafv[i])
            src.append(i)
            lvl_of.append(None)
        prev = cur

    keep = [j for j in range(len(names)) if j not in idx]
    out_rows: list[list] = []
    if layout == "columns":
        # Keep the hierarchy columns: a label row carries its own value in its
        # own column and nothing else; a leaf row blanks every parent and holds
        # the indented leaf.
        out_names = list(names)
        for k, s in enumerate(src):
            row = [None] * len(names) if s is None else list(rows[s])
            for j in idx:
                row[j] = None
            target = idx[-1] if lvl_of[k] is None else idx[lvl_of[k]]
            row[target] = stub[k]
            out_rows.append(row)
    else:
        if label is None:
            # a column's label (pandas df.attrs["labels"]) names it, as in R
            from .adapters import _frame_labels

            shown = _frame_labels(data, list(names))
            label = " / ".join(str(shown[j]) for j in idx)
        out_names = [label] + [names[j] for j in keep]
        for k, s in enumerate(src):
            rest = [None] * len(keep) if s is None else [rows[s][j] for j in keep]
            out_rows.append([stub[k]] + rest)

    label_rows = [k for k, s in enumerate(src) if s is None] if label_span else None
    return Frame(column_names=out_names, rows=out_rows, stub_src=src,
                 label_rows=label_rows or None)


@dataclass(frozen=True)
class StubSpec:
    """Every stub setting in one object, built by :func:`stub_spec`."""

    vars: object
    label: str | None = None
    indent: int = 4
    group_summary: object = ("empty", "parent")
    layout: str = "merged"
    label_span: bool = False

    def __repr__(self) -> str:
        # R print.rtf_stub_spec(), line for line
        vs = [self.vars] if isinstance(self.vars, (str, int)) else list(self.vars)
        out = ["<rtf_stub_spec>",
               "  vars       : " + ", ".join(str(v) for v in vs) + " ",
               f"  layout     : {self.layout} ",
               f"  indent     : {self.indent} "]
        if self.label is not None:
            out.append(f"  label      : {self.label} ")
        if self.label_span:
            out.append("  label_span : TRUE")
        return "\n".join(out)


def stub_spec(vars, label: str | None = None, indent: int = 4,
              group_summary=("empty", "parent"), layout: str = "merged",
              label_span: bool = False) -> StubSpec:
    """Every stub setting in one object, for ``as_rtftables(stub=)`` (R
    ``stub_spec()``, #314).

    The arguments are :func:`stub_cols`'s.  A bare list of columns
    (``stub=["SOC", "PT"]``) is the common case and needs no spec.
    """
    if vars is None:
        raise ValueError("`vars` is required: the hierarchy columns, parent first.")
    layout = match_arg(layout, ("merged", "columns"), "layout")
    return StubSpec(vars=vars, label=label, indent=indent, group_summary=group_summary,
                    layout=layout, label_span=label_span)

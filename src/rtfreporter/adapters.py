"""Input adapters and pagination: ``as_rtftable`` / ``as_rtftables``.

Ported (Pythonically, MVP scope) from ``R/as_rtftable.R``, ``R/as_rtftables.R``
and ``R/paginate.R``.  Turns a pandas DataFrame (core), a polars DataFrame, a
``great_tables`` GT object, or a plain dict/records into one or more
:class:`~rtfreporter.table.RtfTable` page objects, applying:

* spanning column headers reconstructed from delimited column names,
* an indented clinical *stub* built from hierarchy columns,
* row sorting, dropped carrier columns, repeat-value collapsing,
* pagination (by rows, by group, or one page per value) with ``(Cont.)``
  continuation markers, and blank separator rows between groups.
"""

from __future__ import annotations

import contextvars
import functools
import numbers
from dataclasses import dataclass, replace
from typing import Any

from . import gt_adapter
from ._inputs import MULTI_SEP, check_index, read_input
from ._rtext import (
    _is_whole,
    as_list,
    check_col_ref,
    check_flag,
    is_logical,
    is_na,
    is_vector,
    match_arg,
    r_as_character,
)
from ._run_tokens import _merge_page_values
from .blank_rows import _by_change
from .borders import TableBorder
from .table import HeaderRow, RtfTable, SpanCell, rtftable

_DEFAULT_HEADER_SEPS = ("____", "___tlang_delim___")


#: Writable width of the factory page (landscape Letter, 0.75in margins).
_DEFAULT_WRITABLE_TWIPS = (11 - 2 * 0.75) * 1440


# ============================================================================
#  Input coercion
# ============================================================================


@dataclass
class _Coerced:
    """Normalised input: a body plus any metadata channels an adapter read."""

    column_names: list[str]
    rows: list[list[Any]]
    auto_header: list[HeaderRow] | None = None
    titles: list[str] | None = None
    footnotes: list[str] | None = None
    col_spec: list[dict] | None = None
    cell_styles: list | None = None
    col_rel_width: list[float] | None = None
    column_widths_twips: list[int] | None = None
    #: a factor's levels (pandas category / polars Enum): column -> levels
    levels: dict | None = None


def _coerce_input(x, read_meta, header_sep, index=None) -> _Coerced:
    """Normalise a supported input to a :class:`_Coerced` record.

    ``auto_header`` is a list of :class:`HeaderRow` reconstructed from delimited
    names (or read from a GT object), or ``None`` when a flat header suffices.
    """
    if isinstance(x, _Coerced):  # a by_value group's rows, metadata kept
        return x
    if gt_adapter.is_gt(x):
        res = gt_adapter.gt_to_result(x, read_meta)
        return _Coerced(
            column_names=res.column_names,
            rows=res.rows,
            auto_header=res.col_header,
            titles=res.titles,
            footnotes=res.footnotes,
            col_spec=res.col_spec,
            cell_styles=res.cell_styles,
            col_rel_width=res.col_rel_width,
            column_widths_twips=res.column_widths_twips,
        )

    # a data frame reads only "labels": a column's label (R: its `label`
    # attribute) from pandas' ``df.attrs["labels"]``; a typo is an error, as
    # in R
    frame_tokens = gt_adapter.resolve_meta_tokens(
        read_meta, gt_adapter.FRAME_META_TOKENS, "data frame")
    if hasattr(x, "column_names") and hasattr(x, "rows") and not hasattr(x, "columns"):
        # a Frame (build_listing, stub_cols)
        column_names, rows, multi = list(x.column_names), [list(r) for r in x.rows], False
        levels = None
    else:
        got = read_input(x, index=index, what="as_rtftables() input")
        column_names, rows, multi = got.column_names, got.rows, got.multi_columns
        levels = got.levels
    # a column's label wins over its name (R .df_display_names()), and the
    # names shown feed the spanning header of delimited names
    disp = _frame_labels(x, column_names) if "labels" in frame_tokens else column_names
    # a pandas MultiIndex's levels always make a spanning header
    auto_header = _split_names_to_col_header(disp, MULTI_SEP if multi else header_sep)
    if auto_header is None and disp != column_names:
        auto_header = [HeaderRow(kind="labels", labels=list(disp))]
    return _Coerced(column_names, rows, auto_header, levels=levels or None)


def _frame_labels(x, column_names: list[str]) -> list[str]:
    """Each column's display name: its label when the frame carries one
    (pandas: ``df.attrs["labels"]``, a dict of column -> label; a label that
    is not one non-empty string is ignored, as in R), else its name."""
    attrs = getattr(x, "attrs", None)
    labels = attrs.get("labels") if isinstance(attrs, dict) else None
    if not isinstance(labels, dict):
        return column_names
    out = []
    for c in column_names:
        lb = labels.get(c)
        out.append(lb if isinstance(lb, str) and lb else c)
    return out



# ============================================================================
#  Spanning header from delimited names
# ============================================================================


def _split_names_to_col_header(names: list[str], seps) -> list[HeaderRow] | None:
    if not seps or not names:
        return None
    seps = [s for s in ([seps] if isinstance(seps, str) else list(seps)) if s]
    if not seps:
        return None
    seps = sorted(seps, key=len, reverse=True)

    import re

    pattern = "|".join(re.escape(s) for s in seps)
    segs = [re.split(pattern, name) for name in names]
    depth = max(len(s) for s in segs)
    if depth <= 1:
        return None

    ncol = len(names)
    # Bottom-align each column's segments; None = "no cell", "" = blank label.
    M = [[None] * ncol for _ in range(depth)]
    for j, s in enumerate(segs):
        for r, seg in enumerate(s):
            M[depth - len(s) + r][j] = seg

    def same(a, b):
        return (a is None and b is None) or (a is not None and b is not None and a == b)

    header_rows: list[HeaderRow] = []
    for r in range(depth - 1):
        spans = []
        j = 0
        while j < ncol:
            k = j
            while (
                k + 1 < ncol
                and same(M[r][k + 1], M[r][j])
                and [M[x][k + 1] for x in range(r)] == [M[x][j] for x in range(r)]
            ):
                k += 1
            label = "" if M[r][j] is None else M[r][j]
            spans.append(SpanCell(start=j, end=k, label=label))
            j = k + 1
        header_rows.append(HeaderRow(kind="spanning", spans=spans))

    bottom = ["" if M[depth - 1][j] is None else M[depth - 1][j] for j in range(ncol)]
    header_rows.append(HeaderRow(kind="labels", labels=bottom))
    return header_rows


# ============================================================================
#  Column resolution helpers
# ============================================================================


def _resolve_index(ref, names: list[str], arg: str | None = None) -> int:
    """A column name or 0-based position; ``arg`` names the argument in R's
    messages (R ``.resolve_col_indices()``)."""
    if isinstance(ref, str):
        if ref not in names:
            if arg is not None:
                raise ValueError(f"`{arg}` column '{ref}' not found in the table.")
            raise ValueError(f"Unknown column name {ref!r}.")
        return names.index(ref)
    idx = int(ref)
    if idx < 0 or idx >= len(names):
        if arg is not None:
            raise ValueError(f"`{arg}` index {idx} out of range (0..{len(names) - 1}).")
        raise ValueError(f"Column index {idx} out of range.")
    return idx


def _resolve_indices(refs, names, arg: str | None = None) -> list[int]:
    if refs is None:
        return []
    refs = as_list(refs) if is_vector(refs) else [refs]
    if arg is not None:
        # a whole position or a name: True or 1.5 stops (R .resolve_col_indices())
        refs = [check_col_ref(r, len(names), f"`{arg}`") for r in refs]
    return [_resolve_index(r, names, arg) for r in refs]


# ============================================================================
#  Stub (indented hierarchy column)
# ============================================================================


def _resolve_stub_spec(stub):
    """``as_rtftables(stub=)`` as a spec, or ``None`` (R ``.resolve_stub_spec()``)."""
    from .stub import StubSpec, stub_spec

    if stub is None:
        return None
    return stub if isinstance(stub, StubSpec) else stub_spec(stub)


def _stub_reindex_style(row_style, n0, keep, merged):
    """A row's cell_styles after the stub: under ``"merged"`` the per-column
    vectors lose the hierarchy columns and gain an empty stub entry first."""
    if not isinstance(row_style, dict) or not merged:
        return row_style
    return {k: ([None] + [v[j] for j in keep]) if isinstance(v, list) and len(v) == n0 else v
            for k, v in row_style.items()}


def _normalize_sort_desc(sort_desc, n: int) -> list[bool]:
    """``sort_desc`` as one flag per sort key (R ``.normalize_sort_desc()``):
    ``None`` is all ascending, one flag is used for every key, otherwise one
    flag per key."""
    if sort_desc is None:
        return [False] * n
    vals = list(sort_desc) if isinstance(sort_desc, (list, tuple)) else [sort_desc]
    if not vals or not all(is_logical(v) or (isinstance(v, int) and v in (0, 1))
                           for v in vals):
        raise ValueError("`sort_desc` must be TRUE / FALSE.")
    flags = [bool(v) for v in vals]
    if len(flags) == 1:
        return flags * n
    if len(flags) != n:
        raise ValueError(f"`sort_desc` must have length 1 or {n} (one per `sort_by`).")
    return flags


def _sort_rows(rows, sort_idx, sort_desc, levels=None):
    """Order the body by the ``sort_idx`` columns (R ``.resolve_sort_order()``):
    a stable sort, a missing key last whatever the direction.  ``levels``:
    sort index -> a factor's levels; such a column sorts by them (R)."""
    if not sort_idx:
        return rows
    desc = _normalize_sort_desc(sort_desc, len(sort_idx))
    order = list(range(len(rows)))
    for k in reversed(range(len(sort_idx))):
        col = sort_idx[k]
        present = [i for i in order if not is_na(rows[i][col])]
        missing = [i for i in order if is_na(rows[i][col])]
        rank = {v: j for j, v in enumerate((levels or {}).get(col) or [])}
        if rank:
            present.sort(key=lambda i: (rank.get(rows[i][col], len(rank)),
                                        _sort_key(rows[i][col])), reverse=desc[k])
            order = present + missing
            continue
        present.sort(key=lambda i: _sort_key(rows[i][col]), reverse=desc[k])
        order = present + missing
    return [rows[i] for i in order]


def _sort_key(v):
    if isinstance(v, numbers.Real) and not isinstance(v, bool):
        return (0, v)
    return (0, str(v))


def _collapse_repeats(rows, collapse_idx, record=None):
    """Blank the repeats of the ``collapse_idx`` columns on one page (R
    ``.collapse_repeats_chunk()``).  A value repeats when it and the columns
    before it equal the row above.  ``record``: a listing's record id per row.
    The lines of one record are one value: within a record a column repeats
    when it equals its own previous line, and a value that wraps (no one line
    to carry down) repeats when the whole record -- all its lines in the
    column and the columns before -- equals the previous record's; then every
    line of the record is blanked."""
    out = [list(r) for r in rows]
    n = len(out)
    if n <= 1 or not collapse_idx:
        return out

    def txt(v):
        return "" if v is None else _as_text(v)

    orig = [[txt(r[c]) for r in out] for c in collapse_idx]
    if record is None:
        same_rec = [False] * (n - 1)
    else:
        same_rec = [record[i + 1] == record[i] and record[i + 1] is not None
                    and record[i] is not None for i in range(n - 1)]
    run = []
    acc = 0
    for i in range(n):
        if i == 0 or not same_rec[i - 1]:
            acc += 1
        run.append(acc - 1)
    nrun = acc

    def rec_txt(v):
        groups = [[] for _ in range(nrun)]
        for i, x in enumerate(v):
            groups[run[i]].append(x)
        res = []
        for z in groups:
            last = max([i + 1 for i, x in enumerate(z) if x != ""], default=0)
            z = z[:last]
            # a value carried down the record's rows is one value
            if len(set(z)) == 1:
                z = z[:1]
            res.append("\n".join(z))
        return res

    rec_key = None
    for k, c in enumerate(collapse_idx):
        key = ["\r".join(orig[j][i] for j in range(k + 1)) for i in range(n)]
        own = orig[k]
        dup = [False] + [key[i] == key[i - 1] or
                         (same_rec[i - 1] and own[i] == own[i - 1] and own[i] != "")
                         for i in range(1, n)]
        if record is not None:
            t = rec_txt(own)
            rec_key = t if rec_key is None else [a + "\r" + b for a, b in zip(rec_key, t, strict=True)]
            rdup = [False] + [rec_key[m] == rec_key[m - 1] and t[m] != ""
                              for m in range(1, len(t))]
            dup = [d or rdup[run[i]] for i, d in enumerate(dup)]
        for i, d in enumerate(dup):
            if d:
                out[i][c] = None  # R: NA
    return out


def _collapse_page(page_rows, collapse_idx, collapse_record, column_names, group_idx,
                   cont_label):
    """One page's repeats blanked, a listing's by its records.  A continuation
    row ("MILD (Cont.)") that heads a listing's page already shows the value
    its first record would repeat: that record reads it as a repeat of the
    row above, and prints it blank."""
    rec = None
    if collapse_record is not None and collapse_record in column_names:
        ri = column_names.index(collapse_record)
        rec = [r[ri] for r in page_rows]
    rows = [list(r) for r in page_rows]
    cvals = None
    if rec is not None and len(rows) >= 2 and cont_label and group_idx is not None \
            and group_idx in collapse_idx:
        a, b = rows[0][group_idx], rows[1][group_idx]
        if isinstance(a, str) and isinstance(b, str) and a == b + cont_label:
            cvals = a
            rows[0][group_idx] = b
    out = _collapse_repeats(rows, collapse_idx, record=rec)
    if cvals is not None:
        out[0][group_idx] = cvals
    return out


# ============================================================================
#  Pagination
# ============================================================================


def _paginate(rows, group_keys, split, split_rows, max_rows, min_group_rows, cont_label,
              group_idx=None, group_mode=None, edge_first=False, edge_end=False,
              blank_ignore=(), info=None, blank_repeat=(), no_cont=False,
              record_idx=None):
    """Return a list of ``(page_rows, page_name)`` tuples.

    ``group_mode`` is the resolved ``group_by`` (``"value"`` / ``"indent"`` /
    ``"filled"``; ``None`` reads as ``"value"``).  A VALUE-based group is a
    key, so under ``split="by_value"`` its page gathers every row that has it,
    scattered or not, and those rows keep the order they were in (R #485).  An
    indent / filled group is a POSITION in the body -- there is no key to
    gather by -- so it stays a run.

    ``no_cont`` / ``record_idx``: a listing's group is a record, which has no
    heading to continue (a record longer than a page goes on at the next
    page's top, with no continuation row before it, R #881); one grouped by
    something larger than its record is cut between records, not inside one
    (``record_idx``: the record column's position).  ``blank_repeat``: the
    ``collapse_repeats`` columns, whose repeat of the row above prints empty.
    """
    n = len(rows)
    cont_col = group_idx if group_idx is not None else 0
    if split == "none":
        return [(rows, None)]

    if split == "rows":
        cuts = _row_cut_points(split_rows, max_rows, n)
        pages = []
        start = 0
        for cut in cuts + [n]:
            if cut > start:
                pages.append((rows[start:cut], None))
                start = cut
        return pages or [(rows, None)]

    if split == "by_value":
        # One page per group; a group longer than max_rows is force-split the
        # way group_force splits it, and every page keeps the group's name.
        # group_col None is column 0 (R), so its value heads a continuation
        _, labels, headers = _group_info(rows, group_idx, group_mode)
        groups: list[tuple[Any, list[int]]] = []
        if group_mode in (None, "value"):
            buckets: dict[Any, list[int]] = {}
            for i, key in enumerate(group_keys):
                if key not in buckets:
                    buckets[key] = []
                    groups.append((key, buckets[key]))
                buckets[key].append(i)
        else:
            for s_, e_ in _group_runs(group_keys):
                groups.append((group_keys[s_], list(range(s_, e_))))
        pages = []
        for g, (key, idx) in enumerate(groups, start=1):
            name = str(key) if key not in (None, "") else f"group_{g}"
            grp = [rows[i] for i in idx]
            if max_rows and len(grp) > max_rows:
                # A value's rows gathered from several runs are ONE group: its
                # first row is its only header (R .split_by_value()); a later
                # run's header would read as a group starting mid-page.
                hd = ([k == 0 for k in range(len(idx))] if group_mode in (None, "value")
                      else [headers[i] for i in idx])
                sub = _split_group_force(
                    grp, {"id": [g] * len(idx), "label": [labels[i] for i in idx],
                          "headers": hd, "no_cont": no_cont},
                    max_rows, cont_label, cont_col, min_group_rows,
                )
                pages.extend((p, name) for p in sub)
            else:
                pages.append((grp, name))
        return pages

    if split in ("group_safe", "group_force"):
        if not max_rows:
            raise ValueError(f'`max_rows` is required when split = "{split}".')
        # `info`: the groups of the whole body, where the rows here are what
        # first_rows left of it
        info = _as_info(info if info is not None
                        else _group_info(rows, group_idx, group_mode))
        info["no_cont"] = bool(no_cont)
        if record_idx is not None and not no_cont:
            info["record"] = record_idx
        fn = _split_group_force if split == "group_force" else _split_group_safe
        pages = fn(rows, info, max_rows, cont_label, cont_col, min_group_rows,
                   edge_first=edge_first, edge_end=edge_end, blank_ignore=blank_ignore,
                   blank_repeat=blank_repeat)
        return [(p, None) for p in pages]

    raise ValueError(f"Unknown split strategy {split!r}.")


def _check_first_rows(first_rows, fn="rtf_tables"):
    """``first_rows``: a whole number of rows, 1 or more (R ``.check_first_rows()``)."""
    ok = (isinstance(first_rows, numbers.Real) and not isinstance(first_rows, bool)
          and first_rows == first_rows and first_rows not in (float("inf"), float("-inf"))
          and first_rows == int(first_rows) and 1 <= first_rows <= 2147483647)
    if not ok:
        raise ValueError(f"{fn}(): `first_rows` is a whole number of rows, 1 or more.")
    return int(first_rows)


def _paginate_after_first_rows(rows, group_keys, split, split_rows, max_rows,
                               min_group_rows, cont_label, group_idx, group_mode,
                               first_rows, edge_first, edge_end, blank_ignore,
                               collapse_record, column_names, blank_repeat=()):
    """The pages of a body whose first ``first_rows`` rows are the first page
    and the rest is paginated as the split says (R ``.paginate_df(first_rows=)``).

    A group the cut falls in goes on at the rest's top with its ``cont_label``
    row, as a cut by ``max_rows`` does -- unless it is a listing's record, which
    has no heading to continue.
    """
    n = len(rows)
    if split == "by_value":
        raise ValueError('`first_rows` paginates by rows or groups: not split = "by_value".')
    k = first_rows
    rec_idx = (column_names.index(collapse_record)
               if collapse_record is not None and collapse_record in column_names else None)
    # A listing record is not cut by the first page either: the cut moves back
    # to where the record starts (unless it starts the page).
    if rec_idx is not None:
        rec = [r[rec_idx] for r in rows]
        if not _na(rec[k - 1]) and not _na(rec[k]) and rec[k - 1] == rec[k]:
            st = k - 1
            while st > 0 and not _na(rec[st - 1]) and rec[st - 1] == rec[k - 1]:
                st -= 1
            if st > 0:
                k = st
    rest = list(rows[k:])
    keys = list(group_keys[k:])
    grouped = split in ("group_safe", "group_force")
    if split == "rows" and split_rows is not None:
        pos = [split_rows] if isinstance(split_rows, int) else list(split_rows)
        split_rows = [int(c) - k for c in pos if int(c) - k > 0]
    info = None
    # a listing's group is a record (no continuation row), and a group larger
    # than a record is cut between records (R grouped())
    no_cont = (collapse_record is not None and group_idx is not None
               and column_names[group_idx] == collapse_record)
    record_idx = rec_idx if not no_cont else None
    if grouped:
        if not max_rows:
            raise ValueError(f'`max_rows` is required when split = "{split}".')
        # A group split reads the groups on the whole body, so the rest knows
        # whether it opens inside the group the first page cut (R #856).
        gid, labels, headers = (list(v) for v in _group_info(rows, group_idx, group_mode))
        info = {"id": gid[k:], "label": labels[k:], "headers": headers[k:]}
        last = k - 1
        cont_col = group_idx if group_idx is not None else 0
        # The rest opens inside a group when a row of the cut group (not only
        # its separators: counted ones, or blank rows such as a listing
        # record's) follows the cut: it then opens with the group's
        # continuation row, which counts toward its first page's max_rows, as
        # a cut by max_rows does.  A group whose only rows past the cut are
        # separators is not continued, and those separators, which would open
        # the rest, are dropped (R #859).
        kk = k
        inside = False
        while kk < n and gid[last] is not None and gid[kk] is not None \
                and gid[kk] == gid[last]:
            if not _is_separator_row(rows, kk, blank_ignore, blank_repeat):
                inside = True
                break
            kk += 1
        if not inside and kk > k:
            drop = kk - k
            rest = rest[drop:]
            info = {key: v[drop:] for key, v in info.items()}
            keys = keys[drop:]
        if inside and max_rows >= 2 and not no_cont:
            label = labels[last]
            text = ("" if label is None else str(label)) + cont_label
            rest.insert(0, _continuation_row(rest[0], cont_col, text))
            info = {"id": [gid[last], *info["id"]], "label": [label, *info["label"]],
                    "headers": [True, *info["headers"]]}
            keys.insert(0, group_keys[last])
    pages = [(list(rows[:k]), None)]
    if rest:
        pages.extend(_paginate(
            rest, keys, split, split_rows, max_rows, min_group_rows, cont_label,
            group_idx, group_mode=group_mode, edge_first=edge_first,
            edge_end=edge_end, blank_ignore=blank_ignore, info=info,
            blank_repeat=blank_repeat, no_cont=no_cont, record_idx=record_idx))
    return pages


def _row_cut_points(split_rows, max_rows, n):
    """Row indices at which a new page begins.

    ``split_rows`` is a list of explicit **cut positions**, or a single
    position -- NOT a page size.  This matches R: on 7 rows,
    ``split_rows = 3`` (R, 1-based) cuts once, giving pages of 2 and 5 rows.
    Positions are 0-based here, so the equivalent call is ``split_rows = 2``.
    Use ``max_rows`` when you want a fixed page size.
    """
    if split_rows is not None:
        positions = [split_rows] if isinstance(split_rows, int) else list(split_rows)
        return sorted({int(c) for c in positions if 0 < int(c) < n})
    if max_rows:
        return list(range(max_rows, n, max_rows))
    return []


def _group_runs(group_keys):
    runs = []
    start = 0
    for i in range(1, len(group_keys) + 1):
        if i == len(group_keys) or group_keys[i] != group_keys[start]:
            runs.append((start, i))  # [start, end)
            start = i
    return runs


def _group_info(rows, group_idx, mode):
    """Per-row group id, label and header flag (R's ``.compute_group_info()``).

    ``group_idx`` is the column the groups are read from (``None`` -> column
    0, as in R).  ``mode`` is ``"value"``, ``"indent"`` or ``"filled"``
    (``None`` / ``"auto"`` reads the column).  A row before the first header
    (indent / filled) has id ``None``.  A materialised blank row
    (:class:`_BlankMarker`) never opens a group: under ``"value"`` it joins
    the group above it, so it does not break the run.
    """
    n = len(rows)
    idx = 0 if group_idx is None else group_idx
    col = [_as_text(r[idx]) if idx < len(r) else "" for r in rows]
    if mode in (None, "auto"):
        mode = _detect_group_mode(col)
    if mode == "value":
        keys = [r[idx] if idx < len(r) else None for r in rows]
        for i in range(n):
            if isinstance(rows[i], _BlankMarker) and i > 0:
                keys[i] = keys[i - 1]
                col[i] = col[i - 1]
        gid: list = []
        headers: list[bool] = []
        current = 0
        for i in range(n):
            head = i == 0 or keys[i] != keys[i - 1]
            if head:
                current += 1
            gid.append(current)
            headers.append(head)
        return gid, col, headers
    gid, labels, headers = [], [], []
    current_id, current_label = 0, ""
    for i, v in enumerate(col):
        nonempty = v != "" and not isinstance(rows[i], _BlankMarker)
        head = nonempty if mode == "filled" else (
            nonempty and v[:1] not in _GROUP_INDENT_CHARS)
        if head:
            current_id += 1
            current_label = v
        gid.append(current_id or None)
        labels.append(current_label)
        headers.append(head)
    return gid, labels, headers


def _continuation_row(row, cont_col, text):
    """A repeated group header: every cell blanked except ``cont_col``."""
    out = ["" if isinstance(cell, str) else None for cell in row]
    if 0 <= cont_col < len(out):
        out[cont_col] = text
    return out


def _same_group(a, b) -> bool:
    return a is not None and b is not None and a == b


def _na(v) -> bool:
    """A missing cell (R ``is.na()``)."""
    return v is None or (isinstance(v, float) and v != v)


def _same_cell(a, b) -> bool:
    """``identical(as.character(a), as.character(b))``."""
    if _na(a) or _na(b):
        return _na(a) and _na(b)
    return _as_text(a) == _as_text(b)


def _is_separator_row(rows, i, ignore=(), blank_repeat=()) -> bool:
    """A row that separates a group from the next rather than being one of its
    rows: a counted separator, or a data row that prints blank -- a listing
    record's blank row (R ``.is_separator_row()``).  A ``blank_repeat`` cell (a
    ``collapse_repeats`` column) that repeats the row above is suppressed on the
    page, so it reads as empty: a listing carries its key value into the
    record's blank row.  An explicit blank position counts here too: it is the
    whole body's, after the row it follows, so it is not carried to the next
    page either (R #1028).  A group whose only rows past a cut are separators
    is not continued, and those separators, which would open the next page,
    are dropped (R #824, #859)."""
    if i < 0 or i >= len(rows):
        return False
    if isinstance(rows[i], _BlankMarker):
        return True
    ign = set(ignore)
    if blank_repeat and i > 0:
        ign |= {j for j in blank_repeat if _same_cell(rows[i][j], rows[i - 1][j])}
    return _row_is_blank(rows[i], ign)


def _as_info(info) -> dict:
    """The groups of a body as the splits read them: ``id``, ``label`` and
    ``headers`` per row, and ``no_cont`` / ``record`` (the record column's
    position) where a listing says so.  A ``(id, label, headers)`` tuple is
    taken as the three."""
    if isinstance(info, dict):
        return {"no_cont": False, "record": None, **info}
    gid, labels, headers = info
    return {"id": list(gid), "label": list(labels), "headers": list(headers),
            "no_cont": False, "record": None}


def _split_group_force(rows, info, max_rows, cont_label, cont_col, min_group_rows,
                       edge_first=False, edge_end=False, blank_ignore=(),
                       blank_repeat=()):
    """Cut every ``max_rows`` rows, continuing a group across the break.

    A port of R's ``.split_group_force()``: when the cut falls inside a group,
    a ``(Cont.)`` row repeating the group's label opens the next page, and it
    is one of that page's ``max_rows``.  ``min_group_rows`` is widow / orphan
    control:

    * *orphan* -- the group starts on this page but would show fewer than
      ``min_group_rows`` children, so the whole group moves to the next page;
    * *widow* -- the cut would spill fewer than ``min_group_rows`` rows onto the
      next page, so the cut is pulled back.

    Under ``count_blank_rows=True`` the page-edge blanks print rows too (R
    #362): ``edge_first`` / ``edge_end`` take them off the page's budget unless
    they fall against a blank row.  A counted separator is a row of the group
    before it but not one of its rows: a group whose only rows past a cut are
    its separators is not continued, and the separators, which would open the
    next page, are dropped (R #824); so is a blank row that ends a group, such
    as a listing record's (R #859).  A listing record is not cut across pages
    unless it is longer than one: the cut moves back to where the record
    starts.
    """
    rows = list(rows)
    if not rows:
        return [rows]
    inf = _as_info(info)
    gid, labels, headers = list(inf["id"]), list(inf["label"]), list(inf["headers"])
    no_cont, record = inf["no_cont"], inf["record"]

    def is_sep(i):
        return isinstance(rows[i], _BlankMarker) and rows[i].code == _MARK_SEP

    def is_gap(i):
        return _is_separator_row(rows, i, blank_ignore, blank_repeat)

    def same(a, b):
        return a is not None and b is not None and a == b

    def continues(e):
        k = e + 1
        while k < len(rows) and same(gid[k], gid[e]):
            if not is_gap(k):
                return True
            k += 1
        return False

    pages: list = []
    pos = 0
    while pos < len(rows):
        n = len(rows)
        # The page edges print rows too when they are counted (R #362): give
        # this page the budget that is left after them.  The leading edge is
        # settled by `pos`; the trailing one depends on where the cut lands,
        # so take it off and give it back when the cut falls on a blank row.
        budget = max_rows - (
            1 if edge_first and not _row_is_blank(rows[pos], blank_ignore) else 0
        ) - (1 if edge_end else 0)
        budget = max(budget, 1)
        end = min(pos + budget - 1, n - 1)  # inclusive
        if edge_end and end < n - 1 and _row_is_blank(rows[end + 1], blank_ignore):
            end = min(end + 1, n - 1)  # the trailing edge merges with it

        # Widow / orphan control, only when the boundary group is actually
        # being split (it continues past `end`).
        if min_group_rows > 0 and end < n - 1:
            end_gid = gid[end]
            if same(end_gid, gid[end + 1]) and continues(end):
                hpos = end
                while hpos > pos and not headers[hpos]:
                    hpos -= 1
                starts_here = hpos > pos and headers[hpos] and same(gid[hpos], end_gid)
                child_rows = end - hpos
                if starts_here and child_rows < min_group_rows:
                    end = hpos - 1  # ORPHAN: push the group to the next page
                else:
                    # WIDOW: count the same-group rows that would spill past `end`.
                    tail_n = n_sep = 0
                    k = end + 1
                    while k < n and same(gid[k], end_gid):
                        if is_sep(k):
                            n_sep += 1
                        else:
                            tail_n += 1
                        k += 1
                    # The tail's counted separators count too when they print
                    # on the next page, i.e. when the next group can join the
                    # tail there (heading plus `min_group_rows` children, or
                    # all of it if smaller).  Otherwise they fall on that
                    # page's edge and are dropped (R #824).
                    if n_sep > 0 and tail_n > 0 and k < n:
                        nxt, ng = k, 0
                        while nxt < n and gid[nxt] == gid[k]:
                            if not is_sep(nxt):
                                ng += 1
                            nxt += 1
                        nb = max_rows - (1 if edge_first else 0) - (1 if edge_end else 0)
                        if 1 + tail_n + n_sep + min(ng, 1 + min_group_rows) <= nb:
                            tail_n += n_sep
                    if 0 < tail_n < min_group_rows:
                        new_end = end - (min_group_rows - tail_n)
                        # First row of this group on the current page (a
                        # (Cont.) header shares the group id, so this stops at
                        # `pos` for a continuation).
                        gstart = end
                        while gstart > pos and same(gid[gstart - 1], end_gid):
                            gstart -= 1
                        if new_end > pos and (new_end - gstart + 1) >= min_group_rows:
                            end = new_end

        # A listing record is not cut across pages unless it is longer than
        # one: the cut moves back to where the record starts.  (The
        # continuation row has no record, so a page is never left with only
        # that.)
        if record is not None and end < n - 1:
            rec = [r[record] for r in rows]
            if not _na(rec[end]) and not _na(rec[end + 1]) and rec[end] == rec[end + 1]:
                st = end
                while st > pos and not _na(rec[st - 1]) and rec[st - 1] == rec[end]:
                    st -= 1
                if st > pos and any(not _na(v) for v in rec[pos:st]):
                    end = st - 1

        pages.append(rows[pos:end + 1])

        # The blank rows that end the cut group, when nothing else of it is
        # left, would open the next page: drop them (R #859).
        if end < n - 1 and not continues(end):
            while (end < len(rows) - 1 and gid[end + 1] is not None
                   and gid[end + 1] == gid[end] and is_gap(end + 1)):
                del rows[end + 1], gid[end + 1], labels[end + 1], headers[end + 1]
        n = len(rows)

        # Mid-group cut?  Inject a Cont. header row before end+1 -- when the
        # next page has room for it and a row (with a budget of one row it
        # would hold only that header, injected again before the same row,
        # forever).
        if end < n - 1 and budget >= 2 and not no_cont:
            end_gid = gid[end]
            if same(end_gid, gid[end + 1]) and continues(end):
                label = labels[end]
                text = ("" if label is None else str(label)) + cont_label
                rows.insert(end + 1, _continuation_row(rows[end + 1], cont_col, text))
                gid.insert(end + 1, end_gid)
                labels.insert(end + 1, label)
                headers.insert(end + 1, True)
        pos = end + 1
        while pos < len(rows) and is_sep(pos):
            pos += 1
    return pages


def _split_group_safe(rows, info, max_rows, cont_label, cont_col, min_group_rows,
                      edge_first=False, edge_end=False, blank_ignore=(),
                      blank_repeat=()):
    """Pack whole groups onto each page (R's ``.split_group_safe()``).

    A group that does not fit on a page by itself is force-split with
    :func:`_split_group_force`, and its tail stays open so the next groups can
    pack onto it.  What a page holds is what it would PRINT, the page-edge
    blanks included when they are counted (R #362).  A counted separator is a
    row of the group before it, but not part of that group's size: it costs a
    row only where the next group joins this one's page, and it is dropped
    where the next group opens a page, since a separator never prints on a
    page edge (R #824).
    """
    if not rows:
        return [list(rows)]
    inf = _as_info(info)
    gid_all = inf["id"]

    def printed(head, tail):
        first = head[0] if head else tail[0]
        return (len(head or []) + len(tail)
                + (1 if edge_first and not _row_is_blank(first, blank_ignore) else 0)
                + (1 if edge_end and not _row_is_blank(tail[-1], blank_ignore) else 0))

    # Rows before the first header form a synthetic "preamble" group (id 0).
    gid = [0 if g is None else g for g in gid_all]
    order: list = []
    members: dict = {}
    for i, g in enumerate(gid):
        if g not in members:
            members[g] = []
            order.append(g)
        members[g].append(i)
    sep = [isinstance(r, _BlankMarker) and r.code == _MARK_SEP for r in rows]

    pages: list = []
    buf: list | None = None
    pend: list | None = None
    for g in order:
        idx = members[g]
        k = len(idx)
        while k >= 1 and sep[idx[k - 1]]:
            k -= 1
        trail = [rows[i] for i in idx[k:]] if k < len(idx) else None
        idx = idx[:k]
        if k == 0:  # nothing but separators
            pend = trail if pend is None else pend + trail
            continue
        gdf = [rows[i] for i in idx]
        held = buf if (buf is None or pend is None) else buf + pend
        if printed(None, gdf) > max_rows:
            if buf is not None:
                pages.append(buf)
                buf = None
            sub = _split_group_force(
                gdf, {"id": [gid_all[i] for i in idx], "label": [inf["label"][i] for i in idx],
                      "headers": [inf["headers"][i] for i in idx],
                      "no_cont": inf["no_cont"], "record": inf["record"]},
                max_rows, cont_label, cont_col, min_group_rows,
                edge_first=edge_first, edge_end=edge_end, blank_ignore=blank_ignore,
                blank_repeat=blank_repeat,
            )
            # All but the last sub-page are full; keep the last (the tail) in
            # the buffer so the next group(s) can pack onto it.
            pages.extend(sub[:-1])
            buf = sub[-1]
        elif held is not None and printed(held, gdf) > max_rows:
            if buf is not None:
                pages.append(buf)
            buf = gdf
        else:
            buf = gdf if held is None else held + gdf
        pend = trail
    if buf is not None:
        pages.append(buf)
    return pages


# -- count_blank_rows: materialise / collapse blank markers (R #362 / #330) --

#: What a materialised blank row stands for: a separator (subject to the
#: page-edge rule, R #332) or a position the caller named.
_MARK_SEP, _MARK_EXPLICIT = 1, 2


class _BlankMarker(list):
    """An empty row standing in for a blank row, so the split counts it.

    ``count_blank_rows=True`` inserts one wherever a blank row will print,
    before the split; each page turns them back into blank positions.
    """

    code = _MARK_SEP


def _row_is_blank(row, ignore=()) -> bool:
    """A materialised blank, or a row with nothing to print (every cell empty
    once the columns that will not be printed are left out)."""
    if isinstance(row, _BlankMarker):
        return True
    return all(
        _as_text(v).strip(" \t\r\n") == ""
        for j, v in enumerate(row) if j not in ignore
    )


def _materialize_blank_markers(rows, sep_pos, exp_pos):
    """Insert a :class:`_BlankMarker` before each 0-based row position (``n`` =
    after the last row).  Position 0 is the body's own (R #1028): a marker
    before the first row takes a row of page 1; the page-edge furniture is
    ``blank_row_first`` / ``blank_row_end``'s."""
    n = len(rows)
    if n == 0:
        return list(rows), False
    code = {p: _MARK_SEP for p in sep_pos if 0 <= p <= n}
    for p in exp_pos:
        if 0 <= p <= n and p not in code:
            code[p] = _MARK_EXPLICIT
    if not code:
        return list(rows), False
    out: list = []
    for i in range(n + 1):
        if i in code:
            template = rows[max(i - 1, 0)]
            mk = _BlankMarker(_continuation_row(template, -1, ""))
            mk.code = code[i]
            out.append(mk)
        if i < n:
            out.append(rows[i])
    return out, True


def _collapse_blank_markers(page_rows, blank_row_first, blank_row_end, top_explicit=True):
    """Drop a page's markers and return ``(data_rows, blank_positions)``.

    A marker's position is the number of data rows above it.  A separator may
    only sit BETWEEN rows (R #332); a named position is honoured wherever it
    lands, except at the top of a later page (``top_explicit=False``): it is
    the whole body's, a blank after the previous page's last row, and is not
    carried over (R #1028).  The page edges are ``blank_row_first`` /
    ``blank_row_end``.
    """
    data: list = []
    sep: list[int] = []
    exp: list[int] = []
    for r in page_rows:
        if isinstance(r, _BlankMarker):
            (sep if r.code == _MARK_SEP else exp).append(len(data))
        else:
            data.append(r)
    n = len(data)
    if not top_explicit:
        exp = [p for p in exp if p > 0]
    pos = set(_trim_page_edges(sep, n)) | set(exp)
    if blank_row_first:
        pos.add(0)
    if blank_row_end:
        pos.add(n)
    return data, sorted(p for p in pos if 0 <= p <= n)


# ============================================================================
#  Public entry points
# ============================================================================

#: Characters that mark a cell as indented, i.e. a group *member* (as in R).
_GROUP_INDENT_CHARS = (" ", "	", " ")


#: R's choices for as_rtftables(split = , group_by = ), in R's order.
_SPLITS = ("none", "rows", "group_safe", "group_force", "by_value")
_GROUP_BYS = ("auto", "indent", "value", "filled")


def _as_text(value) -> str:
    """Render a cell as text, as R's ``as.character()`` does; a missing value
    (None / NaN / pd.NA) is the empty string."""
    return r_as_character(value)


def _detect_group_mode(values: list[str]) -> str:
    """Infer how group boundaries are marked, mirroring R's detection order.

    Indentation wins over sparseness, which wins over plain value changes.
    """
    nonempty = [v != "" for v in values]
    if any(ne and v[:1] in _GROUP_INDENT_CHARS for ne, v in zip(nonempty, values, strict=True)):
        return "indent"
    if any(not ne for ne in nonempty) and any(nonempty):
        return "filled"
    return "value"


def _resolve_group_mode(rows, group_idx, group_by: str) -> str:
    """The ``group_by`` a call resolves to: ``"auto"`` reads the column."""
    if group_idx is None or group_by != "auto":
        return group_by if group_by != "auto" else "value"
    return _detect_group_mode([_as_text(row[group_idx]) for row in rows])


def _compute_group_keys(rows, group_idx, group_by: str):
    """Per-row group keys for run-length grouping.

    Mirrors R's ``.compute_group_info()``.  ``"value"`` groups consecutive equal
    cells; ``"indent"`` treats a flush-left cell as a group header and indented
    cells as its members; ``"filled"`` treats any non-empty cell as a header.
    For the header-based modes the key is the header's own text, so it doubles
    as the page name for ``split="by_value"``.
    """
    if not rows:
        return []
    if group_idx is None:
        # no group column: the first one, as R reads it
        group_idx = 0
    values = [_as_text(row[group_idx]) for row in rows]
    mode = _detect_group_mode(values) if group_by == "auto" else group_by
    if mode == "value":
        return [row[group_idx] for row in rows]
    if mode not in ("indent", "filled"):
        raise ValueError(
            f"`group_by` must be one of 'auto', 'indent', 'value', 'filled'; got {group_by!r}."
        )
    keys: list[str] = []
    current = ""
    for value in values:
        nonempty = value != ""
        is_header = nonempty if mode == "filled" else (
            nonempty and value[:1] not in _GROUP_INDENT_CHARS
        )
        if is_header:
            current = value
        keys.append(current)
    return keys


def _table_width_pct_frac(x, arg: str = "table_width_pct") -> float:
    """A percentage in (0, 100] as a fraction; refused with rtftable()'s own
    message instead of quietly resolving to NaN (R #388)."""
    try:
        pct = float(x)
    except (TypeError, ValueError):
        pct = float("nan")
    if not (0 < pct <= 100):
        raise ValueError(f"`{arg}` must be a number in (0, 100].")
    return pct / 100


def _resolve_total_width_twips(twips, user_args: dict) -> int | None:
    """The table's total width in twips, resolved the way rtftable() resolves
    it (R #382): an absolute ``table_width_twips`` first, then a percentage of
    the writable width, then ``None`` for "whatever the page gives"."""
    if twips is not None:
        return int(twips)
    # given both, table_width_pct wins, as in rtftable() (R FR-TB628)
    frac = user_args.get("table_width_pct_of_writable")
    if user_args.get("table_width_pct") is not None:
        frac = _table_width_pct_frac(user_args["table_width_pct"])
    if frac is None:
        return None
    return int(round(_DEFAULT_WRITABLE_TWIPS * float(frac)))


#: Accepted string shorthand for ``blank_rows`` (mirrors the R package).
BETWEEN_GROUPS = "between_groups"


def _trim_page_edges(pos, n: int) -> list[int]:
    """A separator blank belongs BETWEEN rows.  Position 0 (before the first
    row) and ``n`` (after the last row) are the page's edges, and those are
    decided by ``blank_row_first`` / ``blank_row_end`` alone -- a group
    boundary that happens to coincide with a page boundary must not put one
    there, because on that page it separates nothing (R #332).

    Explicit integer positions are NOT separators and never come through here:
    ``blank_rows=2`` is a direct request for "after row 2 of each page" and is
    honoured even when the page has exactly three rows.
    """
    return [p for p in pos if 0 < p < n]


def _resolve_pagewise_blanks(spec, column_names, rows) -> list[int]:
    """Resolve a per-page ``blank_rows`` spec to internal positions, trimming
    the separator items (:class:`~rtfreporter.blank_rows.BlankRowsByChange` /
    :class:`~rtfreporter.blank_rows.BlankRowsByRule`, which is also what
    ``"between_groups"`` expands to) to the page's interior."""
    from .blank_rows import BlankRowsByChange, BlankRowsByRule
    from .table import _resolve_blank_rows

    if spec is None:
        return []
    items = list(spec) if isinstance(spec, (list, tuple)) else [spec]
    out: set[int] = set()
    for item in items:
        if item is None:
            continue
        pos = _resolve_blank_rows(item, column_names, rows)
        if isinstance(item, (BlankRowsByChange, BlankRowsByRule)):
            pos = _trim_page_edges(pos, len(rows))
        out.update(pos)
    return sorted(out)


def _page_by_runs(rows, by_idx, names=None):
    """The partitions ``page_by`` implies (R ``.page_by_runs()``): one per
    DISTINCT key, holding every row that has it, in the body's order.
    Returns ``[(row indices, label, values)]``; ``values`` is the same key by
    column name (``names`` are the body's), for a ``{<column>}`` token, or
    ``None`` without ``names``.

    A row with no key of its own (a stub label row) takes the key of the row
    it introduces (the next real one), and at the foot of the body that of the
    row it follows.
    """
    from .catx import _as_text as r_text

    keys = []
    for j in by_idx:
        v = [r_text(r[j]) if j < len(r) else "" for r in rows]
        miss = [not x.strip() for x in v]
        nxt, prv = [None] * len(v), [None] * len(v)
        last = None
        for i in range(len(v) - 1, -1, -1):
            if not miss[i]:
                last = v[i]
            nxt[i] = last
        last = None
        for i in range(len(v)):
            if not miss[i]:
                last = v[i]
            prv[i] = last
        keys.append([v[i] if not miss[i] else (nxt[i] if nxt[i] is not None else (prv[i] or ""))
                     for i in range(len(v))])
    key = [tuple(k[i] for k in keys) for i in range(len(rows))]
    out: dict = {}
    for i, k in enumerate(key):
        out.setdefault(k, []).append(i)
    return [(idx, ", ".join(k),
             None if names is None else {names[j]: k[n] for n, j in enumerate(by_idx)})
            for k, idx in out.items()]


def _group_ids(rows, g_idx, group_by):
    """Per-row group ids (R ``.compute_group_info()$id``): ``"value"`` numbers
    each run of equal cells (a missing cell is a run of its own, as R's
    ``rle()`` reads ``NA``); ``"indent"`` / ``"filled"`` number the groups
    their header rows open, ``None`` before the first header."""
    gcol = g_idx if g_idx is not None else 0
    raw = [r[gcol] if gcol < len(r) else None for r in rows]
    values = [_as_text(v) for v in raw]
    mode = _detect_group_mode(values) if group_by == "auto" else group_by
    ids: list[int | None] = []
    if mode == "value":
        prev, gid = None, 0
        for v, x in zip(raw, values, strict=True):
            key = None if _na(v) else x
            if not ids or key is None or key != prev:
                gid += 1
            ids.append(gid)
            prev = key
        return ids
    gid = 0
    for x in values:
        if x != "" and (mode == "filled" or x[:1] not in _GROUP_INDENT_CHARS):
            gid += 1
        ids.append(gid or None)
    return ids


def _group_last_rows(rows, border_group, has_groups, g_idx, group_by, by_idx=None):
    """Which body rows are the last row of a row group -- where ``border_group``
    goes (R ``.group_last_rows()``).  Found on the whole (sorted, stubbed) body
    before it is cut into pages, so a group a page break splits has its rule
    under its real last row.  No group column or ``group_by`` said, a single
    group, or no ``border_group``: none.  With ``page_by``, the groups are
    found inside each page-key partition."""
    n = len(rows)
    out = [False] * n
    if border_group is None or not has_groups or n < 2:
        return out
    parts = ([list(range(n))] if not by_idx
             else [p[0] for p in _page_by_runs(rows, by_idx)])
    for part in parts:
        if len(part) < 2:
            continue
        try:
            ids = _group_ids([rows[i] for i in part], g_idx, group_by)
        except ValueError:
            continue
        if len({i for i in ids if i is not None}) < 2:
            continue
        for k, i in enumerate(part):
            nxt = ids[k + 1] if k + 1 < len(ids) else None
            if ids[k] is not None and (nxt is None or ids[k] != nxt):
                out[i] = True
    return out


#: The key a carried cell style is marked with when its row ends a row group.
_GROUP_LAST = "__group_last__"


def _add_group_borders(page_styles, border_group, ncols, last_wins):
    """Put ``border_group`` on the page's rows that end a group (R
    ``.add_group_borders()``): the group's rule is the base and a cell's own
    border goes over it; on the page's last row ``border_last_row`` wins when
    there is one."""
    from .borders import merge_border

    out = []
    last = len(page_styles) - 1
    for k, cs in enumerate(page_styles):
        if not isinstance(cs, dict) or _GROUP_LAST not in cs:
            out.append(cs)
            continue
        cs = {key: v for key, v in cs.items() if key != _GROUP_LAST}
        if not (last_wins and k == last):
            cur = cs.get("border")
            cs["border"] = [merge_border(border_group,
                                         cur[j] if isinstance(cur, list) and j < len(cur)
                                         else None)
                            for j in range(ncols)]
        out.append(cs or None)
    return out


def _order_and_name_pages(pages, grp, by, by_val=None):
    """Order and name the pages of a ``page_by`` split (R
    ``.order_and_name_pages()``): with a named inner split (``by_value``) the
    group is the outer axis and the name; otherwise the key's value is."""
    n = len(pages)
    has_grp = n > 0 and all(g is not None for g in grp)
    order = list(range(n))
    if has_grp:
        g_first = {g: i for i, g in reversed(list(enumerate(grp)))}
        b_first = {b: i for i, b in reversed(list(enumerate(by)))}
        order.sort(key=lambda i: (g_first[grp[i]], b_first[by[i]], i))
    names = grp if has_grp else by
    # the columns the page was cut on: the BY key's, then a value split's
    from ._run_tokens import _merge_page_values

    by_val = by_val if by_val is not None and len(by_val) == n else [None] * n
    return [(pages[i][0], names[i], pages[i][2], pages[i][3],
             grp[i] if has_grp else None, by[i], pages[i][6],
             _merge_page_values(by_val[i], pages[i][7])) for i in order]


def _split_blank_positions(spec, column_names, rows):
    """Resolve a ``blank_rows`` spec on the whole body into ``(separators,
    explicit)`` internal positions, for :func:`_materialize_blank_markers`.

    Separator items (a change / rule spec, which is also what
    ``"between_groups"`` expands to) only sit between rows (R #332); an
    explicitly named position is taken as it is.
    """
    from .blank_rows import BlankRowsByChange, BlankRowsByRule
    from .table import _resolve_blank_rows

    if spec is None:
        return [], []
    items = list(spec) if isinstance(spec, (list, tuple)) else [spec]
    sep: set[int] = set()
    exp: set[int] = set()
    for item in items:
        if item is None:
            continue
        pos = _resolve_blank_rows(item, column_names, rows)
        if isinstance(item, (BlankRowsByChange, BlankRowsByRule)):
            sep.update(_trim_page_edges(pos, len(rows)))
        else:
            exp.update(pos)
    return sorted(sep), sorted(exp - sep)


def _split_body_positions(blank_rows):
    """Split a ``blank_rows`` spec into ``(rest, positions)``: the integer
    positions and :data:`BEFORE_FIRST` / :data:`AFTER_LAST`, which count rows
    of the whole body, not of each page (R #1028), and the rest -- the
    separator rules, resolved per page.  ``rest`` is ``None`` when empty."""
    from .blank_rows import _BlankRowSentinel

    def is_pos(item):
        if isinstance(item, (list, tuple, set)):
            return bool(item) and all(is_pos(x) for x in item)
        return isinstance(item, (int, _BlankRowSentinel)) and not isinstance(item, bool)

    if blank_rows is None or isinstance(blank_rows, str):
        return blank_rows, []
    items = list(blank_rows) if isinstance(blank_rows, (list, tuple)) else [blank_rows]
    if is_pos(items):
        return None, items
    pos = [x for x in items if is_pos(x)]
    rest = [x for x in items if not is_pos(x)]
    return (rest or None), pos


def _body_blanks_local(pos, rows_in_body) -> list[int]:
    """The whole body's blank positions ``pos`` (0 = before body row 0, ``k``
    = after body row ``k - 1``) on a page or partition whose rows are the body
    rows ``rows_in_body`` (0-based; ``None`` for a row the split added, a
    continuation row): a blank after a body row goes after that row where it
    lands, 0 before the body's first row (R ``.body_blanks_local()``)."""
    if not pos or not rows_in_body:
        return []
    at = {b: i for i, b in enumerate(rows_in_body) if b is not None}
    out = set()
    for p in pos:
        k = at.get(0) if p == 0 else at.get(p - 1)
        if k is not None:
            out.add(k if p == 0 else k + 1)
    return sorted(out)


def _expand_between_groups(blank_rows, group_idx, group_by="auto"):
    """Expand the ``"between_groups"`` shorthand into a change-based spec.

    ``blank_rows="between_groups"`` means "a blank row at every group
    transition on ``group_col``, **using this call's ``group_by`` detection**",
    matching the R package.  It may also appear inside a combining list, e.g.
    ``["between_groups", AFTER_LAST]``.  When no ``group_col`` was given the
    first column is used, as in R.

    Passing ``group_by`` through matters for an indented stub: every stub cell
    differs, so value-comparison would blank between *every* row, while the
    ``"auto"`` default detects indentation and blanks only at the group heads.
    """
    if blank_rows is None:
        return None
    if isinstance(blank_rows, str):
        if blank_rows != BETWEEN_GROUPS:
            # R .paginate_df(): "Unrecognised `blank_rows` entry: <entry>"
            raise ValueError(f"Unrecognised `blank_rows` entry: {blank_rows}")
        # R's "between_groups" blanks only the transitions -- not before the
        # first row or after the last, which blank_rows_by_change() does by
        # default.  Verified against R: A,A,B,B -> [2].
        return _by_change(
            group_idx if group_idx is not None else 0,
            group_by=group_by,
            include_before_first=False,
            include_after_last=False,
        )
    if isinstance(blank_rows, (list, tuple)):
        return [_expand_between_groups(item, group_idx, group_by) for item in blank_rows]
    if isinstance(blank_rows, bool):
        # R .paginate_df(): a flag is none of the accepted forms
        raise ValueError(f"Unrecognised `blank_rows` entry: {blank_rows}")
    return blank_rows


def _check_paging_args(max_rows, min_group_rows, cont_label, split, split_rows,
                       blank_row_first, blank_row_end, count_blank_rows) -> None:
    """as_rtftables()'s argument checks, with R's messages."""
    if max_rows is not None and (not _is_whole(max_rows) or max_rows < 1):
        raise ValueError("`max_rows` must be a single positive whole number (rows) or None.")
    if not _is_whole(min_group_rows) or min_group_rows < 0:
        raise ValueError("`min_group_rows` must be a single non-negative whole number (rows).")
    if not isinstance(cont_label, str):
        raise ValueError('`cont_label` must be a single string, e.g. " (Cont.)".')
    check_flag(blank_row_first, "blank_row_first")
    check_flag(blank_row_end, "blank_row_end")
    check_flag(count_blank_rows, "count_blank_rows")
    if split_rows is not None:
        pos = as_list(split_rows) if is_vector(split_rows) else [split_rows]
        if not all(_is_whole(p) for p in pos):
            raise ValueError("`split_rows` must be whole row positions (numbers) or None.")
    elif split == "rows":
        raise ValueError('`split_rows` is required when split = "rows".')


def _is_named_sources(x) -> bool:
    """A dict whose values are data frames or great_tables ``GT`` objects:
    R's named list of sources -- not a dict of columns (one table).  A value
    is a data frame by the rule ``rtftable()`` and ``rtf_tables()`` use."""
    from .gt_adapter import is_gt
    from .table import _is_frame_like

    return isinstance(x, dict) and bool(x) and all(
        _is_frame_like(v) or is_gt(v) for v in x.values())


#: The arguments the caller named in this as_rtftables() call: a listing
#: fills in only the ones left out (R's missing()).
_AS_GIVEN: contextvars.ContextVar[frozenset] = contextvars.ContextVar(
    "_AS_GIVEN", default=frozenset())


def _record_given(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        token = _AS_GIVEN.set(frozenset(kwargs))
        try:
            return fn(*args, **kwargs)
        finally:
            _AS_GIVEN.reset(token)
    return wrapper


@_record_given
def as_rtftables(
    x,
    *,
    read_meta=True,
    split="none",
    split_rows=None,
    max_rows: int | None = None,
    group_col=None,
    group_by: str = "auto",
    page_by=None,
    sort_by=None,
    sort_desc=None,
    cont_label: str = " (Cont.)",
    min_group_rows: int = 2,
    blank_rows=None,
    blank_row_first: bool = False,
    blank_row_end: bool = False,
    count_blank_rows: bool = False,
    align_count_pct=False,
    cell_format=None,
    na: str = "",
    collapse_repeats=None,
    drop_cols=None,
    listing=None,
    stub=None,
    header_sep=_DEFAULT_HEADER_SEPS,
    index=None,
    auto_width: bool = False,
    table_width_twips=None,
    border="tfl",
    style=None,
    first_rows: int | None = None,
    **table_kwargs,
) -> list[RtfTable]:
    """Convert tabular input into a list of paginated :class:`RtfTable` pages.

    Args:
        x: A pandas/polars DataFrame, a ``great_tables`` GT object, a dict of
            columns, or a list of row dicts.  A list of these converts each;
            a dict whose values are data frames or GT objects (R's named
            list) names each source's pages ``"<key>"``, or
            ``"<key>.<page name>"`` when the page has a name of its own.
        read_meta: For a great_tables ``GT`` object, which metadata channels to
            read: ``True`` (all), ``False`` (none -- clean body only), or a list
            of :data:`~rtfreporter.gt_adapter.GT_META_TOKENS`
            (``"col_header"``, ``"alignment"``, ``"spanning"``, ``"widths"``,
            ``"titles"``, ``"footnotes"``, ``"footnote_marks"``, ``"styles"``,
            R's names and order).  ``True`` includes ``"footnote_marks"``, so
            gt's footnote marks (``^{1}``) are on by default, as in R; a list
            without it gives the bare footnote texts.  A data frame reads
            ``"labels"``: a column's label, from pandas'
            ``df.attrs["labels"]`` (a dict of column -> label), heads the
            column instead of its name (R: the column's ``label``
            attribute).
        split: ``"none"`` (default), ``"rows"``, ``"by_value"``,
            ``"group_safe"``, or ``"group_force"`` -- or a custom split
            **callable** (the R ``split=<function>`` hook, see
            :mod:`rtfreporter.pagination`): a function taking a single
            :class:`~rtfreporter.pagination.Frame` and returning a list of
            :class:`~rtfreporter.pagination.Frame` (one per page).  The
            built-in strategies are named by string, and a unique prefix is
            enough (``"group_s"``), as with R's ``match.arg()``; a callable is
            the custom-split hook (R's ``split = <function>``).
        split_rows: For ``split="rows"`` (and required by it): the row
            position(s) to cut **before**, 0-based whole numbers --
            ``split_rows=2`` gives pages of rows 0-1 and 2 onwards.  For
            equal-sized pages use ``split="group_force"`` with ``max_rows``.
        max_rows: Max data rows per page (required by the group splits).
        group_col: The grouping column (index or name) for group/value splits,
            ``collapse_repeats`` grouping, and between-group blank rows.
        group_by: How a group boundary is detected on ``group_col`` -- one of
            ``"auto"`` (default), ``"indent"``, ``"value"``, ``"filled"`` (a
            unique prefix is enough).
        page_by: Column(s) whose value starts a page and names it (R
            ``page_by``), the OUTER level: every row of a value is gathered onto
            its pages, in the body's order, and the split, ``max_rows``, the
            groups and the blank rows then apply within it.  A row with no
            value of its own (a stub label row) belongs with the row it
            introduces.  With no ``group_col`` the groups are read from the
            first column the key does not occupy.  Under ``split="by_value"``
            the group is the outer axis and names the pages; otherwise the
            pages are named by the key's values (joined with ``", "``).
        sort_by, sort_desc: Column(s) to sort rows by, applied before
            pagination; ``sort_desc`` is ``None`` (ascending), one flag for
            every key, or one flag per key.  The sort is stable, and a missing
            key goes last whatever the direction.
        first_rows: The rows of the first page (``None``: the split says): the
            rest is paginated as the other arguments say, a group the cut
            falls in going on with its ``cont_label`` row.  ``rtf_tables(
            page_break=False, first_rows=)`` puts those rows on the page before
            it.  Not with ``page_by`` or a custom ``split``, nor
            ``split="by_value"``.
        count_blank_rows: What ``max_rows`` counts.  ``False`` (default): the
            data rows only.  ``True``: the rows the page prints -- the blank
            rows from ``blank_rows`` are placed before the split so they count,
            and the ``blank_row_first`` / ``blank_row_end`` page edges count
            unless they fall against a blank row (R #362).
        align_count_pct: The cell alignment to apply before pagination.
            ``False`` (default): none.  ``True``: the built-in cell format
            ``"count_pct"``, which realigns ``"n (xx.x)"`` count/percent cells
            to a uniform width in every column except the first.  The **name
            of any built-in** (``"count_paren"``, ``"count_paren_bare"``,
            ``"value_paren"``, ``"right_align"``, ``"count_pct"``; the
            ``fmt_`` prefix is optional), a function of your own, or a list of
            either: then it behaves exactly like ``cell_format``.  Ignored
            when ``cell_format`` is given, which takes precedence.
        na: The text printed for a missing value (``None`` / ``nan``) in any
            column, e.g. ``"-"``; ``""`` (default) leaves the cell empty.
            Applied to the whole body before the split and before
            ``cell_format``, so the aligners pad it like any other value.
        cell_format: An optional per-column re-formatter -- a single callable
            (applied to columns ``1..n-1``) or a list of callables taken
            positionally.  Each takes one column (a list) and returns a list of
            the same length; see :func:`~rtfreporter.fmt_count_paren`.
        listing: A :func:`~rtfreporter.listing_spec`: the source data is laid out
            by :func:`~rtfreporter.build_listing` first (a body it already
            built carries its own spec).  The listing supplies the header, the
            relative widths and the alignment, and -- unless you set them --
            keeps each record on one page (``group_col`` on the hidden record
            column, ``split="group_safe"`` when ``max_rows`` is given, the
            column dropped after the split), blanks its key columns' repeats and
            puts a blank row at the top of each page.
        stub: The stub: a :func:`~rtfreporter.stub_spec` (every setting, including
            ``layout`` and ``label_span``), or just the hierarchy columns,
            parent first.  See :func:`~rtfreporter.stub_cols`.
        auto_width: When ``True``, size each column to its widest content --
            column-header label or data cell -- via
            :func:`~rtfreporter.auto_col_widths`, so long labels do not wrap.
            Computed once on the whole table and applied to every page.
            Ignored when explicit ``column_widths_twips`` / ``col_rel_width``
            are given.
        table_width_twips: Total table width in twips, forwarded to
            :func:`~rtfreporter.rtftable`.
        style: A shared table style forwarded to :func:`~rtfreporter.rtftable`.
        cont_label: Continuation marker appended to a group that spills over.
        blank_rows: Blank rows: int positions (``i``: after data row ``i``),
            ``BEFORE_FIRST`` / ``AFTER_LAST``, or a
            :mod:`~rtfreporter.blank_rows` spec.  The positions count rows of
            the whole body, not of each page: each blank is placed once, on
            the page its row lands on (at its foot when the row ends it).  The
            separator rules (``"between_groups"``, ``blank_rows_by_change()``)
            are applied per page.
        blank_row_first, blank_row_end: Add a blank row at the top/bottom of
            each page.  Not given, ``blank_row_first`` is the ``listing``
            spec's (``listing_spec(blank_row_first=)``); given, it wins.
        collapse_repeats: Column(s) whose repeated consecutive values are
            blanked (per page).
        drop_cols: Carrier column(s) used for grouping/sorting but not printed.
        header_sep: Delimiters used to reconstruct spanning headers from names.
        index: A pandas index as leading row-label column(s): ``None`` (the
            default) shows it when it carries row labels -- it is named, has
            several levels, or is not an integer index, as after
            ``describe()``, ``crosstab()``, ``groupby().agg()`` or
            ``pivot_table()``; ``True`` / ``False`` force it.  Columns with
            several levels (a MultiIndex) always make a spanning header.
        border: Passed to :func:`~rtfreporter.rtftable`.
        **table_kwargs: Extra keyword arguments forwarded to
            :func:`~rtfreporter.rtftable` for every page.

    Returns:
        A list of :class:`RtfTable` objects, one per page.  When a page carries
        a name (group value), it is stored on the table's ``name`` attribute.
    """
    # every argument as given, for the list recursion below (R #1178)
    given = {k: v for k, v in locals().items() if k not in ("x", "table_kwargs")}
    check_index(index)
    if not callable(split):
        split = match_arg(split, _SPLITS, "split")
    group_by = match_arg(group_by, _GROUP_BYS, "group_by")
    _check_paging_args(max_rows, min_group_rows, cont_label, split, split_rows,
                       blank_row_first, blank_row_end, count_blank_rows)
    check_flag(auto_width, "auto_width")
    # R's vectors in any Python form (a list, tuple, numpy array, pandas
    # Series / Index) are lists from here on
    (drop_cols, sort_by, collapse_repeats, page_by, read_meta, header_sep, sort_desc,
     split_rows) = (
        as_list(v) if is_vector(v) else v
        for v in (drop_cols, sort_by, collapse_repeats, page_by, read_meta, header_sep,
                  sort_desc, split_rows))
    if is_vector(blank_rows):
        blank_rows = as_list(blank_rows)
    if is_vector(group_col):
        group_col = as_list(group_col)
        if len(group_col) != 1:
            raise ValueError("`group_col` must be one column, by name or position, or None.")
        group_col = group_col[0]
    # read_meta / header_sep checked for every source, as R
    if read_meta is not None and not isinstance(read_meta, bool) and not (
            isinstance(read_meta, str) or (isinstance(read_meta, (list, tuple))
                                           and all(isinstance(t, str) for t in read_meta))):
        raise ValueError("`read_meta` must be False/True or a list of token names.")
    if na is None:
        na = ""                      # R: NULL -> ""
    # a list of dicts of scalars is records, one table; a dict of columns is
    # a frame, so a list of them is several
    from .table import _is_frame_like

    is_list = isinstance(x, (list, tuple)) and not (
        x and isinstance(x[0], dict) and not _is_frame_like(x[0]))
    if first_rows is not None:
        first_rows = _check_first_rows(first_rows, "as_rtftables")
        if not is_list and (callable(split) or page_by is not None):
            raise ValueError("`first_rows` paginates one table by rows or groups: "
                             "not with `page_by` or a custom `split`.")
    spec = _resolve_stub_spec(stub)
    if is_list:
        # A plain list of frames -> concatenate the conversions.  Every
        # argument is handed on, so none can be left out of the recursion
        # again (`first_rows`, `group_by`, `page_by`, `na` ... were; R #1178).
        # `first_rows` is the row count of the FIRST page, so only the first
        # element takes it (R #1182), and not where a single table stops on
        # it -- with `page_by` or a custom `split` (R #1186).
        out: list[RtfTable] = []
        for i, item in enumerate(x):
            args = {**given, "stub": spec,
                    "first_rows": first_rows if i == 0 else None}
            if args["first_rows"] is not None and (callable(split) or page_by is not None):
                args["first_rows"] = None
            out.extend(as_rtftables.__wrapped__(item, **args, **table_kwargs))
        return out
    if isinstance(x, dict) and not x:
        return []   # R: as_rtftables(list()) is list()
    if _is_named_sources(x):
        # R's named list, list(a = df1, b = df2): each source converted as
        # above.  One page keeps the list name; pages its split does not name
        # all take the list name; pages it names are '<list name>.<page name>'
        # (R also numbers repeated names "...n": a Python list has no names)
        out = []
        for i, (key, item) in enumerate(x.items()):
            args = {**given, "stub": spec,
                    "first_rows": first_rows if i == 0 else None}
            pages = as_rtftables.__wrapped__(item, **args, **table_kwargs)
            if key not in (None, ""):
                named = len(pages) > 1 and any(p.name for p in pages)
                for p in pages:
                    # an unnamed page among named ones is '<list name>.' (R)
                    p.name = f"{key}.{p.name or ''}" if named else str(key)
            out.extend(pages)
        return out
    from .pagination import Frame

    if blank_rows is None and isinstance(x, Frame) and x.blank_rows is not None:
        # R: blank_rows NULL honours the rtf_blank_rows attribute
        # set_blank_rows() put on the input
        blank_rows = list(x.blank_rows)
    if table_width_twips is not None:
        table_kwargs = {**table_kwargs, "table_width_twips": table_width_twips}
    if style is not None:
        table_kwargs = {**table_kwargs, "style": style}

    # listing (R #241): lay the source out BEFORE anything else looks at it,
    # so the rest of the pipeline sees an ordinary body.  Its header, widths
    # and alignment are defaults an explicit argument beats, as an adapter's
    # are; so are the pagination settings that keep a record whole.
    listing_meta = None
    collapse_record = None
    lspec = getattr(x, "listing", None)
    if listing is not None or lspec is not None:
        from .listing import ListingSpec, build_listing, listing_metadata

        if listing is not None and not isinstance(listing, ListingSpec):
            raise ValueError(f"`listing` must be a listing_spec(); got '{type(listing).__name__}'.")
        if listing is not None and (gt_adapter.is_gt(x) or x is None
                                    or isinstance(x, (str, bytes, numbers.Number))):
            # R: a listing lays out a data frame, not a table already built
            raise ValueError("`listing` applies to a data.frame or tibble source; "
                             f"got '{type(x).__name__}'.")
        if listing is not None and lspec is not None:
            raise ValueError("`data` was already built by build_listing(), and carries its own "
                             "listing spec.  Drop the `listing` argument, or pass the unbuilt "
                             "source data.")
        if lspec is None:
            x = build_listing(x, listing)
            lspec = x.listing
        listing_meta = listing_metadata(lspec, x.column_names)
        keys = [c.name for c in lspec.cols if c.collapse_repeats]
        if keys and collapse_repeats is None:
            collapse_repeats = keys
        # The listing fills in what the caller left out, never what they set
        # (R: missing(split) / missing(group_by) / missing(blank_row_first)).
        named = _AS_GIVEN.get()
        if "blank_row_first" not in named and lspec.blank_row_first:
            blank_row_first = True
        rec = lspec.record_col
        if rec is not None and rec in x.column_names:
            collapse_record = rec
            if group_col is None:
                group_col = rec
            if "group_by" not in named:
                group_by = "value"
            if ("split" not in named and not callable(split) and split == "none"
                    and max_rows is not None):
                split = "group_safe"
            if drop_cols is None:
                drop_cols = [rec]
            else:
                drop_cols = ([drop_cols] if isinstance(drop_cols, (str, int)) else list(drop_cols)) + [rec]

    if header_sep is not None and not (
            isinstance(header_sep, str)
            or (isinstance(header_sep, (list, tuple))
                and all(v is None or isinstance(v, str) for v in header_sep))):
        raise ValueError("`header_sep` must be None or a list of separators.")
    coerced = _coerce_input(x, read_meta, header_sep, index)
    if listing_meta is not None:
        coerced.auto_header = [HeaderRow(kind="labels", labels=listing_meta["col_header"])]
        # the listing's alignments, merged column by column under yours (R)
        coerced.col_spec = listing_meta["col_spec"]
        if "col_rel_width" in table_kwargs or "column_widths_twips" in table_kwargs:
            listing_meta = None
    column_names = coerced.column_names
    # page_by names a column of the table (R's message)
    for ref in ([page_by] if not isinstance(page_by, (list, tuple)) and page_by is not None
                else (page_by or [])):
        check_col_ref(ref, len(column_names), "`page_by`")
        if isinstance(ref, str) and ref not in column_names:
            raise ValueError(f"`page_by` column '{ref}' not found in the table.")
        if not isinstance(ref, str) and isinstance(ref, int) and not 0 <= ref < len(column_names):
            raise ValueError(f"`page_by` index {ref} out of range "
                             f"(0..{len(column_names) - 1}).")
    rows = coerced.rows
    auto_header = coerced.auto_header
    titles = coerced.titles
    footnotes = coerced.footnotes

    # A metadata-rich source (great_tables) may bring per-cell styles + column
    # specs the plain-frame path never produces.  cell_styles are carried
    # *with* their row (appended as a trailing element) so sorting and
    # pagination keep every style aligned to its cell; they are split back off
    # per page below.
    # A `cell_styles` of your own, one element per body row, follows its rows
    # the same way (R #498) instead of being handed whole to every page,
    # where a second page could not take it.
    styles = coerced.cell_styles
    gt_col_spec = coerced.col_spec
    gt_rel_width = coerced.col_rel_width
    gt_widths_twips = coerced.column_widths_twips
    user_styles = table_kwargs.get("cell_styles")
    # ... and replaces the source's own styles (R: user > gt).
    if user_styles is not None and len(user_styles) == len(rows):
        styles = list(table_kwargs.pop("cell_styles"))

    # by_value + a stub: each group is its own section, so the body is split
    # by the PRE-stub `group_col` first (every row of a value gathered, in
    # order) and the stub is built per group, one page each -- as R does.
    # Built on the whole body, a constant intermediate level would collapse
    # into one stub row spanning every group, and the groups would fragment.
    if split == "by_value" and spec is not None:
        if isinstance(group_col, str) and group_col not in column_names:
            raise ValueError(f"`group_col` column '{group_col}' not found in the table.")
        gi = _resolve_index(check_col_ref(group_col, len(column_names), "`group_col`"), column_names) if group_col is not None else 0
        gval = [_as_text(r[gi]) for r in rows]
        tk = {k: v for k, v in table_kwargs.items()
              if k not in ("table_width_twips", "style")}
        user_cs = styles
        out_pages: list[RtfTable] = []
        by_pre = _resolve_indices(page_by, column_names) if page_by is not None else []
        for k, value in enumerate(dict.fromkeys(gval), start=1):
            g_idx = [i for i, g in enumerate(gval) if g == value]
            # `page_by` stays the inner level: the group's rows are cut by it
            # first, on the pre-stub columns, and each part is one page.
            parts = ([([g_idx[i] for i in part], pvals) for part, _, pvals in
                      _page_by_runs([rows[i] for i in g_idx], by_pre, column_names)]
                     if by_pre else [(g_idx, None)])
            for idx, by_vals in parts:
                # the group's rows keep the source's own metadata (a GT
                # table's labels, alignment, widths)
                sub = _Coerced(
                    column_names, [rows[i] for i in idx], auto_header, titles=titles,
                    footnotes=footnotes, col_spec=coerced.col_spec,
                    col_rel_width=coerced.col_rel_width,
                    column_widths_twips=coerced.column_widths_twips,
                )
                if user_cs is not None and len(user_cs) == len(rows):
                    tk["cell_styles"] = [user_cs[i] for i in idx]
                # With `max_rows`, a value's page longer than it is cut as
                # "group_force" cuts, on the stub this value's page builds: the
                # stub's label rows are the groups, a cut inside one opens the
                # next page with its continuation row, and every row counts
                # (R #857).
                pages_k = as_rtftables(
                    sub, read_meta=read_meta, group_by=group_by,
                    split="group_force" if max_rows else "none", max_rows=max_rows,
                    sort_by=sort_by, sort_desc=sort_desc, cont_label=cont_label,
                    min_group_rows=min_group_rows, blank_rows=blank_rows,
                    blank_row_first=blank_row_first, blank_row_end=blank_row_end,
                    count_blank_rows=count_blank_rows, align_count_pct=align_count_pct,
                    cell_format=cell_format, na=na, collapse_repeats=collapse_repeats,
                    drop_cols=drop_cols, stub=spec,
                    header_sep=header_sep, auto_width=auto_width,
                    table_width_twips=table_width_twips, border=border, style=style, **tk,
                )
                label = (", ".join(_as_text(rows[idx[0]][j]) for j in by_pre)
                         if by_pre and idx else None)
                for tbl in pages_k:
                    tbl.name = value if value else f"group_{k}"
                    tbl.page_group = tbl.name
                    tbl.page_by = label
                    # both columns the page was cut on, by name, for a
                    # `{<column>}` token (the group's value only when it is a
                    # value of its own)
                    tbl.page_values = _merge_page_values(
                        by_vals, {column_names[gi]: value} if value else None)
                out_pages.extend(pages_k)
        # (each group's page, or BY value's, is a table of its own as far as
        # page_index goes: its pages 1, 2, ... as the build above numbered them)
        return out_pages

    # Stub: reshape BEFORE any index-based resolution below, through
    # stub_cols() (R .apply_stub_vars()); a cell_styles of your own follows
    # its rows through the inserted label rows.
    if spec is not None:
        from .stub import stub_cols

        n0 = len(column_names)
        column_names_pre = list(column_names)
        vars_idx = _resolve_indices(spec.vars, column_names, "stub(vars)")
        keep = [j for j in range(n0) if j not in vars_idx]
        stub_label = spec.label
        if (stub_label is None and spec.layout == "merged" and auto_header
                and auto_header[-1].kind == "labels"):
            # the vars' labels join into the stub's name (R)
            stub_label = " / ".join(str(auto_header[-1].labels[j]) for j in vars_idx)
        stubbed = stub_cols((column_names, rows), spec.vars, label=stub_label,
                            indent=spec.indent, group_summary=spec.group_summary,
                            layout=spec.layout, label_span=spec.label_span)
        column_names, rows = stubbed.column_names, stubbed.rows
        merged = spec.layout == "merged"
        if styles is not None:
            styles = [None if src is None else _stub_reindex_style(styles[src], n0, keep, merged)
                      for src in stubbed.stub_src]
        if stubbed.label_rows:
            styles = list(styles) if styles is not None else [None] * len(rows)
            for r in stubbed.label_rows:
                styles[r] = {**(styles[r] or {}), "span_row": True}
        if merged:
            # The column-indexed metadata an adapter brought (a GT table's
            # labels, alignment) keeps the non-stub columns and gains the
            # stub first; the widths describe the pre-merge columns and are
            # dropped (R .apply_stub_vars()).  `layout = "columns"` moves no
            # column, so nothing is touched there.
            dropped = [column_names_pre[j] for j in vars_idx]
            if auto_header is not None:
                auto_header = _prepend_stub_header(_reindex_header(auto_header, keep),
                                                   column_names[0])
            if gt_col_spec is not None:
                gt_col_spec = [
                    {**e, "col": e["col"] + 1} if isinstance(e.get("col"), int) else e
                    for e in _reindex_col_spec(gt_col_spec, keep, dropped) or []
                ] or None
            gt_rel_width = gt_widths_twips = None

    carry_styles = styles is not None
    if carry_styles:
        rows = [list(r) + [styles[i]] for i, r in enumerate(rows)]

    # Resolve carrier / grouping / sort columns on the (possibly reshaped) body.
    # sorted, unique, and never every column (R .resolve_drop_cols())
    drop_idx = sorted(set(_resolve_indices(drop_cols, column_names, "drop_cols")))
    if drop_idx and len(drop_idx) >= len(column_names):
        raise ValueError("`drop_cols` must leave at least one column to display.")
    if isinstance(group_col, str) and group_col not in column_names:
        raise ValueError(f"`group_col` '{group_col}' not found in the table.")
    group_idx =_resolve_index(check_col_ref(group_col, len(column_names), "`group_col`"), column_names, "group_col") if group_col is not None else None
    sort_idx = _resolve_indices(sort_by, column_names, "sort_by")
    collapse_idx = _resolve_indices(collapse_repeats, column_names, "collapse_repeats")

    if sort_idx:
        lv = coerced.levels or {}
        rows = _sort_rows(rows, sort_idx, sort_desc,
                          {j: lv[column_names[j]] for j in sort_idx
                           if j < len(column_names) and column_names[j] in lv})

    # na: the text for a missing value, in every column, body-wide and before
    # the cell-format pass -- so the aligners see it as ordinary text -- and
    # before the split, so the blanks collapse_repeats writes per page stay
    # blank (R).
    if not isinstance(na, str):
        raise ValueError(
            "`na` must be a single string -- the text printed for a missing value "
            '(e.g. "-" or "NA").  "" (the default) leaves the cell empty.'
        )
    if na:
        ncol = len(column_names)
        rows = [[na if j < ncol and (v is None or (isinstance(v, float) and v != v)) else v
                 for j, v in enumerate(r)] for r in rows]

    # Optional cell-format pass BEFORE pagination, column-by-column, so every
    # page inherits the cleaned-up cells.  `cell_format` takes precedence;
    # `align_count_pct=True` is the shorthand for the built-in "n (xx.x)"
    # realigner (see R as_rtftables()).
    from .format_count_pct import (
        apply_cell_format,
        resolve_align_count_pct,
        resolve_cell_format,
    )

    fmt = cell_format if cell_format is not None else resolve_align_count_pct(align_count_pct)
    if fmt is not None:
        arg = "cell_format" if cell_format is not None else "align_count_pct"
        fl = resolve_cell_format(fmt, len(column_names), arg)
        if fl is not None:
            rows = [list(r) for r in rows]
            apply_cell_format(rows, column_names, fl, na=na)

    # border_group (R 0.9.0): the rule under each row group's last row.  The
    # rows that end a group are found on the whole body, before it is cut
    # into pages, and marked on the cell style each row carries, so the mark
    # follows its row through the split; each page writes the rule (below).
    border_group = getattr(style, "border_group", None)
    grp_last = _group_last_rows(
        rows, border_group,
        has_groups=group_col is not None or group_by != "auto",
        g_idx=group_idx, group_by=group_by,
        by_idx=_resolve_indices(page_by, column_names) if page_by is not None else None)
    group_rule = any(grp_last)
    if group_rule:
        if not carry_styles:
            rows = [list(r) + [None] for r in rows]
            carry_styles = True
        rows = [list(r[:-1]) + [{**(r[-1] or {}), _GROUP_LAST: True}] if grp_last[i] else r
                for i, r in enumerate(rows)]
        last_wins = (getattr(style, "border_last_row", None)
                     or (border.last_row if isinstance(border, TableBorder) else None)) is not None

    # An explicit position in `blank_rows` counts rows of the WHOLE body, not
    # of each page (R #1028): resolved here, once, and carried to the pages by
    # the body rows they follow; only the separator rules are resolved per
    # page.  A blank after a page's last row stays at that page's foot.
    from .table import _resolve_blank_rows

    blank_rows, pos_items = _split_body_positions(blank_rows)
    body_pos = (sorted(set(_resolve_blank_rows(pos_items, column_names, rows)))
                if pos_items else [])

    def paginate_part(part_rows, g_idx, part_pos=()):
        def _column_page_value(page_rows, name):
            # A value split cuts the pages on its group column, so each page
            # knows its value by the column's name (R ``.column_page_value()``):
            # the page's label, when the column's first value on the page says
            # the same.  Not for an indent-detected group.
            if split != "by_value" or g_idx is None or name is None:
                return None
            for r in page_rows:
                if isinstance(r, _BlankMarker):
                    continue
                v = r[g_idx]
                if v is None or (isinstance(v, float) and v != v):
                    continue
                v = _as_text(v).strip()
                if v:
                    return {column_names[g_idx]: name} if v == name else None
            return None

        """Split one body (the whole one, or one page_by partition) into pages:
        ``(rows, name, materialised, blank spec)`` each."""
        # `group_by="auto"` is settled BEFORE any blank marker goes in: a
        # marker's empty cell would make a value-grouped column read as
        # "filled", every row its own group, and group_safe free to cut
        # anywhere (R #330).  With no group column the splits read column 0.
        split_mode = group_by
        if group_by == "auto":
            gcol = g_idx if g_idx is not None else 0
            split_mode = (_detect_group_mode([_as_text(r[gcol]) for r in part_rows])
                          if part_rows else "value")

        # count_blank_rows: every blank row that will print is materialised as
        # a marker row BEFORE the split, so it counts toward `max_rows`; each
        # page turns its markers back into blank positions (R #362).
        materialised = False
        # each row's place in this body, so a page finds the body's explicit
        # positions on it (a continuation row, added by the split, has none)
        row_place = {id(r): i for i, r in enumerate(part_rows)}
        if count_blank_rows:
            spec = _expand_between_groups(blank_rows, g_idx, split_mode)
            sep_pos, exp_pos = _split_blank_positions(spec, column_names, part_rows)
            # the explicit positions are the whole body's, 0 included (R #1028)
            exp_pos = sorted(set(exp_pos) | set(part_pos))
            part_rows, materialised = _materialize_blank_markers(part_rows, sep_pos, exp_pos)

        group_keys = _compute_group_keys(part_rows, g_idx, split_mode)
        if materialised and split_mode == "value":
            # A marker joins the group above it, so it does not break the run.
            for i in range(1, len(part_rows)):
                if isinstance(part_rows[i], _BlankMarker):
                    group_keys[i] = group_keys[i - 1]

        if callable(split):
            # Custom split hook: build a Frame, run the split, and normalise the
            # returned frames to the ``(rows, page_name)`` shape.
            from .pagination import Frame, run_split

            frames = run_split(
                split,
                Frame(column_names, part_rows),
                split_rows=split_rows,
                max_rows=max_rows,
                group_col=g_idx if group_col is None else group_col,
                group_by=group_by,
                cont_label=cont_label,
                min_group_rows=min_group_rows,
            )
            part_pages = [(f.rows, f.name) for f in frames]
        else:
            # Under count_blank_rows the page edges print rows too, so the group
            # splits count them (R #362).  A row with content only in a column
            # that is not printed (a drop_cols carrier) is blank on the page.
            ignore = set(drop_idx or ())
            if carry_styles:
                ignore.add(len(column_names))
            # A `collapse_repeats` cell that repeats the row above prints empty,
            # so a listing record's blank row, which carries its key value down
            # (R #742), still prints blank (R #859).  A listing's group is a
            # record, which has no heading to continue (R #881).
            no_cont = (collapse_record is not None and g_idx is not None
                       and column_names[g_idx] == collapse_record)
            record_idx = (column_names.index(collapse_record)
                          if collapse_record is not None and not no_cont
                          and collapse_record in column_names else None)
            if first_rows is None or first_rows >= len(part_rows):
                part_pages = _paginate(
                    part_rows, group_keys, split, split_rows, max_rows, min_group_rows,
                    cont_label, g_idx, group_mode=split_mode,
                    edge_first=count_blank_rows and blank_row_first,
                    edge_end=count_blank_rows and blank_row_end,
                    blank_ignore=ignore, blank_repeat=collapse_idx,
                    no_cont=no_cont, record_idx=record_idx,
                ) if first_rows is None else [(part_rows, None)]
            else:
                part_pages = _paginate_after_first_rows(
                    part_rows, group_keys, split, split_rows, max_rows, min_group_rows,
                    cont_label, g_idx, split_mode, first_rows,
                    count_blank_rows and blank_row_first,
                    count_blank_rows and blank_row_end, ignore,
                    collapse_record, column_names, blank_repeat=collapse_idx)
        # A page the cut left holding counted blanks and nothing else is not a
        # page: its blanks had no room where they belong (R #1028).
        if materialised and len(part_pages) > 1:
            only_blank = [bool(r) and all(isinstance(x, _BlankMarker) for x in r)
                          for r, _ in part_pages]
            if any(only_blank) and not all(only_blank):
                part_pages = [pg for pg, ob in zip(part_pages, only_blank, strict=True)
                              if not ob]
        # Per-page blank spec: R inserts NO blank rows unless `blank_rows` asks
        # for them -- setting `group_col` alone must not add separators.
        pblank = _expand_between_groups(blank_rows, g_idx, group_by)

        def page_blank(r):
            # the body's explicit positions that land on this page, as the
            # page's own (BEFORE_FIRST, or after its 0-based row k)
            if materialised or not part_pos:
                return pblank
            local = _body_blanks_local(part_pos, [row_place.get(id(x)) for x in r])
            if not local:
                return pblank
            from .blank_rows import BEFORE_FIRST

            extra = [BEFORE_FIRST if q == 0 else q - 1 for q in local]
            if pblank is None:
                return extra
            # the rules stay top-level items, so each is still trimmed to the
            # page's interior
            rules = list(pblank) if isinstance(pblank, (list, tuple)) else [pblank]
            return [*rules, *extra]

        # (the last element: which page of its table it is, 1, 2, ...)
        return [(r, nm, materialised, page_blank(r), None, None, k, _column_page_value(r, nm))
                for k, (r, nm) in enumerate(part_pages, start=1)]

    if page_by is None:
        pages = paginate_part(rows, group_idx, body_pos)
    else:
        # page_by: the OUTER level (R .paginate_by_page()).  Each partition goes
        # through the same split; the group column defaults to the first column
        # the key does not occupy (the BY column itself has no structure).
        by_idx = _resolve_indices(page_by, column_names)
        g_idx = group_idx
        if g_idx is None:
            g_idx = next((j for j in range(len(column_names)) if j not in by_idx), None)
        collected, grp, by = [], [], []
        by_val = []
        for part_idx, label, vals in _page_by_runs(rows, by_idx, column_names):
            # the whole body's positions, sliced into the partition's own
            part_pos = _body_blanks_local(body_pos, part_idx)
            for page in paginate_part([rows[i] for i in part_idx], g_idx, part_pos):
                collected.append(page)
                grp.append(page[1] if page[1] else None)
                by.append(label)
                by_val.append(vals)
        pages = _order_and_name_pages(collected, grp, by, by_val)
    if not pages:
        # An empty body is one empty page, whatever the split (R
        # test-cov-paginate.R: group_safe / by_value / page_by).
        pages = [(rows, None, False, None, None, None, 1, None)]

    # auto_width: measure the WHOLE table once (all pages share the widths, so
    # paginated pages line up).  Carrier columns are dropped from the printed
    # body, so measure the printed shape.
    auto_width_twips = None
    if auto_width and not (
        "column_widths_twips" in table_kwargs or "col_rel_width" in table_kwargs
    ):
        from .text_width import auto_col_widths

        measured_names, measured_rows = column_names, rows
        if drop_idx:
            keep = [i for i in range(len(column_names)) if i not in set(drop_idx)]
            measured_names = [column_names[i] for i in keep]
            measured_rows = [[r[i] for i in keep] for r in rows]
        header_labels = table_kwargs.get("col_header", coerced.auto_header)

        # The budget is the table's total width, resolved the way rtftable()
        # resolves it: absolute first, then a percentage of the writable width
        # (R #382).  Reading only `table_width_twips` here made auto_width deaf
        # to `table_width_pct`.
        width_budget = _resolve_total_width_twips(table_width_twips, table_kwargs)
        if width_budget is None:
            # No explicit budget: keep natural widths, but cap the total at the
            # default writable page width so a wide table still fits (as in R).
            natural = auto_col_widths(
                (measured_names, measured_rows), col_header=header_labels
            )
            if sum(natural) > _DEFAULT_WRITABLE_TWIPS:
                width_budget = _DEFAULT_WRITABLE_TWIPS
        # protect_cols=[0] keeps the stub / row-label column at its natural
        # width so only the data columns absorb the scaling, matching R's
        # `protect_cols = 1L`.
        auto_width_twips = auto_col_widths(
            (measured_names, measured_rows),
            col_header=header_labels,
            table_width_twips=width_budget,
            protect_cols=[0],
        )

    # An absolute total width is a table setting, not an auto-sizing one
    # (R #382): forward it so `as_rtftables(table_width_twips=)` means what
    # `rtftable(table_width_twips=)` means.
    if table_width_twips is not None and "table_width_twips" not in table_kwargs:
        table_kwargs = dict(table_kwargs, table_width_twips=int(table_width_twips))

    out: list[RtfTable] = []
    for (page_rows, page_name, materialised, page_blank, page_group, page_by_key,
         page_index, page_values) in pages:
        if materialised:
            # The blanks were counted by the split: read them off the markers.
            page_rows, blank_positions = _collapse_blank_markers(
                page_rows, blank_row_first, blank_row_end, top_explicit=page_index == 1)
        else:
            # Resolve blank positions on the FULL page body (index-stable even
            # when the grouping column is later dropped) into plain positions.
            # A continuation row ("B (Cont.)") opens the group it continues, so a
            # blank between groups must not read a group change between it and
            # B's rows: it is given B's value while the blanks are placed (R #824).
            cidx = group_idx if group_idx is not None else 0
            cont_fix = None
            if (cont_label and len(page_rows) >= 2 and cidx < len(page_rows[0])
                    and isinstance(page_rows[0][cidx], str)
                    and isinstance(page_rows[1][cidx], str)
                    and page_rows[0][cidx] == page_rows[1][cidx] + cont_label):
                cont_fix = page_rows[0][cidx]
                page_rows = [list(page_rows[0]), *page_rows[1:]]
                page_rows[0][cidx] = page_rows[1][cidx]
            blank_positions = _resolve_pagewise_blanks(page_blank, column_names, page_rows)
            if cont_fix is not None:
                page_rows[0][cidx] = cont_fix
            if blank_row_first:
                blank_positions = sorted(set(blank_positions) | {0})
            if blank_row_end:
                blank_positions = sorted(set(blank_positions) | {len(page_rows)})
        if collapse_idx:
            prows = _collapse_page(page_rows, collapse_idx, collapse_record, column_names,
                                   group_idx, cont_label)
        else:
            prows = [list(r) for r in page_rows]

        # Split the trailing cell-style element back off each row.
        page_cell_styles = None
        if carry_styles:
            page_cell_styles = [r[-1] for r in prows]
            prows = [r[:-1] for r in prows]
            if drop_idx:
                # the styles' per-column vectors lose the dropped columns too
                kept = [j for j in range(len(column_names)) if j not in set(drop_idx)]
                page_cell_styles = [
                    None if cs is None else {
                        k: [v[j] for j in kept] if isinstance(v, list) and len(v) == len(column_names) else v
                        for k, v in cs.items()}
                    for cs in page_cell_styles]

        # Drop carrier columns from the printed body + reindex the header.
        if drop_idx:
            prows, printed_names, printed_header = _drop_columns(
                prows, column_names, auto_header, drop_idx
            )
        else:
            printed_names, printed_header = column_names, auto_header

        # col_header: the AUTO (adapter-derived) header travels with the body
        # through the drop / stub reindexing.  A USER-supplied `col_header` is
        # instead applied AFTER the table is built, against the FINAL printed
        # columns (via set_col_header()), as R does -- which also means the
        # table is built without a header as far as its border is concerned.
        col_header = printed_header if printed_header is not None else None
        kwargs = dict(table_kwargs)
        user_col_header = kwargs.pop("col_header", None)
        if col_header is not None and user_col_header is None:
            kwargs["col_header"] = col_header
        # col_spec: per-column deep merge, your fields win (R .merge_col_spec)
        if gt_col_spec is not None:
            kwargs["col_spec"] = _merge_col_spec(kwargs.get("col_spec"), gt_col_spec)
        if gt_rel_width is not None and "col_rel_width" not in kwargs:
            kwargs["col_rel_width"] = gt_rel_width
        if listing_meta is not None:
            kwargs["col_rel_width"] = listing_meta["col_rel_width"]
        if gt_widths_twips is not None and "column_widths_twips" not in kwargs:
            kwargs["column_widths_twips"] = gt_widths_twips
        # Every position-indexed argument addresses the columns BEFORE the
        # drop and loses the dropped ones (R .apply_col_drop()).
        if drop_idx:
            kwargs = _drop_positional_args(kwargs, column_names, drop_idx)
        if group_rule and page_cell_styles is not None:
            page_cell_styles = _add_group_borders(page_cell_styles, border_group,
                                                  len(printed_names), last_wins)
            if all(cs is None for cs in page_cell_styles):
                page_cell_styles = None
        if page_cell_styles is not None and "cell_styles" not in kwargs:
            kwargs["cell_styles"] = page_cell_styles

        # auto_width sizes columns to their widest content.  The widths are
        # computed once on the FULL table (below) and reused for every page, so
        # paginated pages stay aligned.  Explicit widths always win.
        if (
            auto_width_twips is not None
            and "column_widths_twips" not in kwargs
            and "col_rel_width" not in kwargs
        ):
            if len(auto_width_twips) == len(printed_names):
                kwargs["column_widths_twips"] = list(auto_width_twips)

        tbl = rtftable(
            (printed_names, prows),
            border=border,
            _blank_positions=blank_positions or None,
            **kwargs,
        )
        if user_col_header is not None:
            from .post_hoc import set_col_header

            tbl = set_col_header(tbl, user_col_header)
        if titles is not None:
            tbl.titles = titles
        if footnotes is not None:
            tbl.footnotes = footnotes
        if page_name is not None:  # a page_by key may be "" (R)
            tbl.name = page_name
        # a value split's page is a group page: the outer page axis
        # paginate_cols(order=) sorts on (R #824)
        if page_group is None and isinstance(split, str) and split == "by_value" and page_name:
            page_group = page_name
        tbl.page_group = page_group
        tbl.page_by = page_by_key
        tbl.page_index = page_index
        tbl.page_values = page_values
        out.append(tbl)
    return out


def _drop_columns(rows, names, header, drop_idx):
    keep = [j for j in range(len(names)) if j not in drop_idx]
    new_names = [names[j] for j in keep]
    new_rows = [[r[j] for j in keep] for r in rows]
    new_header = _reindex_header(header, keep) if header is not None else None
    return new_rows, new_names, new_header


def _reindex_header(header, keep):
    remap = {old: new for new, old in enumerate(keep)}
    out = []
    for row in header:
        if row.kind == "labels":
            out.append(HeaderRow(kind="labels", labels=[row.labels[j] for j in keep]))
        else:
            spans = []
            for sp in row.spans:
                covered = [j for j in range(sp.start, sp.end + 1) if j in remap]
                if covered:
                    spans.append(
                        replace(sp, start=remap[covered[0]], end=remap[covered[-1]])
                    )
            out.append(HeaderRow(kind="spanning", spans=spans))
    return out


def _prepend_stub_header(header, stub_label):
    """Header rows after a merged stub: the stub takes the first column, its
    label on the leaf (last) row and blank above; every span shifts right
    (R .prepend_stub_header())."""
    out = []
    for i, row in enumerate(header):
        lab = stub_label if i == len(header) - 1 else ""
        if row.kind == "labels":
            out.append(HeaderRow(kind="labels", labels=[lab] + list(row.labels)))
        else:
            spans = [replace(sp, start=sp.start + 1, end=sp.end + 1) for sp in row.spans]
            # on a labels row promoted to cells the lead cell is promoted too,
            # so it follows the stub column's header styling (R #1041)
            promoted = bool(row.spans) and all(getattr(c, "promoted", False) for c in row.spans)
            out.append(HeaderRow(kind="spanning",
                                 spans=[SpanCell(0, 0, lab, promoted=promoted)] + spans))
    return out


def _reindex_col_spec(col_spec, keep, drop_names):
    """col_spec entries on the kept columns: an entry on a removed column goes,
    an integer ``col`` moves to its new position, a name stays
    (R .reindex_col_spec())."""
    remap = {old: new for new, old in enumerate(keep)}
    out = []
    for e in col_spec:
        col = e.get("col") if isinstance(e, dict) else None
        if col is None:
            out.append(e)
        elif isinstance(col, str):
            if col not in drop_names:
                out.append(e)
        elif int(col) in remap:
            out.append({**e, "col": remap[int(col)]})
    return out or None


def _merge_col_spec(user, adapter):
    """Per-column merge of col_spec lists: yours wins for any field it sets,
    the rest falls back to the adapter's entry for the same ``col``
    (R .merge_col_spec())."""
    if user is None:
        return adapter
    if adapter is None:
        return user

    def key(e):
        return "" if e.get("col") is None else f"col:{e['col']}"

    merged: dict[str, dict] = {}
    for e in adapter:
        merged[key(e)] = dict(e)
    for e in user:
        k = key(e)
        if k in merged:
            merged[k].update({f: v for f, v in e.items() if f != "col"})
        else:
            merged[k] = dict(e)
    return list(merged.values())


def _drop_positional_args(kwargs, names, drop_idx):
    """The position-indexed rtftable() arguments on the columns left after
    ``drop_cols`` (R .apply_col_drop()): length-n vectors lose the dropped
    entries, col_spec / row_title positions move, names survive."""
    n0 = len(names)
    keep = [j for j in range(n0) if j not in set(drop_idx)]
    remap = {old: new for new, old in enumerate(keep)}
    drop_names = [names[j] for j in drop_idx]
    out = dict(kwargs)
    for k in ("col_rel_width", "column_widths_twips", "col_header_align"):
        v = out.get(k)
        if isinstance(v, (list, tuple)) and len(v) == n0:
            out[k] = [v[j] for j in keep]
    if out.get("col_spec") is not None:
        out["col_spec"] = _reindex_col_spec(out["col_spec"], keep, drop_names)
    rt = out.get("row_title")
    if rt is not None:
        refs = rt if isinstance(rt, (list, tuple)) else [rt]
        refs = [r if isinstance(r, str) else remap[int(r)] for r in refs
                if (r not in drop_names if isinstance(r, str) else int(r) in remap)]
        out["row_title"] = refs or None
    cs = out.get("cell_styles")
    if cs is not None:
        out["cell_styles"] = [
            {k: [v[j] for j in keep] if isinstance(v, list) and len(v) == n0 else v
             for k, v in r.items()} if isinstance(r, dict) else r
            for r in cs]
    return out


def as_rtftable(x, *, read_meta=True, border="tfl", **kwargs) -> RtfTable:
    """Convert a single table input to one :class:`RtfTable` (no pagination).

    A convenience wrapper over :func:`as_rtftables` with ``split="none"`` that
    returns the single page.
    """
    pages = as_rtftables(x, read_meta=read_meta, split="none", border=border, **kwargs)
    if len(pages) != 1:
        raise ValueError(
            f"as_rtftable() produced {len(pages)} pages; use as_rtftables()."
        )
    return pages[0]

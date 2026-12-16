"""Pagination strategy factories and the custom ``split=`` hook.

Ported from ``R/paginate.R``.  The built-in page-splitting strategies are
exposed as reusable *factory functions* (:func:`page_split_none`,
:func:`page_split_rows`, :func:`page_split_by_value`,
:func:`page_split_group_safe`, :func:`page_split_group_force`) on the same
footing as a hand-written custom splitter.

The ``split=`` contract
-----------------------

A *split function* takes a single :class:`Frame` and returns a **list of
:class:`Frame`** -- one per page.  A page's :attr:`Frame.name` becomes the page
name (a group value, used e.g. for section naming).  ``as_rtftables(split=...)``
accepts either a built-in string (``"none"``, ``"rows"``, ``"by_value"``,
``"group_safe"``, ``"group_force"``) or such a callable.  A callable that
returns something other than a list of :class:`Frame` raises
:class:`PaginationError`.
"""

from __future__ import annotations

import numbers
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


class PaginationError(ValueError):
    """Raised when a custom ``split=`` callable returns an invalid value."""


@dataclass
class Frame:
    """One rectangular page of data passed through the pagination hook.

    Args:
        column_names: Column names.
        rows: A list of rows (each a list of cell values).
        name: Optional page name (a group value, for ``page_split_by_value``).
        blank_rows: Optional blank-row positions (as attached by
            :func:`set_blank_rows`), consumed by :func:`~rtfreporter.rtftable`.
    """

    column_names: list[str]
    rows: list[list] = field(default_factory=list)
    name: str | None = None
    blank_rows: list | None = None
    #: From :func:`~rtfreporter.stub_cols`: each row's source row (``None`` for
    #: an inserted label row), and the rows to render as one spanning cell.
    stub_src: list | None = None
    label_rows: list | None = None
    #: From :func:`~rtfreporter.build_listing`: the resolved listing spec, and
    #: each printed column's whole (unwrapped) value by record.
    listing: object = None
    listing_values: dict | None = None


def as_frame(x) -> Frame:
    """Coerce a supported input to a :class:`Frame`.

    Accepts a :class:`Frame`, a ``(column_names, rows)`` pair, a dict of
    columns, a list of row dicts, or a pandas/polars DataFrame.
    """
    if isinstance(x, Frame):
        return x
    from .table import _coerce_data

    names, rows = _coerce_data(x)
    return Frame(column_names=names, rows=[list(r) for r in rows])


def _resolve_group(group_col, names: list[str]) -> int:
    """Resolve a group column (name / 0-based index / ``None`` = column 0)."""
    if group_col is None:
        return 0
    if isinstance(group_col, str) and group_col not in names:
        raise ValueError(f"`group_col` '{group_col}' not found in the table.")
    from .adapters import _resolve_indices

    return _resolve_indices([group_col], names, "group_col")[0]


def _frames_from_pages(frame: Frame, pages) -> list[Frame]:
    return [Frame(frame.column_names, rows, name) for rows, name in pages]


# -- Pagination strategy factories -------------------------------------------


def _split_none() -> Callable[[Frame], list[Frame]]:
    """The ``"none"`` strategy: the whole frame on one page."""

    def f(frame: Frame) -> list[Frame]:
        return [Frame(frame.column_names, list(frame.rows), frame.name)]

    return f


def _split_rows(split_rows=None, max_rows: int | None = None) -> Callable[[Frame], list[Frame]]:
    """The ``"rows"`` strategy: cut at explicit positions or a page size.

    Args:
        split_rows: 0-based **cut positions** -- a single position or a list.
            This is not a page size: on 10 rows ``split_rows=4`` gives pages of
            4 and 6, as in R.
        max_rows: A fixed page size, used when ``split_rows`` is not given.
    """

    def f(frame: Frame) -> list[Frame]:
        if split_rows is None and not max_rows:
            raise PaginationError(
                "`split_rows` (cut positions) or `max_rows` (page size) is "
                "required for row pagination."
            )
        from .adapters import _paginate

        pages = _paginate(
            frame.rows, [None] * len(frame.rows), "rows", split_rows, max_rows, 2,
            " (Cont.)", None,
        )
        return _frames_from_pages(frame, pages)

    return f


def _split_by_value(
    group_col=None,
    max_rows: int | None = None,
    min_group_rows: int = 2,
    cont_label: str = " (Cont.)",
    group_by: str = "auto",
) -> Callable[[Frame], list[Frame]]:
    """The ``"by_value"`` strategy: each distinct ``group_col`` value on its own page."""

    def f(frame: Frame) -> list[Frame]:
        gidx = _resolve_group(group_col, frame.column_names)
        from .adapters import _compute_group_keys, _paginate, _resolve_group_mode

        gkeys = _compute_group_keys(frame.rows, gidx, group_by)

        pages = _paginate(
            frame.rows, gkeys, "by_value", None, max_rows, min_group_rows,
            cont_label, gidx, group_mode=_resolve_group_mode(frame.rows, gidx, group_by),
        )
        return _frames_from_pages(frame, pages)

    return f


def _split_group_safe(
    max_rows: int | None = None,
    group_col=None,
    min_group_rows: int = 2,
    cont_label: str = " (Cont.)",
    group_by: str = "auto",
) -> Callable[[Frame], list[Frame]]:
    """The ``"group_safe"`` strategy: whole groups per page, never splitting one."""
    return _group_factory(max_rows, group_col, min_group_rows, cont_label, group_by,
                          "group_safe")


def _split_group_force(
    max_rows: int | None = None,
    group_col=None,
    min_group_rows: int = 2,
    cont_label: str = " (Cont.)",
    group_by: str = "auto",
) -> Callable[[Frame], list[Frame]]:
    """The ``"group_force"`` strategy: cut every ``max_rows`` rows wherever that falls."""
    return _group_factory(max_rows, group_col, min_group_rows, cont_label, group_by,
                          "group_force")


def _group_factory(max_rows, group_col, min_group_rows, cont_label, group_by, split):
    def f(frame: Frame) -> list[Frame]:
        if max_rows is None:
            raise PaginationError(f"`max_rows` is required for {split} pagination.")
        gidx = _resolve_group(group_col, frame.column_names)
        from .adapters import _compute_group_keys, _paginate

        gkeys = _compute_group_keys(frame.rows, gidx, group_by)

        pages = _paginate(
            frame.rows, gkeys, split, None, max_rows, min_group_rows, cont_label, gidx,
            group_mode=None if group_by == "auto" else group_by,
        )
        return _frames_from_pages(frame, pages)

    return f


# The built-in strategies, by name.  They used to be exported as
# ``page_split_*()`` factories; R retired those (#334) because a factory carried
# its own ``group_col`` and could disagree with the top-level one.  A strategy
# is named and its settings are ordinary arguments alongside it; the
# custom-function escape hatch (``split=<callable>``) is unchanged.
_STRING_FACTORIES = {
    "none": lambda **kw: _split_none(),
    "rows": lambda split_rows=None, max_rows=None, **kw: _split_rows(
        split_rows=split_rows, max_rows=max_rows),
    "by_value": lambda group_col=None, max_rows=None, min_group_rows=2,
    cont_label=" (Cont.)", group_by="auto", **kw: _split_by_value(
        group_col=group_col, max_rows=max_rows, min_group_rows=min_group_rows,
        cont_label=cont_label, group_by=group_by),
    "group_safe": lambda max_rows=None, group_col=None, min_group_rows=2,
    cont_label=" (Cont.)", group_by="auto", **kw: _split_group_safe(
        max_rows=max_rows, group_col=group_col, min_group_rows=min_group_rows,
        cont_label=cont_label, group_by=group_by),
    "group_force": lambda max_rows=None, group_col=None, min_group_rows=2,
    cont_label=" (Cont.)", group_by="auto", **kw: _split_group_force(
        max_rows=max_rows, group_col=group_col, min_group_rows=min_group_rows,
        cont_label=cont_label, group_by=group_by),
}


def resolve_split(split, **ctx) -> Callable[[Frame], list[Frame]]:
    """Resolve a ``split=`` value (a string or a callable) to a split function.

    Strings map to the matching built-in factory, seeded with the ``ctx``
    call-time defaults (``max_rows`` / ``group_col`` / ...).  A callable is
    returned unchanged (the custom-split hook).
    """
    if callable(split):
        return split
    if isinstance(split, str):
        try:
            factory = _STRING_FACTORIES[split]
        except KeyError:
            raise ValueError(f"Unknown split strategy {split!r}.") from None
        return factory(**ctx)
    raise TypeError("`split` must be a strategy name or a split callable.")


def _custom_split_args(fn, ctx: dict) -> dict:
    """The documented arguments R hands a custom split (``max_rows``,
    ``group_col``, ``group_by``, ``cont_label``, ``min_group_rows``), as the
    keyword arguments ``fn`` takes (all of them with ``**kwargs``)."""
    import inspect

    names = ("max_rows", "group_col", "group_by", "cont_label", "min_group_rows")
    try:
        params = inspect.signature(fn).parameters.values()
    except (TypeError, ValueError):
        return {}
    if any(p.kind is p.VAR_KEYWORD for p in params):
        return {k: ctx.get(k) for k in names}
    takes = {p.name for p in params
             if p.kind in (p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY)}
    return {k: ctx.get(k) for k in names if k in takes}


def run_split(split, frame: Frame, **ctx) -> list[Frame]:
    """Resolve and apply a split, validating a custom callable's return value.

    A custom split is called with the frame and, as keyword arguments, those
    of R's documented arguments it takes (``max_rows``, ``group_col``,
    ``group_by``, ``cont_label``, ``min_group_rows``).  It returns a
    non-empty list of :class:`Frame` -- or a dict of them, whose keys name
    the pages (R's named list).
    """
    fn = resolve_split(split, **ctx)
    if not callable(split):
        return fn(frame)
    result = fn(frame, **_custom_split_args(fn, ctx))
    msg = "A custom `split` function must return a non-empty list of Frame objects."
    names = None
    if isinstance(result, dict):
        names, result = [str(k) for k in result], list(result.values())
    if not isinstance(result, (list, tuple)) or not result:
        raise PaginationError(f"{msg} Got {type(result).__name__}.")
    out: list[Frame] = []
    for i, item in enumerate(result):
        if not isinstance(item, Frame):
            raise PaginationError(f"{msg} Got a {type(item).__name__}.")
        if names is not None:
            item = Frame(item.column_names, item.rows, names[i], item.blank_rows)
        out.append(item)
    return out


# -- Continuation-label helper -----------------------------------------------


def add_cont_label(data: Frame, label: str | None = None, cont_label: str = " (Cont.)",
                   col=0) -> Frame:
    """Prepend a continuation-label row to ``data`` (mirrors R ``add_cont_label()``).

    Args:
        data: The :class:`Frame` (or any :func:`as_frame` input) to prepend to.
        label: The group label; the inserted cell reads ``label + cont_label``.
        cont_label: The continuation suffix (default ``" (Cont.)"``).
        col: The 0-based column (or name) that carries the label (default 0).
    """
    chunk = as_frame(data)
    if not isinstance(label, str):
        raise TypeError("`label` must be a single string.")
    names = chunk.column_names
    if isinstance(col, str):
        if col not in names:
            raise ValueError(f"`col` '{col}' not found in `data`.")
        j = names.index(col)
    else:
        j = int(col)
        if not 0 <= j < len(names):
            raise ValueError(f"`col` index {j} out of range (0..{len(names) - 1}).")
    # R: "" in a character column, NA in any other (a column with no value
    # to tell by is taken as character)
    def _blank(k):
        vals = [r[k] for r in chunk.rows if r[k] is not None]
        return "" if all(isinstance(v, str) for v in vals) else None

    cont_row: list[Any] = [_blank(k) for k in range(len(chunk.column_names))]
    cont_row[j] = f"{label}{cont_label}"
    return Frame(
        chunk.column_names,
        [cont_row] + [list(r) for r in chunk.rows],
        chunk.name,
    )


# -- set_blank_rows() ---------------------------------------------------------


def set_blank_rows(
    data,
    blank_rows=None,
    blank_row_first: bool = False,
    blank_row_end: bool = False,
    group_col=None,
    group_by: str = "auto",
) -> Frame:
    """Resolve a blank-row spec and attach the positions to a frame.

    Mirrors R's ``set_blank_rows()``: resolves ``blank_rows`` (the same spec
    :func:`~rtfreporter.rtftable` accepts, plus the string ``"between_groups"``)
    into 0-based positions and stores them on the returned
    :class:`Frame`'s :attr:`~Frame.blank_rows`, so
    ``rtftable(set_blank_rows(data, ...))`` picks them up automatically.

    Args:
        data: A ``(column_names, rows)`` pair, dict, list of row dicts,
            DataFrame, or :class:`Frame`.
        blank_rows: ``None``; a 0-based ``int`` / sentinel / list of them;
            ``"between_groups"`` (a blank at every group-value change); or a
            :func:`~rtfreporter.blank_rows_by_change` /
            :func:`~rtfreporter.blank_rows_by_rule` spec.
        blank_row_first, blank_row_end: Also add a blank at the top / bottom.
        group_col: Group column (name / 0-based index) for ``"between_groups"``;
            ``None`` uses column 0.
        group_by: Group detection -- ``"auto"``, ``"value"``, ``"indent"`` or
            ``"filled"``, as in :func:`~rtfreporter.as_rtftables`.

    Returns:
        A :class:`Frame` with :attr:`~Frame.blank_rows` set (``None`` when the
        resolved position set is empty).
    """
    from ._rtext import match_arg
    from .blank_rows import BEFORE_FIRST, BlankRowsByChange, BlankRowsByRule
    from .table import _resolve_blank_rows

    # R's choices, in R's order (its message lists them so)
    group_by = match_arg(group_by, ("auto", "indent", "value", "filled"), "group_by")
    frame = as_frame(data)
    names, rows = frame.column_names, frame.rows
    nrows = len(rows)

    def is_spec_obj(s):
        return isinstance(s, (BlankRowsByChange, BlankRowsByRule))

    from ._rtext import as_list, is_vector

    items = as_list(blank_rows) if is_vector(blank_rows) else [blank_rows]
    internal: set[int] = set()
    for it in items:
        if it is None:
            continue
        if isinstance(it, str):
            if it != "between_groups":
                raise ValueError(f"Unrecognised blank_rows string {it!r}.")
            gidx = _resolve_group(group_col, names)
            from .blank_rows import blank_rows_by_change

            # "between_groups" blanks the transitions only -- not before the
            # first row or after the last, which blank_rows_by_change() adds by
            # default.  Verified against R: A,A,B,B -> [2].
            internal.update(
                blank_rows_by_change(
                    gidx, group_by=group_by,
                    include_before_first=False, include_after_last=False,
                ).positions(names, rows)
            )
        elif is_spec_obj(it):
            # A separator, so the page-edge rule applies: it may only sit
            # BETWEEN rows (R #332).  "between_groups" above gets this by
            # construction; here it has to be said.
            from .adapters import _trim_page_edges

            internal.update(_trim_page_edges(_resolve_blank_rows(it, names, rows), nrows))
        else:
            # A position past the table is dropped here, as R's
            # set_blank_rows() clips (rtftable() itself errors on one).
            if isinstance(it, numbers.Integral) and not isinstance(it, bool) and it >= nrows:
                continue
            if is_vector(it):
                it = [x for x in as_list(it) if x is not None and not (
                    isinstance(x, numbers.Integral) and not isinstance(x, bool)
                    and x >= nrows)]
            internal.update(_resolve_blank_rows(it, names, rows))
    if blank_row_first:
        internal.add(0)
    if blank_row_end:
        internal.add(nrows)

    pos = sorted(p for p in internal if 0 <= p <= nrows)
    # Convert internal positions (p = before data row p) back to the public
    # convention rtftable() understands: BEFORE_FIRST for the top, else i-1.
    public = [BEFORE_FIRST if p == 0 else p - 1 for p in pos]
    frame.blank_rows = public or None
    return frame

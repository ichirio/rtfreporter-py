"""Post-hoc styling verbs for :class:`~rtfreporter.table.RtfTable`.

Ported from ``R/style_verbs.R``.  Each verb returns a **modified copy** of the
table, leaving the original untouched, so they compose cleanly::

    tbl2 = style_header(style_body(tbl, bold=True), align="center")

Borders **merge side by side**: a second call adds to the first instead of
replacing it, which is where layering happens (R #348).
"""

from __future__ import annotations

import numbers
import re
import warnings
from dataclasses import replace

from ._rtext import as_list, check_col_ref, is_logical, is_vector
from .borders import (
    TABLE_BORDER_ZONES,
    Border,
    TableBorder,
    merge_border,
    warn_old_edge_reading,
)
from .table import HeaderRow, RtfTable, SpanCell

_BODY_FIELDS = ("align", "bold", "italic", "underline", "indent_twips", "color",
                "background", "border")
_HEADER_FIELDS = ("header_align", "header_bold", "header_italic", "header_background",
                  "header_color")


def _col_indices(tbl: RtfTable, cols, verb: str = "style_cols") -> list[int]:
    """``cols`` (names / 0-based positions / None = all) as positions, with R's
    messages (R ``.style_resolve_cols()``)."""
    if cols is None:
        return list(range(tbl.ncols))
    cols = as_list(cols) if is_vector(cols) else [cols]
    arg = f"{verb}(cols)"
    out = []
    for c in cols:
        c = check_col_ref(c, tbl.ncols, f"`{arg}`")
        if isinstance(c, str):
            if c not in tbl.column_names:
                raise ValueError(f"`{arg}` column '{c}' not found in the table.")
            out.append(tbl.column_names.index(c))
        else:
            if c < 0 or c >= tbl.ncols:
                raise ValueError(f"`{arg}` index {c} out of range (0..{tbl.ncols - 1}).")
            out.append(c)
    return out


def _check_border(b, verb: str) -> None:
    if b is not None and not isinstance(b, Border):
        raise TypeError(f"`{verb}(border = )` must be an rtf_border() object.")


def _map_pages(x, fun, verb: str, **kw):
    """The list half of a style verb (R ``.style_map_pages()``): every element
    must be a table, and the verb is mapped over the pages."""
    for k, p in enumerate(x):
        if not isinstance(p, RtfTable):
            raise TypeError(
                f"`{verb}()` on a list expects every element to be an rtftable (as "
                f"returned by as_rtftables()); element {k + 1} is "
                f"'{type(p).__name__}'.")
    return [fun(p, **kw) for p in x]


_HEX6 = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _check_color(v, arg: str, verb: str) -> str:
    """A text colour: one ``"#RRGGBB"`` (R ``.style_check_color()``)."""
    if not isinstance(v, str) or not _HEX6.match(v):
        raise ValueError(f'`{verb}({arg} = )` must be NULL or a 6-digit hex colour '
                         'such as "#7F7F7F".')
    return v


def _fill_color(v, arg: str, verb: str):
    """A fill colour (R ``.style_fill_color()``): an unknown one is not drawn
    and warns; ``""`` and NaN are not drawn, silently.  Returns ``None`` when
    nothing is to be set."""
    if isinstance(v, float) and v != v:
        return v
    if isinstance(v, str) and v == "":
        return v
    if not isinstance(v, str) or not _HEX6.match(v):
        shown = f'"{v}"' if isinstance(v, str) else "this value"
        warnings.warn(f'`{verb}({arg} = )`: {shown} is not a 6-digit hex colour such '
                      'as "#7F7F7F", so it is not drawn.', stacklevel=3)
        return None
    return v


def style_cols(x, cols=None, align=None, bold=None, italic=None, underline=None,
               indent_twips=None, color=None, background=None, border=None,
               header_align=None, header_bold=None, header_italic=None,
               header_background=None, header_color=None):
    """Return a copy with per-column *body* and/or *header* styling updated
    (R ``style_cols()``).

    Args:
        x: An :class:`RtfTable`, or a list of pages (each page is styled).
        cols: Column index/name, a list of them, or ``None`` for every column.
        align: Body alignment, ``"left"``, ``"center"`` or ``"right"``.
        bold, italic, underline: Body text decoration, ``True`` / ``False``.
        indent_twips: Left indent (twips) of the column's body cells.
        color: Body text colour, ``"#RRGGBB"``.
        background: Body cell fill, ``"#RRGGBB"``.  Anything else is not drawn
            and warns.
        border: An :func:`~rtfreporter.rtf_border`, merged side by side onto
            the column's existing one.
        header_align, header_bold, header_italic: Header-label styling for the
            selected columns.
        header_background: Fill colour of the selected columns' **header**
            cells, ``"#RRGGBB"``, kept apart from ``background``.
        header_color: Text colour of the selected columns' **header** labels,
            ``"#RRGGBB"``, kept apart from ``color``.
    """
    kw = dict(cols=cols, align=align, bold=bold, italic=italic, underline=underline,
              indent_twips=indent_twips, color=color, background=background,
              border=border, header_align=header_align, header_bold=header_bold,
              header_italic=header_italic, header_background=header_background,
              header_color=header_color)
    if isinstance(x, (list, tuple)):
        return _map_pages(x, style_cols, "style_cols", **kw)
    cols_idx = _col_indices(x, cols, "style_cols")
    if align is not None:
        _check_align(align, "style_cols")
    if header_align is not None:
        _check_align(header_align, "style_cols", "header_align")
    if border is not None and not isinstance(border, Border):
        raise TypeError("`style_cols(border = )` must be an rtf_border() object.")
    for arg in ("bold", "italic", "underline", "header_bold", "header_italic"):
        if kw[arg] is not None:
            _check_flag(kw[arg], arg, "style_cols")
    for arg in ("color", "header_color"):
        if kw[arg] is not None:
            _check_color(kw[arg], arg, "style_cols")
    for arg in ("background", "header_background"):
        if kw[arg] is not None:
            kw[arg] = _fill_color(kw[arg], arg, "style_cols")
    out = x.copy()
    for idx in cols_idx:
        new = {k: v for k, v in kw.items() if k != "cols" and v is not None}
        if "indent_twips" in new:
            new["indent_twips"] = int(new["indent_twips"])
        if "border" in new:
            new["border"] = merge_border(out.col_spec[idx].border, new["border"])
        out.col_spec[idx] = replace(out.col_spec[idx], **new)
    if out.col_header:
        out.col_header = _sync_promoted(out.col_header, cols_idx, header_align,
                                        header_bold, header_italic)
    if out.col_header_list is not None:
        out.col_header_list = [_sync_promoted(h, cols_idx, header_align, header_bold,
                                              header_italic) if h else h
                               for h in out.col_header_list]
    return out


def _check_flag(v, arg: str, verb: str):
    if not is_logical(v):
        raise ValueError(f"`{verb}({arg} = )` must be TRUE or FALSE.")
    return bool(v)


def _check_align(a, verb: str, arg: str = "align"):
    if a not in ("left", "center", "right"):
        raise ValueError(f'`{verb}({arg} = )` must be "left", "center", or "right".')
    return a


def _body_frame(tbl: RtfTable):
    """The table's body as a frame for a ``rows=`` function: a pandas
    DataFrame when pandas is installed, else a dict of column lists."""
    try:
        import pandas as pd
    except ImportError:  # pragma: no cover - depends on the install
        return {c: [r[j] if j < len(r) else None for r in tbl.rows]
                for j, c in enumerate(tbl.column_names)}
    df = pd.DataFrame([list(r) for r in tbl.rows], columns=range(tbl.ncols))
    df.columns = list(tbl.column_names)
    return df


def _frame_rows(tbl: RtfTable, fn, verb: str) -> list[int] | None:
    """R's form of ``rows=``: a function called once with the whole body,
    returning one bool per row (a missing value is not picked, as R's
    ``NA``).  ``None`` when ``fn`` is not one -- it fails on the frame or
    returns a single value -- so it is then called per row."""
    n = tbl.nrows
    try:
        v = fn(_body_frame(tbl))
    except Exception:
        return None
    if hasattr(v, "tolist") and not isinstance(v, (bool, str)):
        v = v.tolist()
    if not isinstance(v, (list, tuple)):
        return None
    if not all(x is None or isinstance(x, bool) or x != x for x in v):
        return None
    if len(v) != n:
        raise ValueError(f"`{verb}(rows=)` predicate must return a list of bools of length "
                         f"the number of body rows ({n}); got one of length {len(v)}.")
    return [i for i, x in enumerate(v) if x is True]


def _called_rows(tbl: RtfTable, fn, verb: str) -> list[int]:
    """The rows a ``rows=`` function picks: called with the body, else with
    each row as a dict."""
    hit = _frame_rows(tbl, fn, verb)
    if hit is not None:
        return hit
    out = []
    for i, r in enumerate(tbl.rows):
        v = fn(dict(zip(tbl.column_names, r, strict=False)))
        if not isinstance(v, bool):
            raise ValueError(f"`{verb}(rows=)` predicate must return True or False; "
                             f"got {type(v).__name__}.")
        if v:
            out.append(i)
    return out


def _resolve_rows(tbl: RtfTable, rows, verb: str) -> list[int]:
    """``rows`` of :func:`style_body`: ``None`` = every body row; 0-based
    positions; a list of bools over the rows; or a predicate called with each
    row as a dict ``{column: value}`` (R's predicate / formula)."""
    n = tbl.nrows
    if rows is None:
        return list(range(n))
    if callable(rows):
        # a table of several data frames calls it with each (R)
        out, off = [], 0
        for sec in tbl.sections():
            out += [off + i for i in _called_rows(sec, rows, verb)]
            off += sec.nrows
        return out
    seq = as_list(rows) if is_vector(rows) else [rows]
    if seq and all(is_logical(v) for v in seq):
        if len(seq) != n:
            raise ValueError(f"`{verb}(rows=)` list of bools must have length {n} "
                             f"(the number of body rows); got {len(seq)}.")
        return [i for i, v in enumerate(seq) if v]
    if all(isinstance(v, numbers.Integral) and not is_logical(v) for v in seq):
        if any(v < 0 or v >= n for v in seq):
            raise ValueError(f"`{verb}(rows=)` positions must be in 0..{n - 1}.")
        return [int(v) for v in seq]
    raise ValueError(f"`{verb}(rows=)` must be None, 0-based row positions, a list of "
                     "bools, or a predicate function(row).")


def style_body(x, rows=None, cols=None, bold=None, italic=None, underline=None,
               indent_twips=None, color=None, background=None, align=None, border=None):
    """Style body cells, by row and column (R ``style_body()``).

    Written per cell (into the table's ``cell_styles``), so a row can be
    picked out -- a subtotal in bold, one statistic shaded -- without touching
    the rest of its column.

    Args:
        x: An :class:`RtfTable`, or a list of pages.
        rows: ``None`` (every body row), 0-based row positions, a list of bools
            over the rows, or a function.  A function is R's: called once
            with the whole body (a pandas DataFrame; a dict of column lists
            without pandas), it returns one bool per row, e.g.
            ``lambda d: d["Statistic"] == "Mean"``.  When it fails on the
            frame or returns a single bool, it is a predicate instead, called
            with each row as a dict ``{column: value}`` --
            ``lambda r: r["Statistic"].startswith("Mean")``.  On a list of
            pages only ``None`` or a function: row positions are ambiguous
            across pages.
        cols: Column index / name, a list of them, or ``None`` for every column.
        bold, italic, underline: Text decoration.
        indent_twips: Left indent added to the cell.
        color: Text colour, ``"#RRGGBB"``.
        background: Cell fill, ``"#RRGGBB"``.
        align: ``"left"``, ``"center"`` or ``"right"``.
        border: An :func:`~rtfreporter.rtf_border`, merged side by side onto the
            cell's own.
    """
    kw = dict(bold=bold, italic=italic, underline=underline, indent_twips=indent_twips,
              color=color, background=background, align=align, border=border)
    if isinstance(x, (list, tuple)):
        if rows is not None and not callable(rows):
            raise ValueError(
                "`style_body()` on a page list cannot take integer/logical `rows` -- "
                "page-local row numbers are ambiguous across pages. Use a predicate "
                "function (evaluated per page), or style a single page directly.")
        return _map_pages(x, style_body, "style_body", rows=rows, cols=cols, **kw)
    for arg in ("bold", "italic", "underline"):
        if kw[arg] is not None:
            _check_flag(kw[arg], arg, "style_body")
    if align is not None:
        _check_align(align, "style_body")
    if color is not None:
        _check_color(color, "color", "style_body")
    if background is not None:
        kw["background"] = _fill_color(background, "background", "style_body")
    _check_border(border, "style_body")
    rows_idx = _resolve_rows(x, rows, "style_body")
    cols_idx = _col_indices(x, cols, "style_body")
    if not rows_idx:
        return x

    out = x.copy()
    nc = out.ncols
    cs_all = list(out.cell_styles) if out.cell_styles else [None] * out.nrows
    for r in rows_idx:
        cs = dict(cs_all[r]) if isinstance(cs_all[r], dict) else {}
        for key in ("bold", "italic", "underline", "indent_twips", "color",
                    "background", "align"):
            val = kw[key]
            if val is None:
                continue
            v = list(cs.get(key) or [None] * nc)
            for j in cols_idx:
                v[j] = int(val) if key == "indent_twips" else val
            cs[key] = v
        if border is not None:
            v = list(cs.get("border") or [None] * nc)
            for j in cols_idx:
                v[j] = merge_border(v[j], border)
            cs["border"] = v
        cs_all[r] = cs
    out.cell_styles = cs_all
    return out


def _promote_labels_row(labels, col_spec) -> HeaderRow:
    """A labels row as one cell per column, so a cell can carry its own border."""
    return HeaderRow(kind="spanning", spans=[
        SpanCell(start=j, end=j, label=labels[j] if j < len(labels) else "",
                 align=spec.header_align or "center", bold=bool(spec.header_bold),
                 italic=bool(spec.header_italic), promoted=True)
        for j, spec in enumerate(col_spec)])


def _sync_promoted(hdrs, cols_idx, align=None, bold=None, italic=None):
    """Header styling written to the columns also reaches the label rows an
    earlier call promoted to cells (R #872)."""
    if align is None and bold is None and italic is None:
        return hdrs
    out = []
    for r in hdrs:
        if r.kind != "spanning":
            out.append(r)
            continue
        spans = []
        for sp in r.spans:
            if sp.promoted and any(sp.start <= j <= sp.end for j in cols_idx):
                new = {}
                if align is not None:
                    new["align"] = align
                if bold is not None:
                    new["bold"] = bold
                if italic is not None:
                    new["italic"] = italic
                sp = replace(sp, **new)
            spans.append(sp)
        out.append(HeaderRow(kind="spanning", spans=spans))
    return out


def _patch_header_cells(row: HeaderRow, cols_idx, label, border, align, bold,
                        italic, underline) -> HeaderRow:
    targeted = [k for k, sp in enumerate(row.spans)
                if any(sp.start <= j <= sp.end for j in cols_idx)]
    if not targeted:
        warnings.warn("`style_header()`: no header cells intersect the requested "
                      "columns; nothing changed.", stacklevel=3)
        return row
    labels = None
    if label is not None:
        base = [label] if isinstance(label, str) else list(label)
        labels = [base[k % len(base)] for k in range(len(targeted))]
    spans = list(row.spans)
    for k, t in enumerate(targeted):
        sp = spans[t]
        new = {}
        if labels is not None:
            new["label"] = str(labels[k])
        if border is not None:
            new["border"] = merge_border(sp.border, border)
        if align is not None:
            new["align"] = align
        if bold is not None:
            new["bold"] = bold
        if italic is not None:
            new["italic"] = italic
        if underline is not None:
            new["underline"] = underline
        spans[t] = replace(sp, **new)
    return HeaderRow(kind="spanning", spans=spans)


def style_header(x, row=None, cols=None, label=None, border=None, align=None,
                 bold=None, italic=None, underline=None):
    """Style column-header cells, by header row and column (R ``style_header()``).

    Args:
        x: An :class:`RtfTable`, or a list of pages.
        row: 0-based header row(s), top first; ``None`` for every header row.
        cols: Column index / name, a list of them, or ``None`` for every column.
        label: New text for the selected cells (recycled across them).
        border: An :func:`~rtfreporter.rtf_border` for the selected cells only,
            merged side by side onto the cell's own.
        align, bold, italic, underline: Cell text styling.

    On a row of plain labels, ``bold`` / ``italic`` / ``align`` are stored per
    column and so shared by every label row (a warning says so when there are
    several); a ``border`` or ``underline`` turns that row into one cell per
    column first, so it can apply to the selected cells alone.  On a row of
    spanning cells every cell that covers a selected column is changed.
    """
    kw = dict(row=row, cols=cols, label=label, border=border, align=align, bold=bold,
              italic=italic, underline=underline)
    if isinstance(x, (list, tuple)):
        return _map_pages(x, style_header, "style_header", **kw)
    if x.is_multi and not x.multi_header_set:
        # several data frames: each one's header (its column names when it
        # has none), the first one's the table's (R #1195)
        x = x.copy()
        x.col_header_list = [sec.col_header for sec in x.sections()]
        x.col_header = list(x.col_header_list[0])
        x.multi_header_set = True
    if not x.col_header or not x.ncols:
        raise ValueError("`style_header()`: this rtftable has no column header.")
    _check_border(border, "style_header")
    if align is not None:
        _check_align(align, "style_header")
    for arg, v in (("bold", bold), ("italic", italic), ("underline", underline)):
        if v is not None:
            _check_flag(v, arg, "style_header")
    if not x.ncols:
        # no columns: no header to style (R)
        raise ValueError("`style_header()`: this rtftable has no column header.")
    hdrs = list(x.col_header)
    idx = list(range(len(hdrs))) if row is None else (
        [row] if isinstance(row, int) else list(row))
    if any(not isinstance(i, int) or i < 0 or i >= len(hdrs) for i in idx):
        raise ValueError(f"`style_header(row=)` must be in 0..{len(hdrs) - 1} "
                         "(the header rows, top first).")
    cols_idx = _col_indices(x, cols, "style_header")
    out = x.copy()
    out.col_header_given = True   # R writes the header it styles onto the table
    n_label_rows = sum(1 for h in hdrs if h.kind == "labels")
    wrote_spec = False
    for ri in idx:
        r = hdrs[ri]
        if r.kind == "labels":
            if border is not None or underline is not None:
                hdrs[ri] = _patch_header_cells(
                    _promote_labels_row(r.labels, out.col_spec), cols_idx, label,
                    border, align, bold, italic, underline)
            else:
                if label is not None:
                    labels = list(r.labels)
                    base = [label] if isinstance(label, str) else list(label)
                    for k, j in enumerate(cols_idx):
                        labels[j] = str(base[k % len(base)])
                    hdrs[ri] = HeaderRow(kind="labels", labels=labels)
                if (bold is not None or italic is not None or align is not None) \
                        and n_label_rows > 1:
                    warnings.warn("`style_header()`: header text styling "
                                  "(bold/italic/align) is stored per column and shared "
                                  "by ALL label rows.", stacklevel=2)
                for j in cols_idx:
                    new = {}
                    if bold is not None:
                        new["header_bold"] = bold
                    if italic is not None:
                        new["header_italic"] = italic
                    if align is not None:
                        new["header_align"] = align
                    if new:
                        out.col_spec[j] = replace(out.col_spec[j], **new)
                wrote_spec = True
        else:
            hdrs[ri] = _patch_header_cells(r, cols_idx, label, border, align, bold,
                                           italic, underline)
    if wrote_spec:
        hdrs = _sync_promoted(hdrs, cols_idx, align, bold, italic)
    if out.col_header_list is not None:
        # every data frame whose header was the one restyled takes the new
        # one, and the first always does (R)
        out.col_header_list = [list(hdrs) if h == x.col_header else h
                               for h in out.col_header_list]
        out.col_header_list[0] = list(hdrs)
    out.col_header = hdrs
    return out


def style_zone(
    x,
    header: Border | None = None,
    spanning: Border | None = None,
    body: Border | None = None,
    first_row: Border | None = None,
    last_row: Border | None = None,
) -> RtfTable:
    """Return a copy with table-zone borders merged in (mirrors R ``style_zone()``).

    Each argument names one kind of row -- ``header``, ``spanning``, ``body``,
    ``first_row``, ``last_row`` -- and takes an :func:`~rtfreporter.rtf_border`
    whose ``top`` / ``bottom`` / ``left`` / ``right`` are that zone's **outer**
    edges and whose ``inside_h`` / ``inside_v`` are the rules inside it.  A
    zone's border merges side by side onto what the table already has, so a
    second call adds to the first.
    """
    zones = {
        "header": header, "spanning": spanning, "body": body,
        "first_row": first_row, "last_row": last_row,
    }
    if isinstance(x, (list, tuple)):
        return _map_pages(x, style_zone, "style_zone", **zones)
    zones = {z: b for z, b in zones.items() if b is not None}
    if not zones:
        return x
    for z, b in zones.items():
        if not isinstance(b, Border):
            raise TypeError(f"`style_zone({z} = )` must be an rtf_border() object.")
    warn_old_edge_reading(TableBorder(**zones), ncols=x.ncols, nrows=x.nrows)
    out = x.copy()
    base = out.border or TableBorder()
    merged = {z: merge_border(getattr(base, z), zones[z]) if z in zones else getattr(base, z)
              for z in TABLE_BORDER_ZONES}
    out.border = replace(base, **merged)
    return out


_COLS_MISSING = object()


def set_decimal_split(x, cols=_COLS_MISSING, ratio=None, decimal_mark: str = ".",
                      pad_chars=(1, 1), min_chars=(4, 6), max_chars=10,
                      include_compound: bool = False):
    """Line the decimal points of the given columns up (R ``set_decimal_split()``).

    Each data cell of the columns renders as two cells -- the integer part,
    right-aligned, and the decimal mark plus the rest, left-aligned -- so the
    points line up whatever the font; a cell that is not a number (free text,
    and by default a compound value such as ``"12.3 (4.56)"``) spans the pair
    as it would without this.  The header keeps the original columns.

    Args:
        x: An :class:`RtfTable`, or a list of pages.
        cols: The columns (0-based positions or names).  Required; pass
            ``cols=None`` explicitly to clear a previous setting.
        ratio: The integer half's share of the column, strictly between 0
            and 1; ``None`` measures it from the cells.
        decimal_mark: The separator (default ``"."``).
        pad_chars, min_chars: Per half (integer, decimal), in characters: the
            room added to what was measured, and the floor.
        max_chars: Past this many measured characters the allowance is
            dropped and the raw proportions are used (``math.inf``: never).
        include_compound: Split values with a companion (``"12.3 (4.56)"``)
            too.
    """
    if isinstance(x, (list, tuple)):
        return _map_pages(x, set_decimal_split, "set_decimal_split", cols=cols, ratio=ratio,
                          decimal_mark=decimal_mark, pad_chars=pad_chars,
                          min_chars=min_chars, max_chars=max_chars,
                          include_compound=include_compound)
    if cols is _COLS_MISSING:
        raise ValueError("`set_decimal_split()`: `cols` is required. To clear a previously "
                         "set split, pass `cols=None` explicitly.")
    out = x.copy()
    if cols is None:
        out.decimal_split = None
        return out
    cols_idx = _col_indices(x, cols, "set_decimal_split")
    if not isinstance(decimal_mark, str) or not decimal_mark:
        raise ValueError("`decimal_mark` must be a single non-empty string.")
    if ratio is not None:
        try:
            ratio = float(ratio)
        except (TypeError, ValueError):
            ratio = None
        if ratio is None or not 0 < ratio < 1:
            raise ValueError("`ratio` must be a single number strictly between 0 and 1.")

    def widths(v, arg):
        if v is None:
            return None
        try:
            v = [float(z) for z in v]
        except (TypeError, ValueError):
            v = []
        if len(v) != 2 or any(not z >= 0 for z in v):
            raise ValueError(f"`{arg}` must be two non-negative numbers "
                             "(integer half, decimal half).")
        return v

    if max_chars is not None:
        try:
            mc_ok = float(max_chars) > 0
        except (TypeError, ValueError):
            mc_ok = False
        if not mc_ok:
            raise ValueError("`max_chars` must be a single positive number (or inf).")
    out.decimal_split = {
        "cols": [int(c) for c in cols_idx], "ratio": ratio, "decimal_mark": decimal_mark,
        "pad_chars": widths(pad_chars, "pad_chars"), "min_chars": widths(min_chars, "min_chars"),
        "max_chars": None if max_chars is None else float(max_chars),
        "include_compound": bool(include_compound),
    }
    return out

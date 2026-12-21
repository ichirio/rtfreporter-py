"""Post-hoc table verbs that operate on a finished :class:`RtfTable`.

Ported from ``R/style_verbs.R`` / ``R/col_header.R`` / ``R/collapse_repeats.R``
/ ``R/header_source.R`` / ``R/as_rtftables.R``.  Every verb returns a modified
**copy** (or, for a list of pages, a new list of copies) leaving the input
untouched, so they compose cleanly on an :func:`~rtfreporter.as_rtftables`
result.  All column references are 0-based indices or names against the
**final, printed** table (see :func:`rtf_columns`).
"""

from __future__ import annotations

import json
from dataclasses import replace

from ._rtext import match_arg
from ._run_tokens import RENDER_TOKENS
from .adapters import _collapse_repeats, _resolve_indices
from .table import (
    HeaderRow,
    RtfTable,
    SpanCell,
    _normalize_col_header,
)

_ALIGN = ("left", "center", "right")


def _require_table(x, verb: str) -> None:
    if not isinstance(x, RtfTable):
        raise TypeError(
            f"`{verb}()` expects an RtfTable or a list of RtfTable pages "
            "(as returned by as_rtftables() / as_rtftable())."
        )


def _map_pages(x, fn, verb: str, **kwargs):
    """Apply ``fn`` to a single table or to every page of a list."""
    if isinstance(x, RtfTable):
        return fn(x, **kwargs)
    if isinstance(x, (list, tuple)):
        for p in x:
            _require_table(p, verb)
        return [fn(p, **kwargs) for p in x]
    _require_table(x, verb)


# -- rtf_columns() ------------------------------------------------------------


def rtf_columns(x) -> list[str]:
    """Return the final body column names of a table (or a list's first page).

    Use it to see exactly which names/positions :func:`set_col_header`,
    :func:`~rtfreporter.style_cols`, etc. address before writing a header.
    """
    if isinstance(x, RtfTable):
        return list(x.column_names)
    if isinstance(x, (list, tuple)):
        if not x:
            return []
        _require_table(x[0], "rtf_columns")
        return list(x[0].column_names)
    _require_table(x, "rtf_columns")


# -- add_header_row() ---------------------------------------------------------


def add_header_row(x, row, position: str = "top"):
    """Prepend/append one column-header row to a finished table (or list of pages).

    Args:
        x: An :class:`RtfTable` or a list of pages.
        row: One header row (labels or :func:`~rtfreporter.col_cell` cells),
            normalised against the final columns.
        position: ``"top"`` (default) prepends above the existing header rows;
            ``"bottom"`` appends below.
    """
    position = match_arg(position, ("top", "bottom"), "position")

    def one(tbl: RtfTable) -> RtfTable:
        new_rows = _normalize_col_header([row], tbl.ncols, tbl.column_names)
        out = tbl.copy()

        def insert(hdr):
            return new_rows + list(hdr) if position == "top" else list(hdr) + new_rows

        if tbl.is_multi:
            # every data frame takes the row; a table that had no header of
            # its own had its column names (R)
            out.col_header_list = [insert(h) for h in
                                   (s.col_header for s in tbl.sections())]
            base = (tbl.col_header if tbl.multi_header_set
                    else _normalize_col_header(None, tbl.ncols, tbl.column_names))
            out.col_header = insert(base)
            out.multi_header_set = True
        else:
            out.col_header = insert(out.col_header)
        out.col_header_given = True
        return out

    return _map_pages(x, one, "add_header_row")


# -- set_col_header() ---------------------------------------------------------


def set_col_header(x, *rows, align=None, values=None, by=None):
    """Replace the whole column header of a finished table (final-table coords).

    Args:
        x: An :class:`RtfTable` or a list of pages.
        *rows: The header rows, top first -- each a list of labels, a dict
            ``{column: label}`` (a named row: it may be shorter than the table,
            the columns it leaves out keep their own name), or a list of
            :func:`~rtfreporter.col_cell` cells, resolved against the final
            columns.  A single pre-built ``rtf_col_header`` is accepted.  Passing
            nothing clears the header (renders the column names).  An unnamed
            label row must carry one label per printed column.
        align: Optional column-header alignment for the final columns -- a single
            value or one per column.
        values: Optional per-page values for the ``{tokens}`` in the header: a
            table (DataFrame or dict of columns) with one row per page key and
            one column per token, e.g. ``"Placebo\\n(N={n_pbo})"`` filled from
            ``{"group": [...], "n_pbo": [...]}``.  ``{{`` / ``}}`` are literal
            braces; the render-time tokens (``{PAGE}``, ``{AUTO_PAGE}``, ...)
            are left for the renderer; any other unfilled token, a page with no
            row and a row no page uses are errors.  :func:`header_map` shows
            the result.
        by: The page key ``values`` is matched on, which is also the name of
            its key column: ``"group"`` (default; the value a ``by_value`` split
            cut the page for, else the page's name), ``"rows"`` (its
            ``page_by`` value) or ``"name"``; several for a combination.

    Returns:
        An object of the same shape as ``x``.
    """
    from .table import ColHeader, check_col_header_width

    if len(rows) == 0:
        header = None
    elif len(rows) == 1:
        header = rows[0]
    else:
        # several rows are one header (R ``do.call(rtf_col_header, rows)``),
        # which a table of several data frames gives every one of them
        header = ColHeader(rows)

    if values is not None:
        pages = [x] if isinstance(x, RtfTable) else list(x)
        idx, keys, records = _match_value_rows(pages, values, by)
        filled = []
        for p, i in zip(pages, idx, strict=True):
            vals = {k: v for k, v in records[i].items() if k not in keys}
            h = _fill_header_tokens(header, vals, "set_col_header(values = )")
            if isinstance(header, ColHeader) and h is not None:
                h = ColHeader(h)
            filled.append(set_col_header(p, *([] if h is None else [h]), align=align))
        return filled[0] if isinstance(x, RtfTable) else filled

    def one(tbl: RtfTable) -> RtfTable:
        out = tbl.copy()
        nc = out.ncols
        check_col_header_width(header, nc, "set_col_header")
        # a named patch on a labels row promoted to cells renames those cells
        if out.is_multi:
            # one header for every data frame, or one each (R)
            from .table import _normalize_multi_col_header

            out.col_header_list = _normalize_multi_col_header(header, out.section_names, nc)
            out.col_header = out.sections()[0].col_header
            out.multi_header_set = header is not None
        else:
            promoted = _patch_promoted_labels(header, out.col_header, out.column_names)
            out.col_header = (promoted if promoted is not None
                              else _normalize_col_header(header, nc, out.column_names))
        out.col_header_given = header is not None
        if align is not None:
            a = [align] * nc if isinstance(align, str) else list(align)
            if len(a) != nc:
                raise ValueError(
                    f"`set_col_header(align=)` must have length 1 or {nc} (one per printed column)."
                )
            if not all(v in _ALIGN for v in a):
                raise ValueError('`set_col_header(align=)` values must be "left", "center", or "right".')
            out.col_spec = [replace(out.col_spec[j], header_align=a[j]) for j in range(nc)]
        return out

    return _map_pages(x, one, "set_col_header")


def _is_promoted_row(row) -> bool:
    """A labels row promoted to cells (a gt column label with a border,
    ``style_header(border=)``): every cell is ``promoted`` (R #1041)."""
    return (getattr(row, "kind", None) == "spanning" and bool(row.spans)
            and all(getattr(c, "promoted", False) for c in row.spans))


def _patch_promoted_labels(header, hdr, names):
    """A named row (a dict) given to set_col_header() is a patch.  When the
    table's bottom header row is a promoted labels row, the patch is made on
    its cells: each named column's cell takes the new label and keeps its
    border, styling and span; the other cells keep their labels; two names
    on one cell stop.  The result is the whole new header, that one row
    (R ``.patch_promoted_labels()``).  ``None`` when this does not apply."""
    from dataclasses import replace as dc_replace

    from .table import HeaderRow, _named_label_row

    if not isinstance(header, dict) or not header or not hdr:
        return None
    row = hdr[-1]
    if not _is_promoted_row(row):
        return None
    _named_label_row(header, list(names))   # the plain row's checks (unknown name)
    spans = list(row.spans)
    hit: list[str | None] = [None] * len(spans)
    for nm, lab in header.items():
        j = list(names).index(nm)
        k = next((i for i, c in enumerate(spans) if c.start <= j <= c.end), None)
        if k is None:
            continue
        if hit[k] is not None:
            raise ValueError(
                f"col_header: the header cell over columns {spans[k].start}-{spans[k].end} "
                f'is targeted twice -- name "{hit[k]}" and name "{nm}".')
        hit[k] = nm
        spans[k] = dc_replace(spans[k], label="" if lab is None else str(lab))
    return [HeaderRow(kind="spanning", spans=spans)]


# -- set_col_header(values=) / header_map() -----------------------------------
#
# A column header is usually one shape with a few values that change page to
# page -- "(N=120)" for one period, "(N=118)" for the next.  It is written ONCE
# with `{token}` where a value belongs, and the values arrive as a table keyed
# by the page's own key -- its group, its page_by value or its name -- never
# its position (R col_header_values.R).

#: Tokens the RENDERER fills later: left alone here.
#: ``{DATE}`` is not one (R #532): nothing ever filled it.
_RENDER_TOKENS = frozenset(RENDER_TOKENS)
_TOKEN_RX = r"[{]([A-Za-z._][A-Za-z0-9._]*)[}]"


def _fill_text_tokens(txt, vals: dict, where: str):
    import re

    from .catx import _as_text

    if not isinstance(txt, str) or "{" not in txt:
        return txt
    s = txt.replace("{{", "\x01").replace("}}", "\x02")
    for nm, v in vals.items():
        s = s.replace("{" + nm + "}", _as_text(v))
    left = [t for t in dict.fromkeys(re.findall(_TOKEN_RX, s)) if t not in _RENDER_TOKENS]
    if left:
        raise ValueError(
            f"{where}: no value for " + ", ".join(f"`{{{t}}}`" for t in left)
            + ".\n  Supply it in `values`, or write `{{` for a literal brace.\n"
            "  values has: " + (", ".join(vals) if vals else "(nothing)")
        )
    return s.replace("\x01", "{").replace("\x02", "}")


def _fill_header_tokens(spec, vals: dict, where: str):
    """Fill every label a header spec carries, whatever shape it was written in."""
    from dataclasses import replace as dc_replace

    from .table import _ColCellSpec

    if spec is None:
        return spec
    if isinstance(spec, _ColCellSpec):
        return dc_replace(spec, label=_fill_text_tokens(spec.label, vals, where))
    if isinstance(spec, str):
        return _fill_text_tokens(spec, vals, where)
    if isinstance(spec, dict):
        return {k: _fill_header_tokens(v, vals, where) for k, v in spec.items()}
    if isinstance(spec, (list, tuple)):
        return [_fill_header_tokens(v, vals, where) for v in spec]
    return spec


def _page_key(tbl: RtfTable, axis: str):
    if axis == "group":
        return tbl.page_group if tbl.page_group else tbl.name
    if axis == "rows":
        return tbl.page_by if tbl.page_by else None
    if axis == "name":
        return tbl.name
    raise ValueError(f'`by`: "{axis}" is not a page axis (group, rows, name).')


def _match_value_rows(pages, values, by):
    """Match each page to one row of ``values`` (R ``.match_value_rows()``);
    returns ``(row index per page, key columns, the value records)``."""
    import sys

    from .catx import _as_text
    from .table import _coerce_data

    try:
        names, rows = _coerce_data(values)
    except Exception as exc:  # noqa: BLE001
        raise ValueError("`values` must be a table (a DataFrame or a dict of columns): "
                         "one row per page key, one column per token.") from exc
    records = [dict(zip(names, r, strict=True)) for r in rows]
    by = ["group"] if by is None else ([by] if isinstance(by, str) else list(by))
    missing = [b for b in by if b not in names]
    if missing:
        raise ValueError(
            "`values` has no key column " + ", ".join(f"`{m}`" for m in missing)
            + ".  Name the key column after the axis it matches: `group`, `rows`, `name`."
        )
    if by == ["group"] and not any(p.page_group for p in pages):
        print('set_col_header(values = ): no group axis, so `by = "group"` '
              "matches on the page name instead.", file=sys.stderr)

    def key_of_page(p):
        # a missing key (an unnamed page) is "" on both sides, so a `values`
        # row with a missing key matches it, as R's paste() of NA with NA
        return " + ".join(_as_text(_page_key(p, a)) for a in by)

    want = [" + ".join(_as_text(r[a]) for a in by) for r in records]
    rowmap = {}
    for i, w in enumerate(want):
        rowmap.setdefault(w, i)
    out = []
    for i, p in enumerate(pages):
        k = key_of_page(p)
        if k not in rowmap:
            shown = "unnamed" if p.name is None else f'"{p.name}"'
            raise ValueError(
                f"`values` has no row for page {i} ({shown}).\n"
                f"  looked for {' + '.join(by)} = \"{k}\"\n"
                "  values has: " + " | ".join(dict.fromkeys(want))
            )
        out.append(rowmap[k])
    unused = [i for i in range(len(records)) if i not in set(out)]
    if unused:
        raise ValueError(
            f"`values` row{'s' if len(unused) > 1 else ''} "
            + ", ".join(str(i) for i in unused) + " matched no page: "
            + " | ".join(dict.fromkeys(want[i] for i in unused))
            + ".\n  Every row must be used -- a row left over is usually a label "
            "that does not match the data."
        )
    return out, by, records


def header_map(x) -> list[dict]:
    """What every page's column header ended up with (R ``header_map()``).

    One record per header cell: the page (0-based), its ``name``, ``group``
    and ``rows`` (``page_by``) keys, the header ``row`` and ``cell`` (0-based),
    the columns it covers (``from`` / ``to``, 0-based inclusive) and its
    ``text``.  ``pandas.DataFrame(header_map(pages))`` makes it a table.
    """
    pages = [x] if isinstance(x, RtfTable) else list(x)
    out = []
    for i, p in enumerate(pages):
        hdr = p.col_header or []
        # a table given no col_header has no header cells to show (R)
        if not p.col_header_given:
            continue
        for r, row in enumerate(hdr):
            cells = ([(k, k, k, lab) for k, lab in enumerate(row.labels or [])]
                     if row.kind == "labels"
                     else [(k, sp.start, sp.end, sp.label) for k, sp in enumerate(row.spans or [])])
            for k, frm, to, text in cells:
                out.append({"page": i, "name": p.name, "group": _page_key(p, "group"),
                            "rows": _page_key(p, "rows"), "row": r, "cell": k,
                            "from": frm, "to": to, "text": text})
    return out


# -- collapse_repeats() -------------------------------------------------------


def collapse_repeats(x, cols):
    """Blank consecutive repeated values in ``cols`` of a finished table.

    Keeps only the first row of each run; suppressed cells become ``""``.  On a
    list of pages each page is collapsed independently (a run restarts at every
    page break), matching ``as_rtftables(collapse_repeats=cols)``.

    Args:
        x: An :class:`RtfTable` or a list of pages.
        cols: Columns to collapse -- 0-based indices and/or names, in the final
            body columns, processed in the given order.
    """

    def one(tbl: RtfTable) -> RtfTable:
        idx = _resolve_indices(cols, tbl.column_names, "collapse_repeats")
        out = tbl.copy()
        # a table of several data frames collapses each on its own
        out.rows = [r for sec in tbl.sections() for r in _collapse_repeats(
            [list(r) for r in sec.rows], idx)]
        return out

    return _map_pages(x, one, "collapse_repeats")


# -- combine_sections() -------------------------------------------------------


def combine_sections(*groups, **named) -> list[RtfTable]:
    """Flatten tables / page lists into one list ready for auto-sectioning
    (R ``combine_sections()``).

    Each group is an :class:`RtfTable` or a list of them (e.g. an
    :func:`~rtfreporter.as_rtftables` result).  A named group's **name** is
    put on its **first** page (``.name``) and its other pages are left
    unnamed, so one logical (possibly paginated) table renders as one
    section; an unnamed group continues the section before it.

    R's ``combine_sections(dm, "Adverse Events" = ae, ae2)`` mixes named and
    unnamed groups in any order; here a dict names groups at any position::

        combine_sections(dm, {"Adverse Events": ae}, ae2)

    and keyword arguments are the short form when every group is named:
    ``combine_sections(Demographics=dm, Labs=lb)`` (they come after the
    positional groups).

    Returns:
        A single flat list of :class:`RtfTable` pages (copies).
    """
    seq: list[tuple[str, object]] = []
    for g in groups:
        if isinstance(g, dict):
            seq.extend((str(k), v) for k, v in g.items())
        else:
            seq.append(("", g))
    seq.extend(named.items())
    out: list[RtfTable] = []
    for i, (label, g) in enumerate(seq, start=1):
        if isinstance(g, RtfTable):
            g = [g]
        if not isinstance(g, (list, tuple)):
            raise TypeError("Each argument to `combine_sections()` must be an RtfTable or a "
                            "list of RtfTables.")
        if len(g) == 0:
            continue
        if not all(isinstance(p, RtfTable) for p in g):
            where = f"'{label}'" if label else f"#{i}"
            raise TypeError(f"`combine_sections()` argument {where} must contain only "
                            "RtfTable objects.")
        for k, p in enumerate(g):
            c = p.copy()
            c.name = label if (k == 0 and label) else ""  # R: names(x) of ""
            out.append(c)
    return out


# -- rtf_header_source() ------------------------------------------------------


def _hs_str(s) -> str:
    """A string as a Python literal (double-quoted, escaped)."""
    return json.dumps(str(s), ensure_ascii=False)


def _hs_side(sd, level: str) -> str:
    # A default single rule is just True and a style name stands alone;
    # anything carrying a weight or a colour needs the full value.
    plain_w = (sd.width or 15) == 15 and level not in ("default", "all")
    if sd.color is None and plain_w:
        return "True" if sd.style == "single" else _hs_str(sd.style)
    args = [_hs_str(sd.style)]
    if not plain_w:
        args.append(str(sd.width or 15))
    if sd.color is not None:
        args.append(f"color={_hs_str(sd.color)}")
    return f"rtf_border_line({', '.join(args)})"


def _hs_border(b, level: str) -> str:
    parts = [f"{s}={_hs_side(getattr(b, s), level)}"
             for s in ("top", "bottom", "left", "right") if getattr(b, s) is not None]
    return f"rtf_border({', '.join(parts)})"


def _hs_cell(cell: SpanCell, cn: list[str], col_spec, level: str) -> str:
    pos = (_hs_str(cn[cell.start]) if cell.start == cell.end
           else f"({_hs_str(cn[cell.start])}, {_hs_str(cn[cell.end])})")
    args = [pos, _hs_str(cell.label or "")]
    eff_align = col_spec[cell.start].header_align if col_spec and cell.start < len(col_spec) else None
    if cell.align is not None:
        args.append(f"align={_hs_str(cell.align)}")
    elif level in ("default", "all") and eff_align is not None:
        args.append(f"align={_hs_str(eff_align)}")
    for f in ("bold", "italic", "underline"):
        if getattr(cell, f):
            args.append(f"{f}=True")
        elif level == "all":
            args.append(f"{f}=False")
    if cell.border is not None:
        args.append(f"border={_hs_border(cell.border, level)}")
    return f"col_cell({', '.join(args)})"


def _hs_label_row(labels, cn: list[str]) -> str:
    n = min(len(labels), len(cn))
    return "{" + ", ".join(f"{_hs_str(cn[i])}: {_hs_str(labels[i])}" for i in range(n)) + "}"


def _hs_scaffold_row(ncol: int, stub_idx: list[int]) -> HeaderRow:
    # The stub columns stay single empty cells; the rest are bundled under one
    # empty spanning cell whose label the caller fills in.
    ns = [j for j in range(ncol) if j not in stub_idx]
    cells = [SpanCell(j, j, "") for j in stub_idx]
    if ns:
        cells.append(SpanCell(min(ns), max(ns), ""))
    return HeaderRow(kind="spanning", spans=sorted(cells, key=lambda c: c.start))


def _hs_col_header(rows, cn, col_spec, level: str, ind: str = "") -> str:
    parts = []
    for r in rows:
        if r.kind == "labels":
            parts.append(_hs_label_row(r.labels or [], cn))
        else:
            parts.append("[" + ", ".join(_hs_cell(c, cn, col_spec, level) for c in r.spans) + "]")
    inner = ind + "    "
    return ("rtf_col_header(\n" + inner + f",\n{inner}".join(parts) + ",\n" + ind + ")")


def _hs_align_line(col_spec, level: str) -> str | None:
    ha = [s.header_align or "" for s in col_spec]
    da = [s.align or "" for s in col_spec]
    if level == "explicit" and ha == da:
        return None
    return "align=[" + ", ".join(_hs_str(a) for a in ha) + "]"


def _hs_zone_line(border, level: str) -> str | None:
    if border is None:
        return None
    parts = [f"{z}={_hs_border(getattr(border, z), level)}"
             for z in ("header", "spanning") if getattr(border, z, None) is not None]
    if not parts:
        return None
    return f"tbl = style_zone(tbl, {', '.join(parts)})"


def rtf_header_source(x, level: str = "explicit", snippet: bool = True,
                      add_span_level: bool = False, stub=0) -> str:
    """Deparse a table's column header back to editable ``rtf_col_header()`` source.

    Renders the **current** column header of a finished :func:`rtftable` (or
    the first page of an :func:`as_rtftables` list) as Python source, addressed
    by **column name**, so you can copy it, edit the labels / spans, and
    re-apply it with :func:`set_col_header`.  It pairs with
    :func:`rtf_columns`, which lists the final column names.

    The output is name-based (cell positions are written as column names,
    which survive reordering), keeps the header's empty gap cells, and
    reproduces per-cell text decorations and borders.

    ``add_span_level=True`` previews **adding a second hierarchy level**: the
    ``stub`` column(s) stay as single (empty) cells and every other column is
    bundled under one empty spanning cell whose label you fill in -- a quick
    scaffold for turning a one-row header into a grouped, two-row header.

    Args:
        x: An :class:`RtfTable`, or a list of them (the first page is used).
        level: Verbosity of the emitted cells: ``"explicit"`` (default -- only
            fields that differ from the defaults), ``"default"`` (also each
            cell's effective ``align`` and the default border widths, but not
            the ``False`` decoration flags), or ``"all"`` (everything).
        snippet: When ``True`` (default), return statements that re-apply the
            header to a table named ``tbl``: a ``set_col_header()`` call that
            also reproduces the header text alignment (from ``col_spec``), and
            a ``style_zone()`` call for the header-related zone borders
            (``header`` / ``spanning``).  When ``False``, return the bare
            ``rtf_col_header(...)`` value.
        add_span_level: When ``True``, prepend a scaffold spanning row
            grouping the non-``stub`` columns.
        stub: Column(s) to keep un-spanned when ``add_span_level=True``:
            0-based position(s) and/or column name(s).  Default ``0`` (the
            first column, where ``as_rtftables(stub=)`` places the stub).

    Returns:
        The source, as one string (``print()`` it to see the line breaks).
    """
    level = match_arg(level, ("explicit", "default", "all"), "level")
    tbl = x[0] if isinstance(x, (list, tuple)) and x else x
    if not isinstance(tbl, RtfTable):
        raise TypeError("`rtf_header_source()` expects an RtfTable or a list of RtfTable "
                        "pages (as returned by as_rtftables()).")
    cn = list(tbl.column_names)
    col_spec = tbl.col_spec
    rows = list(tbl.col_header or []) or [HeaderRow(kind="labels", labels=cn)]

    if add_span_level:
        refs = stub if isinstance(stub, (list, tuple)) else [stub]
        stub_idx = []
        for r in refs:
            j = cn.index(r) if isinstance(r, str) and r in cn else r
            if isinstance(j, str) or not isinstance(j, int) or not 0 <= j < len(cn):
                raise ValueError(f"`stub` must be valid column name(s) or position(s) "
                                 f"in 0..{len(cn) - 1}.")
            stub_idx.append(j)
        rows = [_hs_scaffold_row(len(cn), stub_idx)] + rows

    if not snippet:
        return _hs_col_header(rows, cn, col_spec, level)
    hdr = _hs_col_header(rows, cn, col_spec, level, ind="    ")
    al = _hs_align_line(col_spec, level)
    out = "tbl = set_col_header(\n    tbl,\n    " + hdr + ",\n"
    if al is not None:
        out += "    " + al + ",\n"
    out += ")"
    zl = _hs_zone_line(tbl.border, level)
    if zl is not None:
        out += "\n" + zl
    return out

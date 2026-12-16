"""The :class:`RtfTable` table model and its column-header pieces.

Ported from ``R/rtftable.R``, ``R/col_header.R`` and ``R/col_drop.R``.  The
model stores:

* a rectangular body (``column_names`` + ``rows``),
* a stack of column-header rows (plain label rows and/or spanning rows),
* a per-column :class:`ColSpec` list,
* border zones (a :class:`~rtfreporter.borders.TableBorder`),
* geometry (column/table widths, alignment, row heights) and
* per-cell style overrides.

Column indices in the public API are **0-based**; a column *name* may be used
anywhere an index is accepted.
"""

from __future__ import annotations

import math
import numbers
from dataclasses import dataclass, field, replace
from typing import Any

from ._escape import resolve_markup
from ._inputs import read_input
from ._rtext import as_list, is_vector
from .borders import (
    Border,
    TableBorder,
    expand_table_border,
    normalize_table_border,
    warn_old_edge_reading,
)
from .element_style import check_font, check_font_size

_ALIGN = ("left", "center", "right")


class _Default:
    """Marks a default that equals a value but was not passed, so an
    ``rtf_style()`` table section can tell it from the same value passed
    (the R ``missing()`` idiom)."""


class _DefaultStr(_Default, str):
    pass


class _DefaultFalse(_Default, int):
    """R's ``FALSE`` default: falsy, and shown as ``False`` in the signature
    and ``help()`` (an int underneath only so an explicit ``False`` can be
    told from the default)."""

    def __repr__(self) -> str:
        return "False"

    __str__ = __repr__


_DEFAULT_LEFT = _DefaultStr("left")
_DEFAULT_BOTTOM = _DefaultStr("bottom")
_DEFAULT_FALSE = _DefaultFalse(0)


@dataclass
class ColSpec:
    """Per-column formatting spec.

    Args:
        align: Body-cell alignment (``"left"``/``"center"``/``"right"``).
        bold, italic, underline: Body-cell decoration flags.
        indent_twips: Left indent (twips) added to the body cell.
        color: Body-cell text colour (hex string) or ``None``.
        border: Per-column :class:`~rtfreporter.borders.Border` override.
        header_align: Column-header alignment (defaults to ``align`` or center).
        header_bold, header_italic: Column-header decoration flags.
        background: Body-cell fill colour (hex string) or ``None``.
        header_background: The column's header-cell fill colour, kept apart
            from ``background`` so a shaded header needs no shaded body.
        header_color: The column's header-label text colour, kept apart from
            ``color`` so a coloured header does not colour the body.
    """

    align: str | None = None
    bold: bool = False
    italic: bool = False
    underline: bool = False
    indent_twips: int = 0
    color: str | None = None
    border: Border | None = None
    header_align: str | None = None
    header_bold: bool = False
    header_italic: bool = False
    background: str | None = None
    header_background: str | None = None
    header_color: str | None = None


@dataclass
class SpanCell:
    """A resolved spanning-header cell covering columns ``start..end`` (0-based)."""

    start: int
    end: int
    label: str = ""
    align: str | None = None
    bold: bool = False
    italic: bool = False
    underline: bool = False
    border: Border | None = None
    #: a label row's cell made by style_header() so it can carry its own
    #: border: the column's header styling still reaches it (R #872)
    promoted: bool = False


@dataclass
class _ColCellSpec:
    """Unresolved spanning cell as written by :func:`col_cell` (name/index refs)."""

    pos: Any
    label: str = ""
    align: str | None = None
    bold: bool = False
    italic: bool = False
    underline: bool = False
    border: Border | None = None

    def __repr__(self) -> str:
        # R print.rtf_col_cell(), positions 0-based
        pos = self.pos
        if callable(pos):
            ps = _sel_text(pos)
        elif isinstance(pos, (list, tuple)) and len(pos) == 2:
            ps = f"{pos[0]}..{pos[1]}"
        else:
            ps = str(pos[0] if isinstance(pos, (list, tuple)) else pos)
        deco = ("b" if self.bold else "") + ("i" if self.italic else "") + \
            ("u" if self.underline else "")
        align = f", align={self.align}" if self.align is not None else ""
        deco = f" [{deco}]" if deco else ""
        return f'<col_cell pos={ps} label="{self.label}"{align}{deco}>'


def _sel_text(sel) -> str:
    return getattr(sel, "rtf_sel_label", "<selector>")


def _check_col_cell_pos(pos) -> None:
    """col_cell(pos)'s checks, made when the cell is built (R)."""
    if callable(pos):
        return
    parts = as_list(pos) if is_vector(pos) else [pos]
    ok = 1 <= len(parts) <= 2 and all(
        isinstance(p, str) or
        (isinstance(p, numbers.Real) and not isinstance(p, bool) and float(p).is_integer())
        for p in parts)
    if not ok:
        raise ValueError("`pos` must be a number or a column name of length 1 or 2, "
                         "or a selector function such as col_key().")
    if any(p == "" for p in parts):
        raise ValueError("`pos` column names must be non-empty strings.")
    nums = [p for p in parts if not isinstance(p, str)]
    if any(p < 0 for p in nums):
        raise ValueError("`pos` values must be >= 0.")
    if len(nums) == 2 and nums[0] > nums[1]:
        raise ValueError("`pos` start must be <= end.")


def col_cell(
    pos,
    label: str = "",
    align: str | None = None,
    bold: bool = False,
    italic: bool = False,
    underline: bool = False,
    border: Border | None = None,
) -> _ColCellSpec:
    """Define one spanning column-header cell.

    Args:
        pos: A single 0-based column index, a ``(start, end)`` inclusive range,
            a column name, a ``(name, name)`` pair -- or a **selector
            function** of the data column names (see :func:`col_key`),
            answering which columns the cell covers: a list of bools, of
            0-based positions, or of column names.  It must match at least
            one column, and the matched columns must be adjacent.
        label: Cell text.
        align: ``"left"`` / ``"center"`` / ``"right"`` (defaults from the
            leftmost covered column's header alignment, then center).
        bold, italic, underline: Decoration flags.
        border: Optional per-cell :class:`~rtfreporter.borders.Border`.
    """
    if align is not None and align not in _ALIGN:
        raise ValueError('`align` must be None, "left", "center", or "right".')
    if border is not None and not isinstance(border, Border):
        raise TypeError("`border` must be None or a Border object.")
    _check_col_cell_pos(pos)
    if is_vector(pos) and not isinstance(pos, (list, tuple)):
        pos = as_list(pos)  # an array, a Series, an Index: R's vector
    if isinstance(label, (list, tuple)):
        # R: a longer label uses its first element, an empty one is ""
        label = label[0] if label else ""
    return _ColCellSpec(
        pos=pos,
        label="" if label is None else str(label),
        align=align,
        bold=bold,
        italic=italic,
        underline=underline,
        border=border,
    )


def rtf_col_header(*rows) -> list:
    """Collect column-header rows (top-to-bottom) for ``rtftable(col_header=...)``.

    Mirrors R's ``rtf_col_header(...)``.  Each argument is one header row: a
    list of label strings, or a list of :func:`col_cell` spanning cells.
    Returns a list of the rows (printed as R prints it) to pass as ``col_header``.

    Example:
        >>> hdr = rtf_col_header(
        ...     [col_cell(0, ""), col_cell((1, 2), "Treatment")],
        ...     ["Item", "N", "Mean"],
        ... )
    """
    # Label rows (lists of several strings) give one label per column, so
    # they must be the same length (R #594 E5); rows are counted from 1, as
    # the arguments are.
    is_lab = [isinstance(r, (list, tuple)) and len(r) > 1 and all(isinstance(v, str) for v in r)
              for r in rows]
    n_lab = [len(r) for r, lab in zip(rows, is_lab, strict=True) if lab]
    if len(set(n_lab)) > 1:
        which = ", ".join(str(i + 1) for i, lab in enumerate(is_lab) if lab)
        raise ValueError("rtf_col_header(): the label rows must have one label per column, "
                         f"so the same length; rows {which} have "
                         f"{', '.join(map(str, n_lab))} labels.")
    return ColHeader(rows)


class ColHeader(list):
    """What :func:`rtf_col_header` returns: a plain list of header rows that a
    table of several data frames takes as one header for them all (R's
    ``rtf_col_header`` class), and that prints as R's
    ``print.rtf_col_header()`` does (positions 0-based)."""

    def __repr__(self) -> str:
        n = len(self)
        out = [f"<rtf_col_header -- {n} row{'' if n == 1 else 's'}>"]
        for i, row in enumerate(self, start=1):
            if isinstance(row, dict):
                row = list(row.values())
            if isinstance(row, str):
                row = [row]
            if all(isinstance(v, str) for v in row):
                out.append(f"  [{i}] labels: " + ", ".join(f'"{v}"' for v in row))
                continue
            cells = []
            for c in row:
                if isinstance(c, dict):
                    pos, lab = (c.get("from"), c.get("to", c.get("from"))), c.get("label", "")
                else:
                    pos, lab = c.pos, c.label
                if callable(pos):
                    cells.append(f"{lab}@{_sel_text(pos)}")
                    continue
                pos = list(pos) if isinstance(pos, (list, tuple)) else [pos]
                if len(pos) == 1 or pos[0] == pos[1]:
                    cells.append(f"{lab}@{pos[0]}")
                else:
                    cells.append(f"{lab}@{pos[0]}-{pos[1]}")
            out.append(f"  [{i}] cells: " + ", ".join(cells))
        return "\n".join(out)

    __str__ = __repr__


@dataclass
class HeaderRow:
    """One column-header row: either plain labels or spanning cells."""

    kind: str  # "labels" | "spanning"
    labels: list[str] | None = None
    spans: list[SpanCell] | None = None


def _resolve_col(ref, names: list[str]) -> int:
    """Resolve a 0-based index or a column name to a 0-based index."""
    if isinstance(ref, str):
        if ref not in names:
            raise ValueError(f"Unknown column name {ref!r}.")
        return names.index(ref)
    idx = int(ref)
    if idx < 0 or idx >= len(names):
        raise ValueError(f"Column index {idx} out of range (0..{len(names) - 1}).")
    return idx


def col_key(key, sep: str | None = None, part: int = 0):
    """Select header columns by a column-name segment (R ``col_key()``).

    Returns a selector for :func:`col_cell`: data columns produced by a wide
    pivot are usually named ``<group><sep><sub-group>`` (``"Placebo____Day 1"``);
    the selector splits each name on ``sep`` and keeps the columns whose
    ``part``-th segment is one of ``key``, so a spanning cell is written in
    terms of the value it labels rather than of column numbers::

        col_cell(col_key("Placebo"), "Placebo\n(N=60)")
        col_cell(col_key("Day 1", part=1), "Day 1")

    Args:
        key: One segment value, or several.
        sep: The separator; ``None`` detects the one the names use (``"____"``,
            then tfrmt's delimiter), as ``as_rtftables(header_sep=)`` does.
        part: Which segment, **0-based** (0 = before the first separator);
            negative counts from the right (-1 = the last).
    """
    keys = [key] if isinstance(key, str) or key is None else list(key)
    if not keys or not all(isinstance(k, str) and k for k in keys):
        raise ValueError("`key` must be one or more non-empty strings.")
    if sep is not None and (not isinstance(sep, str) or not sep):
        raise ValueError("`sep` must be None or a single non-empty string.")
    if isinstance(part, bool) or not isinstance(part, int):
        raise ValueError("`part` must be an integer.")

    def segment(names):
        use = sep
        if use is None:
            from .adapters import _DEFAULT_HEADER_SEPS

            use = next((c for c in _DEFAULT_HEADER_SEPS if any(c in n for n in names)),
                       _DEFAULT_HEADER_SEPS[0])
        out = []
        for n in names:
            bits = str(n).split(use)
            out.append(bits[part] if -len(bits) <= part < len(bits) else None)
        return out

    def select(names):
        return [s is not None and s in keys for s in segment(names)]

    select.rtf_sel_label = "col_key(" + ", ".join(f'"{k}"' for k in keys) + ")"
    select.rtf_sel_choices = lambda names: list(dict.fromkeys(
        s for s in segment(names) if s is not None))
    return select


def _resolve_col_sel(sel, names: list[str]) -> tuple[int, int]:
    """Resolve a selector ``pos`` to a contiguous ``(start, end)`` range (R
    ``.resolve_col_sel()``)."""
    lab = getattr(sel, "rtf_sel_label", "The `pos` selector")
    hit = list(sel(list(names)))
    if hit and all(isinstance(h, bool) for h in hit):
        if len(hit) != len(names):
            raise ValueError(f"{lab} returned {len(hit)} logical values for "
                             f"{len(names)} data columns.")
        j = [i for i, h in enumerate(hit) if h]
    elif all(isinstance(h, str) for h in hit):
        unknown = [h for h in hit if h not in names]
        if unknown:
            raise ValueError(f"{lab} returned unknown column name(s): "
                             + ", ".join(f'"{h}"' for h in unknown) + ".")
        j = [names.index(h) for h in hit]
    elif all(isinstance(h, int) and not isinstance(h, bool) for h in hit):
        j = [int(h) for h in hit]
    else:
        raise ValueError(f"{lab} must return a logical, integer or character vector.")
    j = sorted(set(j))
    if not j:
        ch = getattr(sel, "rtf_sel_choices", None)
        avail = ch(list(names)) if callable(ch) else list(names)
        raise ValueError(f"{lab} matched no data columns. Available "
                         f"{'keys' if callable(ch) else 'columns'}: "
                         + ", ".join(f'"{a}"' for a in avail) + ".")
    if j[0] < 0 or j[-1] >= len(names):
        raise ValueError(f"{lab} matched positions outside the data column range "
                         f"0..{len(names) - 1}.")
    if j != list(range(j[0], j[-1] + 1)):
        runs, start = [], j[0]
        for a, b in zip(j, j[1:] + [None], strict=True):
            if b is None or b != a + 1:
                runs.append(str(start) if start == a else f"{start}-{a}")
                start = b
        raise ValueError(f"{lab} matched non-adjacent data columns ({', '.join(runs)}); "
                         "a header cell can only span a contiguous range.")
    return j[0], j[-1]


def _resolve_cell_ref(ref, names: list[str]) -> int:
    """One ``pos`` element as a 0-based position (R ``.resolve_cell_pos()``)."""
    if isinstance(ref, str):
        if ref not in names:
            raise ValueError(f'`pos` column name "{ref}" not found in data columns. '
                             "Available: " + ", ".join(f'"{n}"' for n in names) + ".")
        if names.count(ref) > 1:
            raise ValueError(f'`pos` column name "{ref}" is ambiguous '
                             f"(matches {names.count(ref)} columns).")
        return names.index(ref)
    return int(ref)


def _resolve_span_cell(spec: _ColCellSpec, names: list[str]) -> SpanCell:
    pos = spec.pos
    if callable(pos):
        start, end = _resolve_col_sel(pos, names)
    elif isinstance(pos, (list, tuple)):
        if len(pos) == 1:
            start = end = _resolve_cell_ref(pos[0], names)
        elif len(pos) == 2:
            start = _resolve_cell_ref(pos[0], names)
            end = _resolve_cell_ref(pos[1], names)
        else:
            raise ValueError("`pos` must be a scalar or a length-2 integer vector.")
    else:
        start = end = _resolve_cell_ref(pos, names)
    # R .pos_row_to_spans()'s checks, 0-based
    if start > end:
        raise ValueError(f"`pos` start ({start}) must be <= end ({end}).")
    if start < 0 or end >= len(names):
        raise ValueError(f"`pos` {start}-{end} outside data column range "
                         f"0..{len(names) - 1}.")
    return SpanCell(
        start=start,
        end=end,
        label=spec.label,
        align=spec.align,
        bold=spec.bold,
        italic=spec.italic,
        underline=spec.underline,
        border=spec.border,
    )


def _is_legacy_cell(c) -> bool:
    """R's spanning cell written as a list: ``{"from": , "to": , "label": }``
    (0-based here), with any of col_cell()'s decorations."""
    return isinstance(c, dict) and "from" in c


def _is_span_row(row) -> bool:
    if isinstance(row, (list, tuple)) and row:
        return all(isinstance(c, (_ColCellSpec, SpanCell)) or _is_legacy_cell(c) for c in row)
    return False


def _has_header(col_header) -> bool:
    """Whether a ``col_header`` argument writes a header: ``None`` writes the
    column names; only an empty one writes none (R #871)."""
    if col_header is None:
        return True
    try:
        return len(col_header) > 0
    except TypeError:
        return True


def _normalize_col_header(col_header, ncols: int, names: list[str]) -> list[HeaderRow]:
    """Normalise the ``col_header`` argument to a list of :class:`HeaderRow`."""
    if col_header is None:
        return [HeaderRow(kind="labels", labels=list(names))]
    if is_vector(col_header):  # an array, a Series, an Index: R's vector
        col_header = as_list(col_header)

    # A flat list of strings -> a single label row.
    if isinstance(col_header, (list, tuple)) and col_header and all(
        isinstance(c, str) for c in col_header
    ):
        _check_label_row_length(col_header, 1, ncols, names)
        return [HeaderRow(kind="labels", labels=_pad_labels(list(col_header), ncols))]

    # A single named label row (R #453).
    if isinstance(col_header, dict):
        return [_named_label_row(col_header, names)]

    # A single spanning row given directly.
    if _is_span_row(col_header):
        return [_span_header_row(col_header, names)]

    # Otherwise a list of rows.
    rows: list[HeaderRow] = []
    for i, row in enumerate(col_header, start=1):
        if _is_span_row(row):
            rows.append(_span_header_row(row, names))
        elif isinstance(row, HeaderRow):
            rows.append(row)
        elif isinstance(row, dict):
            rows.append(_named_label_row(row, names))
        elif not is_vector(row):
            raise ValueError("`col_header` must be None, character, or a list.")
        else:
            row = as_list(row)
            labels = [("" if x is None else str(x)) for x in row]
            _check_label_row_length(labels, i, ncols, names)
            rows.append(HeaderRow(kind="labels", labels=_pad_labels(labels, ncols)))
    return rows


def _check_label_row_length(row, i: int, ncols: int, names: list[str]) -> None:
    """A positional label row gives one label per column (R
    ``.check_label_row_length()``, #594 E4); a single label is allowed."""
    if len(row) > 1 and len(row) != ncols:
        cols = f" ({', '.join(names)})" if names else ""
        raise ValueError(
            f"`col_header` row {i} has {len(row)} label{'' if len(row) == 1 else 's'} but the "
            f"table has {ncols} column{'' if ncols == 1 else 's'}{cols}.  Give one label per "
            f"column, or name the ones to change: {{\"{names[0] if names else 'col'}\": "
            '"..."}.')


def _named_label_row(row: dict, names: list[str]) -> HeaderRow:
    """A label row that says which column each label belongs to (R #453): it
    may be shorter than the table, and the columns it does not mention keep
    their own name.  An unknown column is an error."""
    unknown = [k for k in row if k not in names]
    if unknown:
        raise ValueError(
            f'col_header: unknown column name "{unknown[0]}". Available: '
            + ", ".join(f'"{n}"' for n in names) + "."
        )
    return HeaderRow(kind="labels", labels=[
        ("" if row[n] is None else str(row[n])) if n in row else n for n in names])


def check_col_header_width(header, ncols: int, arg: str = "col_header") -> None:
    """An UNNAMED label row carries one label per printed column (R #435):
    a header written for the whole table and applied after the column split
    no longer fits, and printing the first labels would say nothing.  A named
    row (a dict) and a row of :func:`col_cell` cells carry their own
    coordinates and are not checked."""
    if header is None:
        return
    if isinstance(header, (list, tuple)) and header and all(isinstance(c, str) for c in header):
        rows = [header]
    elif isinstance(header, (list, tuple)):
        rows = list(header)
    else:
        rows = [header]
    for row in rows:
        if not (isinstance(row, (list, tuple)) and row and all(isinstance(c, str) for c in row)):
            continue
        if len(row) <= 1 or len(row) == ncols:
            continue
        raise ValueError(
            f"`{arg}`: the label row has {len(row)} labels but the table has "
            f"{ncols} printed column{'' if ncols == 1 else 's'}.\n  A header row "
            "carries one label per column.  After `paginate_cols()` each page "
            "keeps only its own columns, so a header written for the whole table "
            "no longer fits: set it BEFORE the column split (it is then sliced per "
            "page, spanning cells included), pass it as "
            "`paginate_cols(col_header=)`, or give each page its own header."
        )


def _read_attr_blank_rows(data):
    """Read a ``rtf_blank_rows`` attribute off ``data`` (pandas ``.attrs`` or Frame)."""
    # A Frame / stub result carrying blank positions from set_blank_rows().
    fbr = getattr(data, "blank_rows", None)
    if fbr is not None and not hasattr(data, "columns"):
        return fbr
    attrs = getattr(data, "attrs", None)
    if isinstance(attrs, dict):
        return attrs.get("rtf_blank_rows")
    return None


def _span_header_row(row, names: list[str]) -> HeaderRow:
    """A row of cells as the renderer takes it (R ``.pos_row_to_spans()``):
    sorted by first column, and every column no cell covers filled by an
    empty cell -- one per run of uncovered columns -- so each column is
    covered exactly once."""
    spans = []
    # R (rtftable.R) leaves a row whose first cell is a legacy
    # list(from =, to =, label =) cell as it is: a column no cell covers is
    # not filled, and renders as an empty left-aligned cell.
    legacy = bool(row) and _is_legacy_cell(row[0])
    for cell in row:
        if _is_legacy_cell(cell):
            cell = dict(cell)
            start = cell.pop("from")
            end = cell.pop("to", start)
            cell = col_cell((start, end), **cell)
        if isinstance(cell, SpanCell):
            spans.append(cell)
        else:
            spans.append(_resolve_span_cell(cell, names))
    spans.sort(key=lambda c: c.start)
    out, nxt = [], 0
    for c in spans:
        if c.start < nxt:
            raise ValueError(f"`pos` {c.start}-{c.end} overlaps the previous cell "
                             f"(which ended at column {nxt - 1}).")
        if c.start > nxt and not legacy:
            out.append(SpanCell(nxt, c.start - 1, ""))
        out.append(c)
        nxt = c.end + 1
    if names and nxt < len(names) and not legacy:
        out.append(SpanCell(nxt, len(names) - 1, ""))
    return HeaderRow(kind="spanning", spans=out)


def _pad_labels(labels: list[str], ncols: int) -> list[str]:
    labels = list(labels)
    if len(labels) < ncols:
        labels += [""] * (ncols - len(labels))
    return labels[:ncols]


def _normalize_row_title(row_title, ncols: int, names: list[str]) -> list[int]:
    """Resolve ``row_title`` to a list of 0-based row-heading column indices.

    ``None`` (default) means the first column only.  Otherwise a single
    index/name or an iterable of indices/names (all 0-based).
    """
    if row_title is None:
        return [0] if ncols else []
    from ._rtext import is_logical

    refs = as_list(row_title) if is_vector(row_title) else [row_title]
    # R's messages: names, else whole positions (0-based here), else neither
    if refs and all(isinstance(r, str) for r in refs):
        bad = [r for r in refs if r not in names]
        if bad:
            raise ValueError(f"`row_title` column(s) not found in data: {', '.join(bad)}")
    elif all(isinstance(r, numbers.Real) and not is_logical(r) and r == r for r in refs):
        if any(r < 0 or r > ncols - 1 for r in refs):
            raise ValueError(f"`row_title` indices must be within 0..{ncols - 1}.")
    else:
        raise ValueError("`row_title` must be None, an integer vector, or column names.")
    out: list[int] = []
    for ref in refs:
        out.append(_resolve_col(ref if isinstance(ref, str) else int(ref), names))
    return sorted(set(out))


def _default_aligns_from_row_title(row_title_idx: list[int], ncols: int) -> list[str]:
    """Row-heading columns default to ``"left"``; every other column ``"center"``."""
    heading = set(row_title_idx)
    return ["left" if i in heading else "center" for i in range(ncols)]


def _apply_table_style(
    style,
    border,
    table_align,
    cell_padding_left_twips,
    cell_padding_right_twips,
    row_height_twips,
    header_row_height_twips,
    markup,
):
    """Fold a shared ``style`` object's defaults under explicit arguments.

    ``style`` is any object (e.g. from :func:`~rtfreporter.rtf_table_style`)
    exposing a subset of the recognised attributes.  An explicit argument always
    wins over the corresponding style attribute; the style only fills in values
    left at their default (``None``, or ``"tfl"`` for ``border``).  Returns the
    resolved ``(border, table_align, pad_l, pad_r, row_h, header_row_h, markup,
    style_aligns)`` tuple.
    """

    def g(name):
        return getattr(style, name, None)

    if border == "tfl" and g("border") is not None:
        border = g("border")
    if cell_padding_left_twips is None and g("cell_padding_left_twips") is not None:
        cell_padding_left_twips = g("cell_padding_left_twips")
    if cell_padding_right_twips is None and g("cell_padding_right_twips") is not None:
        cell_padding_right_twips = g("cell_padding_right_twips")
    if row_height_twips is None and g("row_height_twips") is not None:
        row_height_twips = g("row_height_twips")
    if header_row_height_twips is None and g("header_row_height_twips") is not None:
        header_row_height_twips = g("header_row_height_twips")
    if markup is None and g("markup") is not None:
        markup = g("markup")
    # `table_align` has no ``None`` default; the style fills in only when the
    # argument is still at its factory default ("left").
    if isinstance(table_align, _Default) and g("table_align") is not None:
        table_align = g("table_align")

    style_aligns = None
    if g("align") is not None:
        style_aligns = g("align")
    return (
        border,
        table_align,
        cell_padding_left_twips,
        cell_padding_right_twips,
        row_height_twips,
        header_row_height_twips,
        markup,
        style_aligns,
    )


def _normalize_col_spec(
    col_spec,
    ncols: int,
    names: list[str],
    col_header_align=None,
    default_aligns=None,
    default_spec: ColSpec | None = None,
) -> list[ColSpec]:
    """Build a per-column list of :class:`ColSpec` from user input.

    ``default_aligns`` (one entry per column) seeds the body alignment of any
    column whose alignment is not set explicitly by ``col_spec``; it is derived
    from ``row_title`` (see :func:`_default_aligns_from_row_title`).
    ``default_spec`` seeds the per-column decoration defaults (e.g. from a shared
    ``style``); explicit ``col_spec`` entries override it.
    """
    base = default_spec if default_spec is not None else ColSpec()
    specs = [replace(base) for _ in range(ncols)]

    if col_spec is not None and not is_vector(col_spec):
        raise TypeError("`col_spec` must be a list.")
    if col_spec is not None:
        col_spec = as_list(col_spec)
    if col_spec:
        for entry in col_spec:
            if isinstance(entry, ColSpec):
                # Positional ColSpec objects require an explicit index elsewhere;
                # accept a (index, ColSpec) tuple form too.
                raise TypeError(
                    "Pass col_spec entries as dicts with a 'col' key, "
                    "or use style_cols() after construction."
                )
            if not isinstance(entry, dict) or entry.get("col") is None:
                msg = "Each element of `col_spec` must be a list with a `col` key."
                raise (ValueError if isinstance(entry, dict) else TypeError)(msg)
            entry = dict(entry)
            col = entry.pop("col", None)
            # R's messages, its positions 0-based
            if isinstance(col, str) and col not in names:
                raise ValueError(f"col_spec col '{col}' not found in data.")
            if (not isinstance(col, (str, bool)) and isinstance(col, numbers.Integral)
                    and not 0 <= col < len(names)):
                raise ValueError(f"col_spec col index {col} out of range "
                                 f"(0..{len(names) - 1}).")
            idx = _resolve_col(col, names)
            cur = specs[idx]
            specs[idx] = replace(cur, **_validate_spec_fields(entry))

    # Seed the body alignment default from row_title where not set explicitly.
    if default_aligns is not None:
        for i, spec in enumerate(specs):
            if spec.align is None:
                specs[i] = replace(spec, align=default_aligns[i])

    # header_align cascade: explicit spec header_align > col_header_align >
    # the column's body align > center (resolved lazily in the renderer, but we
    # seed a sensible default here for spanning inheritance).
    aligns = _resolve_header_align(col_header_align, ncols)
    for i, spec in enumerate(specs):
        if spec.header_align is None:
            if aligns is not None and aligns[i] is not None:
                specs[i] = replace(spec, header_align=aligns[i])
            elif spec.align is not None:
                specs[i] = replace(spec, header_align=spec.align)
    return specs


def _validate_spec_fields(entry: dict) -> dict:
    allowed = {
        "align",
        "bold",
        "italic",
        "underline",
        "indent_twips",
        "color",
        "border",
        "header_align",
        "header_bold",
        "header_italic",
        "background",
        "header_background",
        "header_color",
    }
    unknown = set(entry) - allowed
    if unknown:
        raise ValueError(f"Unknown col_spec field(s): {sorted(unknown)}.")
    for k in ("align", "header_align"):
        if entry.get(k) is not None and entry[k] not in _ALIGN:
            raise ValueError(f'`{k}` must be one of {_ALIGN}.')
    return entry


def _resolve_header_align(col_header_align, ncols):
    if col_header_align is None:
        return None
    if isinstance(col_header_align, str):
        return [col_header_align] * ncols
    lst = as_list(col_header_align)
    if len(lst) != ncols:
        raise ValueError(f"`col_header_align` must have length 1 or {ncols}.")
    return lst


def _resolve_blank_rows(blank_rows, column_names, rows) -> list[int]:
    """Resolve a public blank-row spec to internal positions.

    Accepts (any of, mixed in a list -- positions are unioned):

    * a 0-based integer ``i`` meaning "insert a blank row **after** data row
      ``i``";
    * the sentinel :data:`~rtfreporter.blank_rows.BEFORE_FIRST` (before the
      first row) or :data:`~rtfreporter.blank_rows.AFTER_LAST` (after the last
      row);
    * a :class:`~rtfreporter.blank_rows.BlankRowsByChange` /
      :class:`~rtfreporter.blank_rows.BlankRowsByRule` spec.

    A bare negative integer is rejected with a message pointing at
    ``AFTER_LAST``.  The returned list uses the *internal* convention (position
    ``p`` in ``0..nrows`` means "insert before data row ``p``"; ``0`` is before
    the first row and ``nrows`` is after the last row).
    """
    from .blank_rows import (
        AFTER_LAST,
        BEFORE_FIRST,
        BlankRowsByChange,
        BlankRowsByRule,
        _BlankRowSentinel,
    )

    if blank_rows is None:
        return []
    nrows = len(rows)
    positions: set[int] = set()

    def add(item):
        if item is BEFORE_FIRST:
            positions.add(0)
        elif item is AFTER_LAST:
            positions.add(nrows)
        elif isinstance(item, _BlankRowSentinel):  # pragma: no cover - defensive
            raise ValueError(f"Unknown blank-row sentinel {item!r}.")
        elif isinstance(item, (BlankRowsByChange, BlankRowsByRule)):
            positions.update(item.positions(column_names, rows))
        elif isinstance(item, set) or is_vector(item):
            for x in (item if isinstance(item, set) else as_list(item)):
                add(x)
        elif isinstance(item, bool):
            raise TypeError("`blank_rows` positions must be integers, not bool.")
        elif isinstance(item, str):
            raise ValueError(
                "`blank_rows` string shorthand is only resolved by as_rtftables(); "
                f"got {item!r}. Use blank_rows_by_change() here instead."
            )
        elif not isinstance(item, numbers.Real):
            # R .resolve_blank_rows(): none of the accepted forms
            raise ValueError("Unrecognised `blank_rows` specification.")
        else:
            f = float(item)
            if not math.isfinite(f) or f != math.trunc(f):
                frac.append(item)
                return
            iv = int(item)
            if iv < 0:
                raise ValueError(
                    "`blank_rows` positions are 0-based; a bare negative integer "
                    "is not allowed. Use the AFTER_LAST sentinel to add a blank "
                    "row after the last data row."
                )
            if iv > nrows - 1:
                out.append(iv)
            # Public i ("after data row i") -> internal i + 1 ("before row i+1").
            positions.add(iv + 1)

    out: list[int] = []
    frac: list = []
    add(blank_rows)
    if frac:
        # not a whole number: an error naming the positions, as in R
        # (R .check_blank_positions(), #853); before, it was truncated (#79)
        raise ValueError(
            "`blank_rows` positions must be whole numbers (0 before the first row, "
            "k after row k, AFTER_LAST after the last), not "
            f"{', '.join(str(v) for v in frac)}."
        )
    if out:
        # past the table's last row: an error naming the positions, as in R
        # (R .check_blank_positions(), #853)
        raise ValueError(
            f"`blank_rows` position{'s' if len(out) > 1 else ''} "
            f"{', '.join(str(v) for v in out)} out of range: the table has {nrows} "
            f"row{'' if nrows == 1 else 's'} (positions 0..{nrows - 1}, or AFTER_LAST "
            "for after the last row)."
        )
    return sorted(p for p in positions if 0 <= p <= nrows)


@dataclass(repr=False)
class RtfTable:
    """A rendered-ready clinical table model.

    Construct via :func:`rtftable` (or an adapter such as
    :func:`~rtfreporter.adapters.as_rtftable`).  Instances are treated as
    immutable by the style verbs, which return modified copies.
    """

    column_names: list[str]
    rows: list[list[Any]]
    col_header: list[HeaderRow]
    col_spec: list[ColSpec]
    border: TableBorder | None = None
    blank_rows: list[int] = field(default_factory=list)
    col_rel_width: list[float] | None = None
    column_widths_twips: list[int] | None = None
    table_width_twips: int | None = None
    table_width_pct_of_writable: float | None = None
    table_align: str = "left"
    row_height_twips: int | None = None
    #: Per-table typography (R #299); None inherits the document's.
    font_size_half_points: int | None = None
    font: str | dict | None = None
    row_height_exact: bool = False
    header_row_height_twips: int | None = None
    blank_row_height_twips: int | None = None
    cell_padding_left_twips: int | None = None
    cell_padding_right_twips: int | None = None
    cell_padding_top_twips: int | None = None
    cell_padding_bottom_twips: int | None = None
    cell_valign: str = "bottom"
    cell_styles: list | None = None
    blank_row_normalize: frozenset = field(default_factory=lambda: frozenset({"detect", "collapse"}))
    markup: frozenset | None = None
    titles: list[str] | None = None
    footnotes: list[str] | None = None
    name: str | None = None
    #: The row-heading columns (``rtftable(row_title=)``).
    row_title: list[int] | None = None
    #: The page's keys (R ``rtf_paginate_meta``): the value a ``by_value``
    #: split cut it for, and its ``page_by`` value.
    page_group: str | None = None
    page_by: str | None = None
    #: Which page of its table this is, from 1 (R ``rtf_paginate_meta$page_index``):
    #: ``rtf_tables()`` keeps the pages of one table together by it.
    page_index: int | None = None
    #: The columns the page was cut on and its value of each (R
    #: ``rtf_paginate_meta$page_values``), what a ``{<column>}`` token in a
    #: title, footnote, header or footer is filled from; ``None``: none.
    page_values: dict | None = None
    #: The page's own title / footnote block border (R's ``rtf_titles_border`` /
    #: ``rtf_footnotes_border`` attributes): ``rtf_tables()`` keeps it with the
    #: page's content, and it wins over the document's (``rtf_titles(border=)``,
    #: ``rtf_style()``); ``None``: the document's.
    titles_border: object | None = None
    footnotes_border: object | None = None
    #: set_decimal_split(): the columns whose data cells split at the
    #: decimal mark, and how (R ``tbl$decimal_split``).
    decimal_split: dict | None = None
    #: The whole-table settings whose default is a value, not ``None``, that
    #: were left at it (``table_align``, ``cell_valign``, ``row_height_exact``):
    #: an ``rtf_style()`` table section may set these (R ``style_defaulted``).
    style_defaulted: tuple = ()
    #: A table of several data frames (R ``rtftable(list(df1, df2))``): the
    #: number of rows of each, in order -- ``rows`` holds them one after the
    #: other -- and the header of each (R ``data_list`` / ``col_header_list``).
    #: ``None`` for a table of one data frame.
    section_sizes: list[int] | None = None
    #: The column names of each of those data frames.
    section_names: list[list[str]] | None = None
    col_header_list: list[list[HeaderRow] | None] | None = None
    #: Whether a table of several data frames has a header of its own (R: its
    #: ``col_header`` is set, by ``set_col_header()`` / ``add_header_row()``),
    #: which ``style_header()`` needs.  ``col_header`` holds the first data
    #: frame's either way.
    multi_header_set: bool = False
    #: Whether the table was given a column header (R: its ``col_header`` is
    #: not ``NULL``): ``rtftable(col_header=)``, an adapter's header,
    #: ``set_col_header()``, ``add_header_row()`` or ``style_header()``.
    #: ``print()`` and ``header_map()`` show only a header that was given.
    col_header_given: bool = False

    @property
    def ncols(self) -> int:
        return len(self.column_names)

    @property
    def nrows(self) -> int:
        return len(self.rows)

    def copy(self) -> RtfTable:
        """Return a shallow structural copy safe for style-verb mutation."""
        return replace(
            self,
            column_names=list(self.column_names),
            rows=[list(r) for r in self.rows],
            col_header=list(self.col_header),
            col_spec=[replace(s) for s in self.col_spec],
            blank_rows=list(self.blank_rows),
            section_sizes=(list(self.section_sizes) if self.section_sizes is not None
                           else None),
            col_header_list=([None if h is None else list(h) for h in self.col_header_list]
                             if self.col_header_list is not None else None),
        )

    @property
    def is_multi(self) -> bool:
        """Whether the table holds several data frames (R ``data_list``)."""
        return self.section_sizes is not None

    def sections(self) -> list[RtfTable]:
        """The table as one table per data frame: its rows, header and cell
        styles each, the rest shared (R's render loop over ``data_list``).  A
        table of one data frame is the only one."""
        if self.section_sizes is None:
            return [self]
        out, off = [], 0
        cs = self.cell_styles
        for i, n in enumerate(self.section_sizes):
            out.append(replace(
                self, rows=self.rows[off:off + n],
                col_header=_section_header(self.col_header_list[i], self.ncols,
                                           self.section_names[i]),
                cell_styles=(cs[off:off + n] if cs is not None and off < len(cs) else None),
                section_sizes=None, section_names=None, col_header_list=None,
            ))
            off += n
        return out

    # -- print / format / summary / plot (R's S3 methods) ---------------------

    def format(self, n=10) -> list[str]:
        """The table as console lines -- the column headers (spanning ones
        too), the first ``n`` rows under each column's alignment and rules
        where the border zones are set (R ``format.rtftable()``).  ``n`` may
        be ``float("inf")`` for every row."""
        from ._print import format_lines

        return format_lines(self, n)

    def __str__(self) -> str:
        """What ``print()`` shows (R ``print.rtftable()``): the lines of
        :meth:`format`, then the metadata block of :meth:`summary`."""
        from ._print import print_text

        return print_text(self).rstrip("\n")

    __repr__ = __str__

    def summary(self) -> str:
        """The metadata block on its own (R ``summary.rtftable()``):
        dimensions, column labels, row-title columns, border and width mode,
        and the title / footnote counts."""
        from ._print import meta_lines

        return "\n".join(meta_lines(self))

    def plot(self, width: float = 8, ax=None):
        """A wireframe of the layout (R ``plot.rtftable()``): the header and
        data bands, column guides at their relative widths and the header /
        last-row rules.  Needs matplotlib; returns the Axes."""
        from ._print import plot_table

        return plot_table(self, width=width, ax=ax)

    # -- R's piped verbs as methods (#64) -------------------------------------
    # Each calls the function of the same name with this table first and
    # returns what it returns, so ``tbl.set_col_header(...).style_zone(...)``
    # chains as R's ``tbl |> set_col_header(...) |> style_zone(...)`` does.

    def set_col_header(self, *args, **kwargs):
        """Method form of :func:`~rtfreporter.set_col_header` (``self`` is ``x``)."""
        from .post_hoc import set_col_header

        return set_col_header(self, *args, **kwargs)

    def add_header_row(self, *args, **kwargs):
        """Method form of :func:`~rtfreporter.add_header_row` (``self`` is ``x``)."""
        from .post_hoc import add_header_row

        return add_header_row(self, *args, **kwargs)

    def collapse_repeats(self, *args, **kwargs):
        """Method form of :func:`~rtfreporter.collapse_repeats` (``self`` is ``x``)."""
        from .post_hoc import collapse_repeats

        return collapse_repeats(self, *args, **kwargs)

    def paginate_cols(self, *args, **kwargs):
        """Method form of :func:`~rtfreporter.paginate_cols` (``self`` is ``x``)."""
        from .paginate_cols import paginate_cols

        return paginate_cols(self, *args, **kwargs)

    def set_decimal_split(self, *args, **kwargs):
        """Method form of :func:`~rtfreporter.set_decimal_split` (``self`` is ``x``)."""
        from .style_verbs import set_decimal_split

        return set_decimal_split(self, *args, **kwargs)

    def style_body(self, *args, **kwargs):
        """Method form of :func:`~rtfreporter.style_body` (``self`` is ``x``)."""
        from .style_verbs import style_body

        return style_body(self, *args, **kwargs)

    def style_cols(self, *args, **kwargs):
        """Method form of :func:`~rtfreporter.style_cols` (``self`` is ``x``)."""
        from .style_verbs import style_cols

        return style_cols(self, *args, **kwargs)

    def style_header(self, *args, **kwargs):
        """Method form of :func:`~rtfreporter.style_header` (``self`` is ``x``)."""
        from .style_verbs import style_header

        return style_header(self, *args, **kwargs)

    def style_zone(self, *args, **kwargs):
        """Method form of :func:`~rtfreporter.style_zone` (``self`` is ``x``)."""
        from .style_verbs import style_zone

        return style_zone(self, *args, **kwargs)

    def header_map(self, *args, **kwargs):
        """Method form of :func:`~rtfreporter.header_map` (``self`` is ``x``)."""
        from .post_hoc import header_map

        return header_map(self, *args, **kwargs)

    def rtf_columns(self, *args, **kwargs):
        """Method form of :func:`~rtfreporter.rtf_columns` (``self`` is ``x``)."""
        from .post_hoc import rtf_columns

        return rtf_columns(self, *args, **kwargs)

    def rtf_header_source(self, *args, **kwargs):
        """Method form of :func:`~rtfreporter.rtf_header_source` (``self`` is ``x``)."""
        from .post_hoc import rtf_header_source

        return rtf_header_source(self, *args, **kwargs)


def _check_widths(w, ncols: int) -> list[int]:
    """``column_widths_twips``: one positive whole number of twips per column
    (R ``.compute_cellx()``'s check, made here)."""
    from ._rtext import _is_whole

    w = as_list(w) if is_vector(w) else [w]
    if len(w) != ncols:
        raise ValueError(f"`column_widths_twips` length ({len(w)}) must match ncol ({ncols}).")
    if not all(_is_whole(x) and x > 0 for x in w):
        raise ValueError("`column_widths_twips` values must be positive whole numbers (twips).")
    return [int(x) for x in w]


def _check_rel_widths(w, ncols: int) -> list[float]:
    """``col_rel_width``: one finite number of zero or more per column (R
    ``.compute_cellx()``'s check, made here)."""
    import math

    from ._rtext import _is_number

    if isinstance(w, dict):
        # a named vector, as default_col_widths() gives: its values in order (R)
        w = list(w.values())
    w = as_list(w) if is_vector(w) else [w]
    if len(w) != ncols:
        raise ValueError(f"`col_rel_width` length ({len(w)}) must match ncol ({ncols}).")
    if not all(_is_number(x) and math.isfinite(x) and x >= 0 for x in w):
        raise ValueError("`col_rel_width` values must be positive.")
    return [float(x) for x in w]


def _check_rtftable_args(a: dict) -> None:
    """rtftable()'s argument checks, with R's messages."""
    from ._rtext import _is_whole, check_flag, check_twips

    if a["row_height_exact"] is not _DEFAULT_FALSE:
        check_flag(a["row_height_exact"], "row_height_exact")
    check_flag(a["read_attributes"], "read_attributes")
    for nm in ("table_width_twips", "row_height_twips", "header_row_height_twips",
               "blank_row_height_twips", "cell_padding_left_twips",
               "cell_padding_right_twips", "cell_padding_top_twips",
               "cell_padding_bottom_twips"):
        check_twips(a[nm], nm)
    fs = a["font_size_half_points"]
    if fs is not None and (not _is_whole(fs) or fs < 1):
        raise ValueError("`font_size_half_points` must be a single positive integer "
                         "(half-points).")
    cha = a["col_header_align"]
    if cha is not None:
        vals = as_list(cha) if is_vector(cha) else [cha]
        if not all(v in ("left", "center", "right") for v in vals):
            raise ValueError('`col_header_align` values must be "left", "center", '
                             'or "right".')
    brn = a["blank_row_normalize"]
    if brn is not None:
        from ._rtext import check_token_vector
        vals = check_token_vector(brn, "blank_row_normalize",
                                  'c("detect", "collapse") (or "none" / None)')
        vals = [] if vals == ["none"] else vals
        bad = [v for v in vals if v not in ("detect", "collapse")]
        if bad:
            raise ValueError('`blank_row_normalize` must be a subset of c("detect", '
                             '"collapse") (or "none" / None); got: ' + ", ".join(map(str, bad)))


def rtftable(
    data,
    col_header=None,
    col_header_align=None,
    col_spec=None,
    row_title=None,
    border="tfl",
    blank_rows=None,
    read_attributes=True,
    style=None,
    col_rel_width=None,
    column_widths_twips=None,
    table_width_twips=None,
    table_width_pct_of_writable=None,
    table_width_pct=None,
    table_align=_DEFAULT_LEFT,
    row_height_twips=None,
    font_size_half_points=None,
    font=None,
    row_height_exact=_DEFAULT_FALSE,
    header_row_height_twips=None,
    blank_row_height_twips=None,
    cell_padding_left_twips=None,
    cell_padding_right_twips=None,
    cell_padding_top_twips=None,
    cell_padding_bottom_twips=None,
    cell_valign=_DEFAULT_BOTTOM,
    cell_styles=None,
    blank_row_normalize=("detect", "collapse"),
    markup=None,
    _blank_positions=None,
) -> RtfTable:
    """Build an :class:`RtfTable` from tabular data.

    Argument names follow the R ``rtftable()`` function.  All index-taking
    arguments are **0-based** (a deliberate divergence from R's 1-based indices).

    Args:
        data: A mapping of column name -> values, a ``(column_names, rows)``
            pair, a list of row dicts, or a pandas/polars DataFrame.  A list
            of data frames (DataFrames or dicts of columns) with the same
            number of columns is several tables, each with its own header,
            under shared widths, borders and styles (R
            ``rtftable(list(df1, df2))``); ``col_header`` is then one header
            for them all, or a list with one per data frame (``None``: its
            column names).  A list of dicts of scalars stays records.
        col_header: ``None`` (use column names), a flat list of label strings,
            a dict of column name -> label (a named row: the columns it does
            not name keep their own name), or a list of header rows (label
            lists, dicts, and/or lists of :func:`col_cell`; a cell may also be
            written ``{"from": 1, "to": 2, "label": "Treatment"}``, 0-based,
            as R's ``list(from = , to = , label = )``).
        col_header_align: A single alignment or one per column applied to the
            column headers.
        col_spec: A list of dicts, each with a ``col`` key (0-based index or
            name) plus any :class:`ColSpec` fields.
        row_title: Which column(s) are row-heading columns (0-based index/name
            or a list).  ``None`` (default) means the first column.  Row-heading
            columns default to ``"left"`` body alignment; every other column
            defaults to ``"center"``.  Explicit ``col_spec`` alignment overrides.
        border: ``"tfl"`` (default), ``"none"``/``None``, a
            :class:`~rtfreporter.borders.TableBorder`, or a
            :class:`~rtfreporter.borders.Border`.
        blank_rows: 0-based int positions (``i`` = after data row ``i``), the
            :data:`~rtfreporter.blank_rows.BEFORE_FIRST` /
            :data:`~rtfreporter.blank_rows.AFTER_LAST` sentinels, an iterable of
            those, or the output of :func:`blank_rows_by_change` /
            :func:`blank_rows_by_rule`.
        read_attributes: When ``True`` (default) and ``blank_rows`` is ``None``,
            fold a ``rtf_blank_rows`` attribute read off ``data`` (a pandas
            ``.attrs`` entry, as written by :func:`set_blank_rows`) into
            ``blank_rows``.
        cell_padding_top_twips, cell_padding_bottom_twips: Cell padding above /
            below the text, in twips (0 writes nothing); ``None`` inherits the
            document's ``rtf_style()``, else the option, else 0.
        style: An optional shared style object (see
            :func:`~rtfreporter.rtf_table_style`) providing defaults for
            ``border`` / ``table_align`` / padding / row heights / alignment;
            explicit arguments always override.
        table_width_twips: Total table width in twips.
        table_width_pct_of_writable: Table width as a fraction ``(0, 1]`` of the
            writable page width.
        table_width_pct: Table width as a percentage ``(0, 100]`` of writable
            width (convenience alias for ``table_width_pct_of_writable * 100``).
            Given together with ``table_width_pct_of_writable``, this one is
            used; given with ``table_width_twips``, the twips win.
    """
    _check_rtftable_args(locals())
    if blank_row_normalize is None or blank_row_normalize == "none":
        blank_row_normalize = ()
    elif isinstance(blank_row_normalize, str):
        blank_row_normalize = (blank_row_normalize,)
    frames = _multi_frames(data)
    section_sizes = None
    if frames is not None:
        # Several data frames (R multi-DF mode): one table each, the columns
        # of the first naming them all.
        read = [_coerce_data(f) for f in frames]
        if len({len(nm) for nm, _ in read}) > 1:
            raise ValueError("All data frames in `data` must have the same number of columns.")
        column_names = list(read[0][0])
        rows = [r for _, rr in read for r in rr]
        section_sizes = [len(rr) for _, rr in read]
        section_names = [list(nm) for nm, _ in read]
    else:
        column_names, rows = _coerce_data(data)
    ncols = len(column_names)
    # the whole-table settings left at their default: an rtf_style() table
    # section may set them (R ``style_defaulted``)
    style_defaulted = tuple(
        name for name, val in (
            ("table_align", table_align), ("cell_valign", cell_valign),
            ("row_height_exact", row_height_exact),
        ) if isinstance(val, _Default)
    )

    if style is not None:
        (
            border,
            table_align,
            cell_padding_left_twips,
            cell_padding_right_twips,
            row_height_twips,
            header_row_height_twips,
            markup,
            _style_aligns,
        ) = _apply_table_style(
            style,
            border,
            table_align,
            cell_padding_left_twips,
            cell_padding_right_twips,
            row_height_twips,
            header_row_height_twips,
            markup,
        )
        _style_default_spec = ColSpec(
            bold=bool(getattr(style, "bold", False)),
            italic=bool(getattr(style, "italic", False)),
            underline=bool(getattr(style, "underline", False)),
            header_bold=bool(getattr(style, "header_bold", False)),
            header_italic=bool(getattr(style, "header_italic", False)),
        )
        if col_header_align is None and getattr(style, "header_align", None) is not None:
            col_header_align = style.header_align
        # a style seeds the top / bottom padding only where it was left unset
        if cell_padding_top_twips is None:
            cell_padding_top_twips = getattr(style, "cell_padding_top_twips", None)
        if cell_padding_bottom_twips is None:
            cell_padding_bottom_twips = getattr(style, "cell_padding_bottom_twips", None)
    else:
        _style_aligns = None
        _style_default_spec = None

    if blank_rows is None and read_attributes and frames is None:
        blank_rows = _read_attr_blank_rows(data)
    # A spanned label row (stub_cols(label_span=True), R #312) is carried as a
    # per-row cell style, so it rides the machinery that already slices styles
    # per page.
    label_rows = (getattr(data, "label_rows", None)
                  if read_attributes and frames is None else None)
    if label_rows and not hasattr(data, "columns"):
        cell_styles = list(cell_styles) if cell_styles is not None else [None] * len(rows)
        for r in label_rows:
            if 0 <= r < len(cell_styles):
                cell_styles[r] = {**(cell_styles[r] or {}), "span_row": True}

    row_title_idx = _normalize_row_title(row_title, ncols, column_names)
    default_aligns = _default_aligns_from_row_title(row_title_idx, ncols)
    if _style_aligns is not None:
        if isinstance(_style_aligns, str):
            default_aligns = [_style_aligns] * ncols
        else:
            sa = list(_style_aligns)
            if len(sa) != ncols:
                raise ValueError("`style.align` length must equal the column count.")
            default_aligns = sa

    if frames is None:
        header_list = None
        header_rows = _normalize_col_header(col_header, ncols, column_names)
        has_header = _has_header(col_header)
    else:
        header_list = _normalize_multi_col_header(col_header, section_names, ncols)
        header_rows = _section_header(header_list[0], ncols, section_names[0])
        has_header = len(header_rows) > 0
    specs = _normalize_col_spec(
        col_spec, ncols, column_names, col_header_align, default_aligns,
        default_spec=_style_default_spec,
    )
    # Border: normalise to a TableBorder (or None for no borders), then expand
    # the whole-table shortcuts (outer / inside_h / inside_v) into the five
    # zones.  Whether the table has a header decides where the table's top
    # edge lands.  The default header drawn from the column names counts (R
    # #871): it is written as one, so the top rule goes above it; only an
    # empty header (``col_header=[]``) is none.
    border_resolved = expand_table_border(
        normalize_table_border(border),
        has_header=has_header,
    )
    # Raised here because it needs the shape of the table to know whether the
    # pre-0.5 reading would have produced anything different.
    warn_old_edge_reading(normalize_table_border(border), ncols=ncols, nrows=len(rows))

    if frames is not None:
        blank_positions = _multi_blank_rows(blank_rows)
    elif _blank_positions is not None:
        blank_positions = sorted(p for p in set(_blank_positions) if 0 <= p <= len(rows))
    else:
        blank_positions = _resolve_blank_rows(blank_rows, column_names, rows)

    # given both, table_width_pct wins (R FR-TB568)
    twpw = None

    def _num1(x):
        # R's suppressWarnings(as.numeric(x)) of one value: NaN when it is not one
        if isinstance(x, (bool, dict)) or is_vector(x):
            return float("nan")
        try:
            return float(x)
        except (TypeError, ValueError):
            return float("nan")

    if table_width_pct_of_writable is not None:
        frac = _num1(table_width_pct_of_writable)
        if not (0 < frac <= 1):
            raise ValueError("`table_width_pct_of_writable` must be a number in (0, 1].")
        twpw = frac
    if table_width_pct is not None:
        pct = _num1(table_width_pct)
        if not (0 < pct <= 100):
            raise ValueError("`table_width_pct` must be a number in (0, 100].")
        twpw = pct / 100.0

    if table_align not in _ALIGN:
        raise ValueError("`table_align` must be 'left', 'center', or 'right'.")
    if cell_valign not in ("top", "center", "bottom"):
        raise ValueError("`cell_valign` must be 'top', 'center', or 'bottom'.")

    if column_widths_twips is not None:
        column_widths_twips = _check_widths(column_widths_twips, ncols)
    if col_rel_width is not None:
        col_rel_width = _check_rel_widths(col_rel_width, ncols)

    if cell_styles is not None:
        if not is_vector(cell_styles):
            raise ValueError("`cell_styles` must be a list (one element per data row) or None.")
        cell_styles = as_list(cell_styles)
        if len(cell_styles) != len(rows):
            raise ValueError(f"`cell_styles` length ({len(cell_styles)}) must equal the "
                             f"number of data rows ({len(rows)}).")

    return RtfTable(
        column_names=column_names,
        rows=rows,
        col_header=header_rows,
        col_header_given=col_header is not None,
        col_spec=specs,
        border=border_resolved,
        blank_rows=blank_positions,
        col_rel_width=col_rel_width,
        column_widths_twips=column_widths_twips,
        table_width_twips=int(table_width_twips) if table_width_twips is not None else None,
        table_width_pct_of_writable=twpw,
        table_align=str(table_align),
        row_height_twips=int(row_height_twips) if row_height_twips is not None else None,
        font_size_half_points=check_font_size(font_size_half_points, "font_size_half_points"),
        font=check_font(font, "font"),
        row_height_exact=bool(row_height_exact),
        header_row_height_twips=(
            int(header_row_height_twips) if header_row_height_twips is not None else None
        ),
        blank_row_height_twips=(
            int(blank_row_height_twips) if blank_row_height_twips is not None else None
        ),
        cell_padding_left_twips=(
            int(cell_padding_left_twips) if cell_padding_left_twips is not None else None
        ),
        cell_padding_right_twips=(
            int(cell_padding_right_twips) if cell_padding_right_twips is not None else None
        ),
        cell_padding_top_twips=(
            int(cell_padding_top_twips) if cell_padding_top_twips is not None else None
        ),
        cell_padding_bottom_twips=(
            int(cell_padding_bottom_twips) if cell_padding_bottom_twips is not None else None
        ),
        cell_valign=str(cell_valign),
        cell_styles=cell_styles,
        blank_row_normalize=frozenset(blank_row_normalize or ()),
        markup=resolve_markup(markup) if markup is not None else None,
        row_title=row_title_idx,
        style_defaulted=style_defaulted,
        section_sizes=section_sizes,
        section_names=section_names if frames is not None else None,
        col_header_list=header_list,
    )


def _is_frame_like(x) -> bool:
    """A data frame, or a dict of columns (every value a sequence, not a
    scalar): what a list of several tables holds."""
    if isinstance(x, dict):
        return bool(x) and all(
            not isinstance(v, (str, bytes, dict)) and hasattr(v, "__len__")
            and hasattr(v, "__iter__") for v in x.values())
    if hasattr(x, "column_names") and hasattr(x, "rows"):
        return not hasattr(x, "col_spec")
    return hasattr(x, "columns") and (hasattr(x, "itertuples") or hasattr(x, "to_dict"))


def _multi_frames(data):
    """The data frames of ``rtftable(list(df1, df2))``, or ``None``.

    A list whose first item is a data frame -- a pandas / polars DataFrame,
    or a dict of columns -- is several tables (R's multi-DF mode); a list of
    dicts of scalars stays a list of records, one row each.
    """
    if not isinstance(data, (list, tuple)) or not data or not _is_frame_like(data[0]):
        return None
    for i, d in enumerate(data):
        if not _is_frame_like(d):
            raise ValueError(f"`data[{i}]` must be a data frame (a DataFrame or a dict "
                             "of columns).")
    return list(data)


def _is_header_rows_list(x) -> bool:
    """R ``.is_header_rows_list()``: a non-empty list of rows, each a list of
    labels or of :func:`col_cell` cells."""
    if not isinstance(x, (list, tuple)) or not x:
        return False
    return all(
        isinstance(r, HeaderRow) or _is_span_row(r)
        or (isinstance(r, (list, tuple)) and all(isinstance(v, str) for v in r))
        for r in x)


def _normalize_multi_col_header(col_header, names_list, ncols):
    """``col_header`` for several data frames: one header for them all, or
    one per data frame when it is a list as long as the data frames are,
    each a header of its own.  ``None`` for a data frame that has none: its
    column names are written (R ``.normalize_multi_col_header()``)."""
    n = len(names_list)
    ref = names_list[0]
    if col_header is None:
        return [None] * n

    def shared():
        h = _normalize_col_header(col_header, ncols, ref)
        return [list(h) for _ in range(n)]

    if isinstance(col_header, (ColHeader, str, dict)) or _is_span_row(col_header):
        return shared() if not isinstance(col_header, str) else [
            _normalize_col_header([col_header], ncols, ref) for _ in range(n)]
    if all(isinstance(c, str) for c in col_header):
        return shared()

    def per_df(h) -> bool:
        return (h is None or isinstance(h, (ColHeader, str))
                or (isinstance(h, (list, tuple)) and h and all(isinstance(v, str) for v in h))
                or _is_header_rows_list(h))

    if len(col_header) == n and all(per_df(h) for h in col_header):
        return [None if h is None else
                _normalize_col_header([h] if isinstance(h, str) else h, ncols, ref)
                for h in col_header]
    if not _is_header_rows_list(col_header):
        raise ValueError("Multi-row col_header must contain only character vectors "
                         "(lists of strings) and cell-spec rows (col_cell()).")
    return shared()


def _section_header(h, ncols, names) -> list[HeaderRow]:
    """One data frame's header: its own, else its column names."""
    return list(h) if h is not None else _normalize_col_header(None, ncols, names)


def _multi_blank_rows(blank_rows) -> list[int]:
    """Blank rows of a table of several data frames: positions only, applied
    within each (R multi-DF ``blank_rows``).  ``AFTER_LAST`` is kept as
    ``-1``: after the last row of each (R #1196)."""
    from .blank_rows import AFTER_LAST, BEFORE_FIRST, BlankRowsByChange, BlankRowsByRule

    if blank_rows is None:
        return []
    items = (list(blank_rows) if isinstance(blank_rows, (list, tuple, set))
             else [blank_rows])
    out: set[int] = set()
    for item in items:
        if isinstance(item, (BlankRowsByChange, BlankRowsByRule)):
            raise ValueError("In multi-DF mode, `blank_rows` must be an integer vector "
                             "of positions; by_change / by_rule specs are not supported.")
        if item is BEFORE_FIRST:
            out.add(0)
        elif item is AFTER_LAST:
            out.add(-1)
        elif isinstance(item, bool) or not isinstance(item, numbers.Integral) or item < 0:
            raise ValueError("`blank_rows` positions must be 0 or more (0-based: after "
                             "that row), BEFORE_FIRST or AFTER_LAST.")
        else:
            out.add(int(item) + 1)
    return sorted(out)


def _coerce_data(data, index=None) -> tuple[list[str], list[list[Any]]]:
    """Coerce accepted inputs to ``(column_names, rows)`` (see :mod:`._inputs`)."""
    # A pagination Frame / stub_cols result (duck-typed on its two fields).
    if hasattr(data, "column_names") and hasattr(data, "rows") and not hasattr(data, "columns"):
        return list(data.column_names), [list(r) for r in data.rows]
    got = read_input(data, index=index)
    return got.column_names, got.rows

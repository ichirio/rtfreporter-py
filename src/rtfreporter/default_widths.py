"""The column widths of a table that gives none (R ``R/default_widths.R``).

A program gives its widths (``col_rel_width``, ``column_widths_twips``).  One
that does not -- a draft, a quick look -- gets these, better than equal
columns:

* the row-heading columns (``row_title``, column 0 by default) as wide as
  their longest line with room (up to half again, or one and a half data
  columns), within a share of the table: 40% at most, less when there are
  many data columns (2 points less a column over four, 20% at the least), 5
  points more when the rows are indented (a hierarchy: SOC / PT, a statistic
  under its variable);
* the data columns share the rest equally;
* a data column whose longest cell does not fit its share is widened to fit,
  taken from the others as far as they stay wide enough for theirs.

Widths are counted in characters, for a table 120 characters wide (a
landscape page in a 9-point monospace font): the proportions are the same at
any page size, so a table split into column pages keeps them.
"""

from __future__ import annotations

import re
import unicodedata

from .catx import _as_text

_LINE_SPLIT = re.compile(r"\r\n|\r|\n")
_INDENTED = re.compile(r"^\s+\S")


def _nchar_width(text: str) -> int:
    """R's ``nchar(type = "width")``: a wide or full-width character is 2."""
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)


def _r_round(x: float, digits: int = 0) -> float:
    """R's ``round()`` (IEC 60559: a half to the even digit)."""
    return round(x, digits)


def _cells(column) -> list[str]:
    return [_as_text(v) for v in column]


def _longest_line(cells: list[str]) -> int:
    best = 0
    for x in cells:
        for line in _LINE_SPLIT.split(x):
            best = max(best, _nchar_width(line))
    return best


def _header_words(col_header, names: list[str], n: int) -> list[int]:
    """The longest word of each column's header label (a header wraps)."""
    hdr = names if col_header is None else col_header
    if hdr and isinstance(hdr[0], (list, tuple)):
        hdr = hdr[-1]
    hdr = ["" if h is None else str(h) for h in list(hdr)]
    hdr = (hdr + [""] * n)[:n]
    out = []
    for h in hdr:
        words = [w for w in re.split(r"\s+", h) if w != ""]
        out.append(max((_nchar_width(w) for w in words), default=0))
    return out


def default_col_weights(columns: list[list], row_title: list[int] | None,
                        col_header=None, names: list[str] | None = None,
                        width: float = 120) -> list[float]:
    """The widths, in characters, of each column by the rule above, for a
    table ``width`` characters wide.  ``columns``: the body, column by column;
    ``row_title``: the row-heading columns' 0-based positions."""
    n = len(columns)
    if n == 0:
        return []
    names = list(names) if names is not None else [""] * n
    rt = [j for j in (row_title if row_title is not None else [0]) if 0 <= j < n]
    rt = list(dict.fromkeys(rt))
    data_cols = [j for j in range(n) if j not in rt]
    if not rt or not data_cols:
        return [1.0] * n
    cells = [_cells(c) for c in columns]
    hdr_word = _header_words(col_header, names, n)
    # what each column needs, in characters (+2 for the cell's padding)
    need = [float(max(_longest_line(cells[j]), hdr_word[j] if j in data_cols else 0) + 2)
            for j in range(n)]
    nd = len(data_cols)
    cap = max(0.20, 0.40 - 0.02 * max(0, nd - 4))
    if any(_INDENTED.search(x) for j in rt for x in cells[j]):
        cap += 0.05
    need_rt = sum(need[j] for j in rt)
    # (with room: up to one and a half data columns, or half again its need)
    floor_w = min(1.5 * width / (nd + 1.5), 1.5 * need_rt)
    # (and at least half what an equal split would give it)
    floor_w = max(floor_w, 0.5 * width * len(rt) / n)
    rt_w = min(max(need_rt, floor_w), max(cap * width, 0.5 * width * len(rt) / n))
    # never narrower than one and a half data columns, over the cap if need be
    rt_w = max(rt_w, 1.5 * width / (nd + 1.5))
    rest = width - rt_w
    # the data columns: equal; one whose longest cell does not fit is widened,
    # from the others as far as they keep what they need (half a share at least)
    equal = rest / nd
    d = [equal] * nd
    dneed = [need[j] for j in data_cols]
    long = [x > equal for x in dneed]
    if any(long) and not all(long):
        keep = [min(equal, max(x, equal / 2)) for x, lg in zip(dneed, long, strict=True) if not lg]
        spare = rest - sum(keep)
        want = [x for x, lg in zip(dneed, long, strict=True) if lg]
        sw = sum(want)
        long_w = want if sw <= spare else [x * spare / sw for x in want]
        left = rest - sum(long_w) - sum(keep)
        sk = sum(keep)
        short_w = [k + left * k / sk for k in keep]
        it_l, it_s = iter(long_w), iter(short_w)
        d = [next(it_l) if lg else next(it_s) for lg in long]
    w = [0.0] * n
    for j in rt:
        w[j] = rt_w * need[j] / need_rt
    for k, j in enumerate(data_cols):
        w[j] = d[k]
    return w


def default_col_widths(data, row_title=None, col_header=None, width_chars: float = 120,
                       digits: int = 1) -> dict[str, float]:
    """The column widths of a table that gives none.

    The proportions :func:`~rtfreporter.rtftable` uses when a table gives no
    widths (no ``col_rel_width`` or ``column_widths_twips``): the row-heading
    columns as wide as their longest line, within a share of the table (at
    most 40%; less with many data columns, down to 20%; 5 points more when the
    rows are indented), the data columns sharing the rest equally, and a data
    column whose longest cell does not fit widened from the others.  A program
    that wants these as its starting point writes them out:
    ``col_rel_width=list(default_col_widths(df).values())`` gives the same
    table, and is then changed by hand.

    Args:
        data: The table's body, as it prints: a pandas / polars DataFrame or a
            dict of columns.
        row_title: The row-heading columns, by 0-based position or name;
            ``None`` (default) is column 0, as in :func:`~rtfreporter.rtftable`.
        col_header: The column header's labels (one row, or a list of rows:
            only the last is counted), or ``None`` for the column names.  A
            header wraps, so it counts by its longest word.
        width_chars: The table's width in characters of its font: 120 (the
            default) is a landscape letter or A4 page in a 9-point monospace
            font.  It decides whether a long cell fits its share.
        digits: The proportions are rounded to this many decimals and scaled
            so the smallest data column is 1.

    Returns:
        A dict of relative widths by column name, as ``col_rel_width`` takes
        them (in order).
    """
    from .table import _coerce_data, _normalize_row_title

    try:
        names, rows = _coerce_data(data)
    except (TypeError, ValueError) as exc:
        raise ValueError("`data` must be a data frame.") from exc
    n = len(names)
    rt = _normalize_row_title(row_title, n, names)
    columns = [[r[j] for r in rows] for j in range(n)]
    w = default_col_weights(columns, rt, col_header, names, width=width_chars)
    data_cols = [j for j in range(n) if j not in rt]
    unit = min(w[j] for j in data_cols) if data_cols else min(w)
    return {nm: _r_round(x / unit, digits) for nm, x in zip(names, w, strict=True)}


def default_table_weights(tbl) -> list[float] | None:
    """A built table's default weights, for a table 120 characters wide: the
    same at any page size, so a table split into column pages keeps them."""
    n = tbl.ncols
    if not n:
        return None
    # a table of several data frames: the first one's rows, and its header
    # only when one was set on the table after it was built (R)
    hdr_rows = [] if tbl.is_multi and not tbl.multi_header_set else tbl.col_header
    tbl = tbl.sections()[0]
    columns = [[r[j] if j < len(r) else None for r in tbl.rows] for j in range(n)]
    # the last label row; a table that gave no header has the column names
    # there, which is what R falls back to
    labels = [h.labels for h in hdr_rows if h.kind == "labels" and h.labels is not None]
    hdr = labels[-1] if labels else None
    try:
        return default_col_weights(columns, tbl.row_title, hdr, list(tbl.column_names), width=120)
    except (TypeError, ValueError):
        return [1.0] * n


def default_cellx_widths(tbl, ncols: int, total_w: int) -> list[int]:
    """The column widths in twips of a table that gives none: the weights
    above, over the table's width.  The last column absorbs the rounding."""
    w = default_table_weights(tbl)
    if w is None or len(w) != ncols:
        w = [1.0] * ncols
    s = sum(w)
    widths = [int(_r_round(total_w * x / s)) for x in w]
    widths[-1] = total_w - sum(widths[:-1])
    return widths

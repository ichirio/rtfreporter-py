"""Font-aware text width estimation for column sizing.

Ported from ``R/text_width.R``.  Provides :func:`text_width_in` (estimated
display width of a string in inches) and :func:`auto_col_widths` (suggested
per-column widths in twips for a table body).
"""

from __future__ import annotations

import re

from ._rtext import r_as_character

# Courier New character width at 12pt, in points (monospace: one constant).
_COURIER_CHAR_W_PT_AT_12 = 7.22
# Arial approximate average character width at 12pt, in points.
_ARIAL_CHAR_W_PT_AT_12 = 6.0


def _char_width_in(font_lower: str, size_pt: float) -> float:
    """Width in inches of one character in ``font_lower`` at ``size_pt``."""
    base_w = {
        "courier": _COURIER_CHAR_W_PT_AT_12,
        "courier_new": _COURIER_CHAR_W_PT_AT_12,
        "courier new": _COURIER_CHAR_W_PT_AT_12,
        "arial": _ARIAL_CHAR_W_PT_AT_12,
    }.get(font_lower, _COURIER_CHAR_W_PT_AT_12)  # fallback: treat as Courier
    return (base_w * size_pt / 12) / 72


def _max_line_nchar(value) -> int:
    """Longest single line (split on CR/LF) of ``value`` as a string, in chars."""
    text = r_as_character(value)
    lines = re.split(r"\r\n|\r|\n", text)
    return max((len(line) for line in lines), default=0)


def _font_key(font: str | None) -> str:
    """The width-table key of ``font``; ``None`` is the package font option."""
    from ._fonts import latin
    from .config import _opt

    f = latin(font) or latin(_opt("font")) or "courier_new"
    return f.strip().lower()


def text_width_in(text, font: str | dict | None = None, font_size_half_points: int = 18) -> list[float]:
    """Estimate the display width, in inches, of one or more strings.

    Reliable for Courier New (monospace); an average-width approximation for
    proportional fonts (Arial).

    Args:
        text: A string or an iterable of strings (``None`` is treated as ``""``).
        font: ``"courier_new"``, ``"courier"``, or ``"arial"``.  ``None``
            (default) is the package font option (``rtfreporter_options()``).
            Unrecognised values fall back to Courier New.
        font_size_half_points: Font size in half-points (18 = 9pt).

    Returns:
        A list of estimated widths in inches (one per input string).  A single
        string in yields a single-element list.
    """
    items = [text] if isinstance(text, str) or text is None else list(text)
    size_pt = float(font_size_half_points) / 2
    char_w = _char_width_in(_font_key(font), size_pt)
    # a font with an east_asian slot sets CJK twice as wide as its Latin
    # letters, so a wide character counts as two (R .text_columns())
    from ._fonts import ea_wide_count, is_slotted

    f = font if font is not None else _opt_font()
    wide = is_slotted(f) and "east_asian" in f

    def cols(t):
        t = "" if t is None else str(t)
        return len(t) + (ea_wide_count(t) if wide else 0)

    return [cols(t) * char_w for t in items]


def _opt_font():
    from .config import _opt

    return _opt("font")


def _fit_col_widths(w: list[int], total: int, min_w: int) -> list[int]:
    """R .fit_col_widths(): scale ``w`` to sum to ``total``.  A column the
    scaling takes under ``min_w`` is held at it and the others are scaled to
    what is left (repeated); below ``n * min_w`` plain proportion.  The last
    free column takes the rounding."""
    n = len(w)
    if n == 0:
        return []
    if sum(w) <= 0:
        out = [int(v) for v in w]
        out[-1] += total - sum(out)
        return out
    pinned = [False] * n
    if total >= n * min_w:
        while True:
            free = [j for j in range(n) if not pinned[j]]
            remaining = total - min_w * sum(pinned)
            sw = sum(w[j] for j in free)
            low = [j for j in free if round(w[j] * remaining / sw) < min_w]
            if not low:
                break
            for j in low:
                pinned[j] = True
    free = [j for j in range(n) if not pinned[j]]
    remaining = total - min_w * sum(pinned)
    sw = sum(w[j] for j in free)
    out = [int(min_w)] * n
    for j in free:
        out[j] = int(round(w[j] * remaining / sw))
    last = free[-1]
    out[last] += total - sum(out)
    if total >= n * min_w and out[last] < min_w:
        deficit = min_w - out[last]
        out[last] = int(min_w)
        donor = max(free, key=lambda j: (out[j], -j))
        out[donor] -= deficit
    return out


def auto_col_widths(
    data,
    col_header=None,
    font: str | dict | None = None,
    font_size_half_points: int = 18,
    table_width_twips: int | None = None,
    min_col_width_twips: int = 720,
    col_padding_twips: int = 288,
    protect_cols=None,
) -> list[int]:
    """Suggest per-column widths (twips) sized to each column's widest content.

    Scans header labels and data values of every column and returns widths
    suitable for :func:`~rtfreporter.rtftable`'s ``column_widths_twips``.

    Args:
        data: A ``(column_names, rows)`` pair, dict of columns, list of row dicts,
            or a pandas/polars DataFrame.
        col_header: Header labels (``None`` uses the column names).  A list of
            strings, a pipe-delimited string, or a list of header rows (only the
            first row is used for width estimation).
        font: Font passed to :func:`text_width_in`.  ``None`` (default) is the
            package font option.
        font_size_half_points: Font size in half-points (default 18 = 9pt).
        table_width_twips: If given, scale the widths so their sum equals this.
        min_col_width_twips: Minimum width per column (default 720 = 0.5in).
        col_padding_twips: Extra twips added per column (default 288 = 0.2in).
        protect_cols: 0-based column indices kept at natural width when a
            table width is given (squeezed or scaled up); only the remaining
            columns are scaled.  Dropped if it would push the scalable columns
            below ``min_col_width_twips``.

    Returns:
        An integer list of column widths in twips, one per column.
    """
    from .table import _coerce_data

    names, rows = _coerce_data(data)
    ncols = len(names)
    size_pt = float(font_size_half_points) / 2
    char_w = _char_width_in(_font_key(font), size_pt)

    # Resolve header labels (use the first row when multi-row).
    if col_header is None:
        hdr = list(names)
    else:
        hdr = col_header
        if isinstance(hdr, str) and "|" in hdr:
            hdr = [seg.strip() for seg in hdr.split("|")]
        if hdr and isinstance(hdr[0], (list, tuple)):
            hdr = list(hdr[0])
        hdr = list(hdr)
    if len(hdr) < ncols:
        hdr = hdr + [""] * (ncols - len(hdr))

    col_w: list[int] = []
    for j in range(ncols):
        hdr_w = _max_line_nchar(hdr[j]) * char_w
        data_w = max((_max_line_nchar(r[j]) for r in rows), default=0) * char_w
        w = round(max(hdr_w, data_w) * 1440) + int(col_padding_twips)
        col_w.append(max(int(w), int(min_col_width_twips)))

    if table_width_twips is None:
        return col_w

    total_w = int(table_width_twips)
    protect = sorted({int(p) for p in (protect_cols or []) if 0 <= int(p) < ncols})
    scalable = [j for j in range(ncols) if j not in protect]

    if protect and scalable:
        fixed_w = sum(col_w[j] for j in protect)
        remaining = total_w - fixed_w
        min_needed = len(scalable) * int(min_col_width_twips)
        if remaining >= min_needed:
            fit = _fit_col_widths([col_w[j] for j in scalable], remaining,
                                  int(min_col_width_twips))
            for j, w in zip(scalable, fit, strict=False):
                col_w[j] = w
            return col_w
        # Fall through to uniform scaling when protection cannot be honoured.

    if sum(col_w) > 0:
        col_w = _fit_col_widths(col_w, total_w, int(min_col_width_twips))
    return col_w
        # Fall through to uniform scaling when protection cannot be honoured.

    total_natural = sum(col_w)
    if total_natural > 0:
        col_w = [round(w * total_w / total_natural) for w in col_w]
        col_w[ncols - 1] = total_w - sum(col_w[:-1])
        col_w = [max(w, int(min_col_width_twips)) for w in col_w]
    return col_w

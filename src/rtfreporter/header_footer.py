"""Running page header and footer bands.

Ported from the R ``rtf_header()`` / ``rtf_footer()`` model.  A band is a stack
of rows; each row has 1-3 columns keyed by position:

* ``l`` -> left, ``c`` -> center, ``r`` -> right.
* ``l`` + ``r`` -> a two-column (left/right) row.
* ``l`` + ``c`` + ``r`` -> a three-column row.
* a plain string -> a single centered column.

Cells may contain page tokens (``{AUTO_PAGE}``, ``{AUTO_TOTAL_PAGES}``,
``{PAGE}``, ``{TOTAL_PAGES}``).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ._escape import resolve_markup
from ._rtext import as_list, is_vector
from .borders import Border, BorderSide
from .config import _UNSET

Row = dict


def _normalize_row(row, verb: str = "rtf_header", i: int = 1) -> dict:
    """Normalise one header/footer row to a dict of position -> text.

    ``verb`` and ``i`` name the row in R's message for a cell key that is not
    l, c or r (counted from 1, as the band's other row messages are).
    """
    if row is None:
        return {"c": ""}
    if isinstance(row, str):
        return {"c": row}
    if isinstance(row, dict):
        bad = [k for k in row if k not in ("l", "c", "r")]
        if bad:
            raise ValueError(
                f"`{verb}()` row {i}: a cell may only be named l, c or r "
                f"(left, centre, right); got {', '.join(repr(str(k)) for k in bad)}.  e.g. "
                '{"l": "Protocol", "r": "Page {AUTO_PAGE}"}.'
            )
        out = {}
        for key, value in row.items():
            out[key] = "" if value is None else str(value)
        if not out:
            return {"c": ""}
        return out
    if isinstance(row, (list, tuple)):
        n = len(row)
        if n == 0:
            return {"c": ""}
        if n == 1:
            return {"c": str(row[0])}
        if n == 2:
            return {"l": str(row[0]), "r": str(row[1])}
        if n == 3:
            return {"l": str(row[0]), "c": str(row[1]), "r": str(row[2])}
        raise ValueError("Header/footer supports up to 3 columns per row.")
    raise TypeError("Each header/footer row must be a str, dict, or sequence.")


def _rows_arg(rows) -> list:
    """``rows`` of rtf_header() / rtf_footer() as a list of rows (R refuses
    what is not a named vector or a list of them)."""
    if isinstance(rows, (str, dict)):
        return [rows]
    if not is_vector(rows):
        raise TypeError("`rows` must be a dict of named cells or a list of them.")
    return as_list(rows)


#: What a band row given as a dict with ``columns`` may carry beside them
#: (R ``list(columns = , row_height_twips = , color = , border = , bold = ,
#: italic = , underline = )``).
_ROW_STYLE_KEYS = ("row_height_twips", "color", "border", "bold", "italic", "underline")
_EMPHASIS = ("bold", "italic", "underline")


def is_styled_row(row) -> bool:
    """A row given as ``{"columns": {...}, ...}``: cells plus its own style."""
    return isinstance(row, dict) and "columns" in row


def row_cells(row) -> dict:
    """A row's cells (``l`` / ``c`` / ``r``), whichever form it was given in."""
    return row["columns"] if is_styled_row(row) else row


def check_hf_row_border(x, fn: str, i: int):
    """A band (or footnote) row's own border: ``None`` or a :class:`Border`."""
    if x is None or isinstance(x, Border):
        return x
    raise ValueError(f"`{fn}()` row {i}'s `border` must be None or an rtf_border() object.")


def check_hf_row_emphasis(r: dict, fn: str, i: int) -> None:
    """A row's ``bold`` / ``italic`` / ``underline``: each left out or one bool."""
    for f in _EMPHASIS:
        x = r.get(f)
        if x is not None and not isinstance(x, bool):
            raise ValueError(f"`{fn}()` row {i}'s `{f}` must be True or False.")


def _styled_row(row: dict, fn: str, i: int) -> dict:
    """Check and normalise a row given as ``{"columns": ..., ...}`` (R
    ``.check_hf_row_names()``): its height, colour, border and emphasis."""
    from .element_style import check_row_height

    out = {"columns": _normalize_row(row["columns"], fn, i)}
    h = check_row_height(row.get("row_height_twips"),
                         f"{fn}()` row {i}'s `row_height_twips")
    if h is not None:
        out["row_height_twips"] = h
    col = check_hf_color(row.get("color"), f"{fn}()` row {i}'s `color")
    if col is not None:
        out["color"] = col
    b = check_hf_row_border(row.get("border"), fn, i)
    if b is not None:
        out["border"] = b
    check_hf_row_emphasis(row, fn, i)
    for f in _EMPHASIS:
        if row.get(f) is not None:
            out[f] = row[f]
    return out


def check_hf_color(x, arg: str) -> str | None:
    """A band's text colour: ``None``, or one ``#RRGGBB`` (upper-cased)."""
    if x is None:
        return None
    if not isinstance(x, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", x):
        raise ValueError(
            f'`{arg}` must be None or a 6-digit hex colour such as "#7F7F7F".'
        )
    return x.upper()


@dataclass
class HeaderFooter:
    """A running header or footer band (a stack of 1-3 column rows)."""

    rows: list[dict] = field(default_factory=list)
    border: Border | None = None
    row_height_twips: int | None = None
    cell_padding_left_twips: int | None = None
    cell_padding_right_twips: int | None = None
    #: Cell padding above / below the text (R #125); written into each cell
    #: definition.  ``None`` inherits the document's ``rtf_style()``.
    cell_padding_top_twips: int | None = None
    cell_padding_bottom_twips: int | None = None
    width_twips: int | None = None
    is_footer: bool = False
    #: Per-band style (R #291 / #292): ``width`` in the block-width vocabulary
    #: (``"page"``, ``"content"``, a fraction of the writable width, or twips),
    #: ``font_size_half_points``, ``font`` and ``markup``.  ``None`` inherits
    #: the document setting.
    width: object = None
    font_size_half_points: int | None = None
    font: str | dict | None = None
    markup: object = None
    #: Leave out a row whose tokens of one's own are all empty (R #571).
    drop_empty_rows: bool = False
    #: ``True``: ``border`` is the function's default (``rtf_header()``: none;
    #: ``rtf_footer()``: a top rule), which an ``rtf_style()`` section may
    #: replace; ``False``: one was passed (``None`` for none); ``None``: the
    #: band was built by hand (R ``border_default``).
    border_default: bool | None = None
    #: The band's text colour, a 6-digit hex string (R #42); ``None`` leaves
    #: the text in the document's colour.
    color: str | None = None

    def __post_init__(self) -> None:
        from .element_style import (
            check_block_width,
            check_font,
            check_font_size,
            check_row_height,
        )

        verb = "rtf_footer" if self.is_footer else "rtf_header"
        self.rows = [_styled_row(r, verb, i) if is_styled_row(r)
                     else _normalize_row(r, verb, i)
                     for i, r in enumerate(self.rows, start=1)]
        self.width = check_block_width(self.width, f"{verb}(width)")
        self.font_size_half_points = check_font_size(
            self.font_size_half_points, f"{verb}(font_size_half_points)"
        )
        self.font = check_font(self.font, f"{verb}(font)")
        if self.markup is not None and not isinstance(self.markup, frozenset):
            self.markup = resolve_markup(self.markup)
        if not isinstance(self.drop_empty_rows, bool):
            raise ValueError("`drop_empty_rows` must be True or False.")
        if self.border is not None and not isinstance(self.border, Border):
            raise TypeError("`border` must be None or an rtf_border object.")
        for name in ("cell_padding_top_twips", "cell_padding_bottom_twips"):
            setattr(self, name, check_row_height(getattr(self, name),
                                                 f"{verb}({name})"))
        self.color = check_hf_color(self.color, f"{verb}(color)")


_TOKEN_IN_ROW = re.compile(r"\{[A-Z][A-Z0-9_]*\}")


def hf_row_empty(row: dict, tokens) -> bool:
    """A band row left with nothing to say (``drop_empty_rows=True``): it has
    tokens of one's own, every one empty, and the rest is blanks and brackets
    (``"<{POPULATION}>"``).  A row with no token, or one of rtfreporter's own
    (``{PAGE}``) or an unknown one, is never empty (R ``.hf_row_empty()``)."""
    tokens = tokens or {}
    txt = " ".join(str(v) for v in row_cells(row).values() if v is not None)
    found = _TOKEN_IN_ROW.findall(txt)
    if not found:
        return False
    names = [m[1:-1] for m in found]
    if not all(n in tokens for n in names):
        return False
    if any(tokens[n].strip() for n in names):
        return False
    return re.sub(r"[\][\s<>():;,.|/-]", "", _TOKEN_IN_ROW.sub("", txt)) == ""



#: A footer band carries a top rule by default, as in R (`rtf_border(top = TRUE)`);
#: pass ``border=None`` for no rule.
_FOOTER_RULE = Border(top=BorderSide(style="single", width=15))


def _check_band_args(width, width_twips, row_height_twips, pad_l, pad_r, pad_t, pad_b):
    """rtf_header() / rtf_footer()'s size checks, with R's messages."""
    from ._rtext import check_twips
    from .element_style import check_block_width

    check_block_width(width, "width")
    for nm, v in (("width_twips", width_twips), ("row_height_twips", row_height_twips),
                  ("cell_padding_left_twips", pad_l), ("cell_padding_right_twips", pad_r),
                  ("cell_padding_top_twips", pad_t), ("cell_padding_bottom_twips", pad_b)):
        check_twips(v, nm)


def rtf_header(
    rows,
    border: Border | None = _UNSET,
    width_twips: int | None = None,
    width=None,
    row_height_twips: int | None = None,
    font_size_half_points: int | None = None,
    font: str | dict | None = None,
    markup=None,
    cell_padding_left_twips: int | None = None,
    cell_padding_right_twips: int | None = None,
    cell_padding_top_twips: int | None = None,
    cell_padding_bottom_twips: int | None = None,
    drop_empty_rows: bool = False,
    color: str | None = None,
) -> HeaderFooter:
    """Build a page-header band.

    Args:
        rows: A list of rows, or one row on its own (R's single named
            vector).  Each row is a str (centered), a dict with ``l``
            / ``c`` / ``r`` keys, or a short sequence.
        border: Optional :class:`~rtfreporter.borders.Border`, the whole
            band's: ``top`` above the first row, ``inside_h`` between rows,
            ``bottom`` below the last row.
            Left out: none (a footer: a top rule), which the document's
            ``rtf_style()`` may replace; passed, even ``None``, it is the
            band's own.
        width: The band's width -- ``"page"`` (the default: the writable
            width), a fraction of it, or twips.  ``width_twips`` is the older
            absolute spelling and wins when both are given.
        font_size_half_points, markup: Style for this band, overriding the
            document default.  A size given without ``row_height_twips``
            recomputes the height from that size.
        font: Per-band font family, or a dict of them per script slot (``{"latin": ..., "east_asian": ...}``).
        drop_empty_rows: ``True``: a row whose tokens of one's own
            (``rtf_document(tokens=)``, ``rtfreporter_options(tokens=)``) are
            all empty when the file is written, and which says nothing else
            but blanks and brackets (``"<{POPULATION}>"``), is left out.  One
            header can then serve every report of a study, a report with no
            value for a line going without it.  ``False`` (default): every
            row is written.
        cell_padding_top_twips, cell_padding_bottom_twips: Cell padding above /
            below the text of each cell, in twips, written into the cell
            definitions.  ``None`` inherits the document's ``rtf_style()``,
            else 0; 0 writes nothing.
        color: The band's text colour, a 6-digit hex string such as
            ``"#7F7F7F"``; ``None`` leaves the text in the document's colour.
            The colour is added to the document's colour table.
    """
    _check_band_args(width, width_twips, row_height_twips, cell_padding_left_twips,
                     cell_padding_right_twips, cell_padding_top_twips,
                     cell_padding_bottom_twips)
    border_default = border is _UNSET
    return HeaderFooter(
        rows=_rows_arg(rows),
        border=None if border_default else border,
        border_default=border_default,
        row_height_twips=row_height_twips,
        cell_padding_left_twips=cell_padding_left_twips,
        cell_padding_right_twips=cell_padding_right_twips,
        width_twips=width_twips,
        is_footer=False,
        width=width,
        font_size_half_points=font_size_half_points,
        font=font,
        markup=markup,
        drop_empty_rows=drop_empty_rows,
        cell_padding_top_twips=cell_padding_top_twips,
        cell_padding_bottom_twips=cell_padding_bottom_twips,
        color=color,
    )


def rtf_footer(
    rows,
    border: Border | None = _UNSET,
    width_twips: int | None = None,
    width=None,
    row_height_twips: int | None = None,
    font_size_half_points: int | None = None,
    font: str | dict | None = None,
    markup=None,
    cell_padding_left_twips: int | None = None,
    cell_padding_right_twips: int | None = None,
    cell_padding_top_twips: int | None = None,
    cell_padding_bottom_twips: int | None = None,
    drop_empty_rows: bool = False,
    color: str | None = None,
) -> HeaderFooter:
    """Build a page-footer band (same shape as :func:`rtf_header`)."""
    _check_band_args(width, width_twips, row_height_twips, cell_padding_left_twips,
                     cell_padding_right_twips, cell_padding_top_twips,
                     cell_padding_bottom_twips)
    border_default = border is _UNSET
    return HeaderFooter(
        rows=_rows_arg(rows),
        border=_FOOTER_RULE if border_default else border,
        border_default=border_default,
        row_height_twips=row_height_twips,
        cell_padding_left_twips=cell_padding_left_twips,
        cell_padding_right_twips=cell_padding_right_twips,
        width_twips=width_twips,
        is_footer=True,
        width=width,
        font_size_half_points=font_size_half_points,
        font=font,
        markup=markup,
        drop_empty_rows=drop_empty_rows,
        cell_padding_top_twips=cell_padding_top_twips,
        cell_padding_bottom_twips=cell_padding_bottom_twips,
        color=color,
    )


def normalize_hf(value) -> HeaderFooter | None:
    """Coerce a header/footer value (band, list of rows, or None) to a band."""
    if value is None:
        return None
    if isinstance(value, HeaderFooter):
        return value
    if isinstance(value, (list, tuple)):
        return HeaderFooter(rows=list(value))
    if isinstance(value, (str, dict)):
        return HeaderFooter(rows=[value])
    raise TypeError("A header/footer must be a HeaderFooter, list of rows, or None.")

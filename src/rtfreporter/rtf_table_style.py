"""Shared table style objects (the R ``rtf_table_style`` family).

Ported from ``R/rtf_table_style.R``.  A :class:`TableStyle` bundles per-zone
borders and text-formatting defaults that :func:`~rtfreporter.rtftable`'s
``style=`` argument folds in *under* any explicit argument (explicit always
wins).  Build one with :func:`rtf_table_style`, start from the clinical preset
with :func:`rtf_table_style_tfl`, and derive variants with
:func:`rtf_table_style_with`.
"""

from __future__ import annotations

from dataclasses import dataclass, fields

from ._rtext import is_logical
from .borders import Border, TableBorder, rtf_border_line

_ALIGN = ("left", "center", "right")


@dataclass(frozen=True)
class TableStyle:
    """A reusable table style (per-zone borders + text defaults).

    The zone borders (``border_header`` ... ``border_last_row``) are assembled
    into a :class:`~rtfreporter.borders.TableBorder` exposed as :attr:`border`,
    which :func:`~rtfreporter.rtftable` consumes when ``border`` is left at its
    ``"tfl"`` default.  ``align`` / ``bold`` / ``italic`` / ``underline`` and the
    ``header_*`` fields seed the per-column defaults.
    """

    border_header: Border | None = None
    border_spanning: Border | None = None
    border_body: Border | None = None
    border_first_row: Border | None = None
    border_last_row: Border | None = None
    #: The rule under the last row of each row group (R ``border_group``),
    #: written by :func:`~rtfreporter.as_rtftables`.
    border_group: Border | None = None
    header_align: str | None = None
    header_bold: bool = False
    header_italic: bool = False
    align: str | None = None
    bold: bool = False
    italic: bool = False
    underline: bool = False
    cell_padding_left_twips: int | None = None
    cell_padding_right_twips: int | None = None
    row_height_twips: int | None = None
    cell_padding_top_twips: int | None = None
    cell_padding_bottom_twips: int | None = None

    def __str__(self) -> str:
        """What R's ``print(<rtf_table_style>)`` writes."""
        def r_lgl(v):
            return "TRUE" if v else "FALSE"

        def dflt(v):
            return "(default)" if v is None else str(v)

        out = ["<rtf_table_style>", "  borders:"]
        for z in ("header", "spanning", "body", "first_row", "last_row"):
            v = getattr(self, "border_" + z)
            out.append(f"    {z:<10s}: {'none' if v is None else '<rtf_border>'}")
        if self.border_group is not None:
            out.append("    group     : <rtf_border>")
        out.append("  header_align : "
                   + ("(inherit align)" if self.header_align is None else self.header_align))
        out.append(f"  header_bold  : {r_lgl(self.header_bold)}")
        out.append("  align        : " + ("(per column)" if self.align is None else self.align))
        out.append(f"  bold         : {r_lgl(self.bold)}")
        out.append(f"  cell_padding : L={dflt(self.cell_padding_left_twips)} "
                   f"R={dflt(self.cell_padding_right_twips)}")
        if self.cell_padding_top_twips is not None or self.cell_padding_bottom_twips is not None:
            out.append(f"  cell_padding : T={dflt(self.cell_padding_top_twips)} "
                       f"B={dflt(self.cell_padding_bottom_twips)}")
        return "\n".join(out)

    @property
    def border(self) -> TableBorder:
        """The per-zone borders assembled into a :class:`TableBorder`."""
        return TableBorder(
            header=self.border_header,
            spanning=self.border_spanning,
            body=self.border_body,
            first_row=self.border_first_row,
            last_row=self.border_last_row,
        )


def _check_border(b, name: str) -> None:
    if b is not None and not isinstance(b, Border):
        raise TypeError(f"`{name}` must be None or an rtf_border object.")


def rtf_table_style(
    border_header: Border | None = None,
    border_spanning: Border | None = None,
    border_body: Border | None = None,
    border_first_row: Border | None = None,
    border_last_row: Border | None = None,
    border_group: Border | None = None,
    header_align: str | None = None,
    header_bold: bool = False,
    header_italic: bool = False,
    align: str | None = None,
    bold: bool = False,
    italic: bool = False,
    underline: bool = False,
    cell_padding_left_twips: int | None = None,
    cell_padding_right_twips: int | None = None,
    row_height_twips: int | None = None,
    cell_padding_top_twips: int | None = None,
    cell_padding_bottom_twips: int | None = None,
) -> TableStyle:
    """Build a shared :class:`TableStyle` (mirrors R's ``rtf_table_style()``).

    Args:
        border_header, border_spanning, border_body, border_first_row,
        border_last_row: Per-zone :class:`~rtfreporter.borders.Border` (or
            ``None``).  ``first_row`` / ``last_row`` override ``body``.
        border_group: A :class:`~rtfreporter.borders.Border` (or ``None``,
            the default: no rule) drawn under the **last row of each row
            group** -- the groups :func:`~rtfreporter.as_rtftables` finds with
            ``group_col`` / ``group_by``.  It is written by ``as_rtftables()``;
            :func:`~rtfreporter.rtftable` alone has no groups and ignores it.
            A cell's own ``cell_styles`` border goes over it, and on a page's
            last row the table's ``border_last_row`` wins.
        header_align: Column-header alignment (``None`` inherits the body align).
        header_bold, header_italic: Column-header decoration defaults.
        align: Body alignment for every column.  ``None`` (the default, R
            #522) leaves each column's own default alone -- row-title columns
            left, the others centred (see :func:`~rtfreporter.rtftable`'s
            ``row_title``); ``"left"`` / ``"center"`` / ``"right"`` sets every
            column.
        bold, italic, underline: Body decoration defaults.
        cell_padding_left_twips, cell_padding_right_twips: Cell padding defaults.
        row_height_twips: Default data-row height.
        cell_padding_top_twips, cell_padding_bottom_twips: Cell padding above /
            below the text, in twips.
    """
    from ._rtext import check_twips

    for nm, v in (("cell_padding_left_twips", cell_padding_left_twips),
                  ("cell_padding_right_twips", cell_padding_right_twips),
                  ("row_height_twips", row_height_twips),
                  ("cell_padding_top_twips", cell_padding_top_twips),
                  ("cell_padding_bottom_twips", cell_padding_bottom_twips)):
        check_twips(v, nm)
    for b, name in (
        (border_header, "border_header"),
        (border_spanning, "border_spanning"),
        (border_body, "border_body"),
        (border_first_row, "border_first_row"),
        (border_last_row, "border_last_row"),
        (border_group, "border_group"),
    ):
        _check_border(b, name)
    for name, val in (("header_align", header_align), ("align", align)):
        if val is not None and val not in _ALIGN:
            raise ValueError(f"`{name}` must be None, 'left', 'center', or 'right'.")
    return TableStyle(
        border_header=border_header,
        border_spanning=border_spanning,
        border_body=border_body,
        border_first_row=border_first_row,
        border_last_row=border_last_row,
        border_group=border_group,
        header_align=header_align,
        header_bold=_is_true(header_bold),
        header_italic=_is_true(header_italic),
        align=align,
        bold=_is_true(bold),
        italic=_is_true(italic),
        underline=_is_true(underline),
        cell_padding_left_twips=cell_padding_left_twips,
        cell_padding_right_twips=cell_padding_right_twips,
        row_height_twips=row_height_twips,
        cell_padding_top_twips=cell_padding_top_twips,
        cell_padding_bottom_twips=cell_padding_bottom_twips,
    )


def _is_true(v) -> bool:
    """R ``isTRUE()``: only a True flag is True ("yes" and 1 are False)."""
    return is_logical(v) and bool(v)


def rtf_table_style_with(style: TableStyle, **overrides) -> TableStyle:
    """Return a copy of ``style`` with the named fields replaced.

    Mirrors R's ``rtf_table_style_with()``: a non-mutating field override.
    Unknown field names raise :class:`ValueError`.  The result is rebuilt
    through :func:`rtf_table_style`, so the values are checked there, and
    ``None`` gives a field its default (R #763).
    """
    if not isinstance(style, TableStyle):
        raise TypeError("`style` must be a TableStyle object.")
    allowed = {f.name: f.default for f in fields(TableStyle)}
    unknown = set(overrides) - set(allowed)
    if unknown:
        raise ValueError(f"Unknown style field(s): {sorted(unknown)}.")
    vals = {k: getattr(style, k) for k in allowed}
    vals.update({k: allowed[k] if v is None else v for k, v in overrides.items()})
    return rtf_table_style(**vals)


def rtf_table_style_tfl() -> TableStyle:
    """The clinical TFL preset as a :class:`TableStyle`.

    Borders on the column-header block only (top on the topmost header row,
    bottom on the bottommost); no data-area borders, no bold headers, and the
    header alignment inherits the body alignment.
    """
    s = rtf_border_line()
    return rtf_table_style(
        border_header=Border(top=s, bottom=s),
        header_bold=False,
        header_align=None,
    )

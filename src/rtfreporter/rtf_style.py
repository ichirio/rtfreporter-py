"""One style object for every module of a document (R ``rtf_style()``, #804).

Ported from ``R/rtf_style.R``.  ``rtf_style()`` is a second way to set what
every per-function style argument sets, in one place: a **shared** level
reaches every module that has the argument; a **section** (``table``,
``titles``, ``footnotes``, ``header``, ``footer``) reaches its module only,
under that module's own argument names.

Precedence, highest first::

    the module's own argument (rtftable(), rtf_titles(), rtf_header(), ...)
      > the rtf_style() section
      > the rtf_style() shared level
      > the rtfreporter.* option
      > the resource baseline

Several styles given through ``rtf_config(style=)`` merge key by key, the
later winning.

How it is applied: the shared level becomes the document's defaults (the ones
the render driver resolves into ``doc_row_height``, ``doc_pad_*``,
``doc_markup`` ...); a section's keys, and the shared ``font``, are written
into each module's element when the document is turned into a report, only
where the element left the key unset.  The renderers see the module values
they always did.
"""

from __future__ import annotations

import re
import textwrap
from dataclasses import dataclass, field, fields, replace

from ._escape import resolve_markup
from .borders import Border
from .config import _opt
from .element_style import (
    check_align,
    check_block_width,
    check_font,
    check_font_size,
    check_row_height,
)
from .header_footer import normalize_hf

# The shared keys, in signature order.
STYLE_SHARED_KEYS = (
    "font", "font_size_half_points", "row_height_twips",
    "cell_padding_left_twips", "cell_padding_right_twips",
    "cell_padding_top_twips", "cell_padding_bottom_twips",
    "markup", "color",
    "title_format", "footnote_format", "title_width", "footnote_width",
)

# The keys each section takes: the module's own argument names.
_PAD_KEYS = ("cell_padding_left_twips", "cell_padding_right_twips",
             "cell_padding_top_twips", "cell_padding_bottom_twips")
STYLE_SECTION_KEYS = {
    "table": ("font", "font_size_half_points", "row_height_twips",
              "row_height_exact", "header_row_height_twips",
              "blank_row_height_twips", *_PAD_KEYS, "cell_valign",
              "table_align", "markup"),
    "titles": ("font", "font_size_half_points", "row_height_twips", "markup",
               "align", "border"),
    "footnotes": ("font", "font_size_half_points", "row_height_twips", "markup",
                  "align", "border"),
    "header": ("font", "font_size_half_points", "row_height_twips", "markup",
               *_PAD_KEYS, "border", "color"),
    "footer": ("font", "font_size_half_points", "row_height_twips", "markup",
               *_PAD_KEYS, "border", "color"),
}
STYLE_SECTIONS = tuple(STYLE_SECTION_KEYS)

# The shared keys that are document defaults (the rest -- font, color -- are
# written into the modules).
_STYLE_DOC_KEYS = (
    "font_size_half_points", "row_height_twips", *_PAD_KEYS, "markup",
    "title_format", "footnote_format", "title_width", "footnote_width",
)

_MODULE_NAME = {
    "table": "rtftable()", "titles": "rtf_titles()",
    "footnotes": "rtf_footnotes()", "header": "rtf_header()",
    "footer": "rtf_footer()",
}


@dataclass
class RtfStyle:
    """The object :func:`rtf_style` returns: the keys that were set.

    ``shared`` holds the shared keys that are set; ``table``, ``titles``,
    ``footnotes``, ``header`` and ``footer`` the keys each section sets.  Treat
    it as immutable.
    """

    shared: dict = field(default_factory=dict)
    table: dict = field(default_factory=dict)
    titles: dict = field(default_factory=dict)
    footnotes: dict = field(default_factory=dict)
    header: dict = field(default_factory=dict)
    footer: dict = field(default_factory=dict)

    def __repr__(self) -> str:
        def fmt(v) -> str:
            if isinstance(v, Border):
                return "<rtf_border>"
            if isinstance(v, frozenset):
                return ", ".join(f'"{t}"' for t in sorted(v)) if v else '"none"'
            if isinstance(v, str):
                return f'"{v}"'
            return str(v)

        def line(vals: dict, keys) -> str | None:
            parts = [f"{k} = {fmt(vals[k])}" for k in keys if k in vals]
            return "; ".join(parts) if parts else None

        def wrap(text: str) -> list[str]:
            return textwrap.wrap(text, width=71, initial_indent="  ",
                                 subsequent_indent="    ")

        out = ["<rtf_style>"]
        sh = line(self.shared, STYLE_SHARED_KEYS)
        if sh is None and not any(getattr(self, s) for s in STYLE_SECTIONS):
            out.append("  (nothing set)")
            return "\n".join(out)
        if sh is not None:
            out.extend(wrap(sh))
        for s in STYLE_SECTIONS:
            sec = getattr(self, s)
            if sec:
                out.extend(wrap(f"{s}: {line(sec, list(sec))}"))
        return "\n".join(out)


def rtf_style(
    font=None,
    font_size_half_points=None,
    row_height_twips=None,
    cell_padding_left_twips=None,
    cell_padding_right_twips=None,
    cell_padding_top_twips=None,
    cell_padding_bottom_twips=None,
    markup=None,
    color=None,
    title_format=None,
    footnote_format=None,
    title_width=None,
    footnote_width=None,
    table=None,
    titles=None,
    footnotes=None,
    header=None,
    footer=None,
    **kwargs,
) -> RtfStyle:
    """One style object for every module of a document (R ``rtf_style()``).

    Gathers the look of a document -- font, size, row height, cell padding,
    markup, the title / footnote form -- in one object, given to
    :func:`~rtfreporter.rtf_document` or :func:`~rtfreporter.rtf_config` as
    ``style=``.  Every style argument of :func:`~rtfreporter.rtftable`,
    :func:`~rtfreporter.rtf_titles`, :func:`~rtfreporter.rtf_footnotes`,
    :func:`~rtfreporter.rtf_header` and :func:`~rtfreporter.rtf_footer` keeps
    working, and wins over the style.

    The **shared** arguments reach every module that has the argument.  A
    **section** (``table``, ``titles``, ``footnotes``, ``header``, ``footer``)
    is a dict that reaches its module only, under that module's own argument
    names; a section key beats the shared one.  The order, highest first:

    **the module's own argument > the section > the shared level > the
    rtfreporter.* option > the resource baseline.**

    A section key reaches an element only where the element left the argument
    unset: ``None``, or, for ``rtftable()``'s ``table_align``, ``cell_valign``
    and ``row_height_exact`` and for a band's ``border``, not passed.  A font
    size and a row height resolve together: an element that sets its own size
    and no height takes no height from the style, its height following its
    size.  Row height, cell padding, vertical alignment and font size apply to
    the whole table, not per row or per cell.

    Several styles given through ``rtf_config(style=)`` merge key by key, the
    later winning.

    The top / bottom cell padding reaches every table-shaped element (the
    content table, the band, the title and footnote in their table form); the
    band ``color`` (shared or in a header / footer section) reaches the page
    header and footer; a titles ``border`` is drawn when ``title_format`` is
    ``"table"`` (the text form ignores it and warns).

    Args:
        font: Font family for the text of every module, e.g. ``"Arial"``.  A
            family not in the document's ``font_table`` is added to it.
        font_size_half_points: The document's font size, in half-points
            (``18`` = 9 pt).
        row_height_twips: The row height of every table-shaped element, in
            twips.
        cell_padding_left_twips, cell_padding_right_twips,
        cell_padding_top_twips, cell_padding_bottom_twips: The cell padding of
            every table-shaped element, in twips.
        markup: ``"script"``, ``"relational"``, ``"all"`` or ``"none"``.
        color: Text colour, a 6-digit hex string such as ``"#7F7F7F"``.  The
            shared colour reaches the page header and footer only.
        title_format, footnote_format: ``"text"`` (plain paragraphs) or
            ``"table"`` (a single-column table).  The defaults are ``"text"``
            for the title and ``"table"`` for the footnote.
        title_width, footnote_width: ``"content"`` (the table's), ``"page"``
            (the writable width), a fraction in ``(0, 1]`` of the writable
            width, or twips (a whole number above 1).
        table: A dict of :func:`~rtfreporter.rtftable`'s arguments for every
            content table: ``font``, ``font_size_half_points``,
            ``row_height_twips``, ``row_height_exact``,
            ``header_row_height_twips``, ``blank_row_height_twips``, the four
            ``cell_padding_*_twips``, ``cell_valign``, ``table_align``,
            ``markup``.
        titles, footnotes: A dict of ``rtf_titles()`` / ``rtf_footnotes()``
            style arguments: ``font``, ``font_size_half_points``,
            ``row_height_twips``, ``markup``, ``align``, ``border``.
        header, footer: A dict of ``rtf_header()`` / ``rtf_footer()`` style
            arguments: ``font``, ``font_size_half_points``,
            ``row_height_twips``, ``markup``, the four
            ``cell_padding_*_twips``, ``border``, ``color``.

    Returns:
        An :class:`RtfStyle` for ``rtf_document(style=)`` /
        ``rtf_config(style=)``.  Every argument left ``None`` is unset.

    Example:
        >>> from rtfreporter import rtf_style
        >>> study = rtf_style(
        ...     font="Arial", font_size_half_points=18,
        ...     table={"header_row_height_twips": 260, "cell_valign": "center"},
        ...     footnotes={"font_size_half_points": 16},
        ... )
    """
    if kwargs:
        raise ValueError(
            "`rtf_style()`: unknown argument "
            + ", ".join(f"`{k}`" for k in kwargs)
            + f".  The sections are {', '.join(STYLE_SECTIONS)}; the shared "
            + f"keys are {', '.join(STYLE_SHARED_KEYS)}."
        )
    given = {
        "font": font, "font_size_half_points": font_size_half_points,
        "row_height_twips": row_height_twips,
        "cell_padding_left_twips": cell_padding_left_twips,
        "cell_padding_right_twips": cell_padding_right_twips,
        "cell_padding_top_twips": cell_padding_top_twips,
        "cell_padding_bottom_twips": cell_padding_bottom_twips,
        "markup": markup, "color": color,
        "title_format": title_format, "footnote_format": footnote_format,
        "title_width": title_width, "footnote_width": footnote_width,
    }
    shared = {}
    for k in STYLE_SHARED_KEYS:
        v = _check_style_value(k, given[k], f"rtf_style({k})")
        if v is not None:
            shared[k] = v
    sections = {"table": table, "titles": titles, "footnotes": footnotes,
                "header": header, "footer": footer}
    return RtfStyle(shared=shared,
                    **{s: _check_style_section(s, sections[s]) for s in STYLE_SECTIONS})


def _check_style_section(s: str, x) -> dict:
    """One section: ``None`` or a dict of the module's argument names.  Returns
    the set keys only (a ``None`` value is unset), each value checked."""
    if x is None:
        return {}
    allowed = STYLE_SECTION_KEYS[s]
    if not isinstance(x, dict):
        raise ValueError(
            f"`rtf_style({s}=)` must be a dict of {_MODULE_NAME[s]}'s "
            f'arguments, e.g. {{"{allowed[1]}": ...}}.'
        )
    if not x:
        return {}
    bad = [k for k in x if k not in allowed]
    if bad:
        raise ValueError(
            f"`rtf_style({s}=)`: unknown key "
            + ", ".join(f"`{k}`" for k in bad)
            + f".  The keys of `{s}` are {', '.join(allowed)}."
        )
    out = {}
    for k, val in x.items():
        v = _check_style_value(k, val, f"rtf_style({s})${k}")
        if v is not None:
            out[k] = v
    return out


def _check_style_value(k: str, v, arg: str):
    """Check one value the way its module checks it; ``None`` is unset."""
    if v is None:
        return None
    if k == "font":
        return check_font(v, arg)
    if k == "font_size_half_points":
        return check_font_size(v, arg)
    if k in ("row_height_twips", "header_row_height_twips",
             "blank_row_height_twips", *_PAD_KEYS):
        return check_row_height(v, arg)
    if k == "markup":
        return resolve_markup(v)
    if k == "color":
        if not isinstance(v, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", v):
            raise ValueError(
                f'`{arg}` must be None or a 6-digit hex colour such as "#7F7F7F".'
            )
        return v.upper()
    if k in ("align", "table_align"):
        return check_align(v, arg)
    if k == "cell_valign":
        if not isinstance(v, str) or v not in ("top", "center", "bottom"):
            raise ValueError(f'`{arg}` must be "top", "center" or "bottom".')
        return v
    if k == "row_height_exact":
        if not isinstance(v, bool):
            raise ValueError(f"`{arg}` must be True or False.")
        return v
    if k == "border":
        if not isinstance(v, Border):
            raise ValueError(f"`{arg}` must be None or an rtf_border() object.")
        return v
    if k in ("title_format", "footnote_format"):
        if not isinstance(v, str) or v not in ("text", "table"):
            raise ValueError(f'`{arg}` must be "text" or "table".')
        return v
    if k in ("title_width", "footnote_width"):
        return check_block_width(v, arg)
    raise ValueError(f"`{arg}`: not a style key.")


# -- merging ------------------------------------------------------------------


def check_style_arg(style, fn: str):
    """``style`` must be ``None`` or an :class:`RtfStyle`."""
    if style is not None and not isinstance(style, RtfStyle):
        raise TypeError(f"`{fn}(style=)` must be None or an rtf_style() object.")
    return style


def merge_style(a: RtfStyle | None, b: RtfStyle | None) -> RtfStyle | None:
    """``b`` over ``a``, key by key: a shared key ``b`` sets wins; a section
    merges per key."""
    if a is None:
        return b
    if b is None:
        return a
    return RtfStyle(
        shared={**a.shared, **b.shared},
        **{s: {**getattr(a, s), **getattr(b, s)} for s in STYLE_SECTIONS},
    )


# -- the document defaults ----------------------------------------------------


@dataclass
class DocDefaults:
    """The document-wide defaults the render driver reads: the style's shared
    level over the ``rtfreporter.*`` options (and their factory values)."""

    font: str
    font_size_half_points: int
    row_height_twips: int | None
    cell_padding_left_twips: int | None
    cell_padding_right_twips: int | None
    cell_padding_top_twips: int | None
    cell_padding_bottom_twips: int | None
    markup: object
    title_format: str
    footnote_format: str
    title_width: object
    footnote_width: object


def doc_defaults(style: RtfStyle | None) -> DocDefaults:
    """The document defaults: the style's shared level, else the option."""
    sh = style.shared if style is not None else {}

    def pick(key):
        return sh[key] if key in sh else _opt(key)

    return DocDefaults(
        font=_opt("font"),
        font_size_half_points=pick("font_size_half_points"),
        row_height_twips=pick("row_height_twips"),
        cell_padding_left_twips=pick("cell_padding_left_twips"),
        cell_padding_right_twips=pick("cell_padding_right_twips"),
        cell_padding_top_twips=pick("cell_padding_top_twips"),
        cell_padding_bottom_twips=pick("cell_padding_bottom_twips"),
        markup=pick("markup"),
        title_format=pick("title_format"),
        footnote_format=pick("footnote_format"),
        title_width=sh.get("title_width"),
        footnote_width=sh.get("footnote_width"),
    )


# -- applying it to a report --------------------------------------------------


def _skip_height(k, own_fs, own_rh) -> bool:
    # a size the element set without a height keeps the height its size implies
    return k == "row_height_twips" and own_fs and not own_rh


def _fill_dict(d: dict, s: dict) -> dict:
    """Write ``s`` into an element's style dict where it left a key unset."""
    out = dict(d)
    own_fs = out.get("font_size_half_points") is not None
    own_rh = out.get("row_height_twips") is not None
    for k, v in s.items():
        if _skip_height(k, own_fs, own_rh):
            continue
        if out.get(k) is None:
            out[k] = v
    return out


def _fill_obj(obj, s: dict, unset=()):
    """The same for a dataclass element (a table, a band).  ``unset``: keys the
    element holds a value for that is only its default.  A key the element has
    no field for (no counterpart in this port) is not written."""
    names = {f.name for f in fields(obj)}
    own_fs = getattr(obj, "font_size_half_points", None) is not None
    own_rh = getattr(obj, "row_height_twips", None) is not None
    changes = {}
    for k, v in s.items():
        if k not in names or _skip_height(k, own_fs, own_rh):
            continue
        if getattr(obj, k) is None or k in unset:
            changes[k] = v
    return replace(obj, **changes) if changes else obj


def _section(st: RtfStyle, s: str) -> dict:
    """A section's keys with the shared font (and, for a band, the shared
    colour) beneath them."""
    low = {}
    if "font" in st.shared:
        low["font"] = st.shared["font"]
    if s in ("header", "footer") and "color" in st.shared:
        low["color"] = st.shared["color"]
    return {**low, **getattr(st, s)}


def _fill_table(tbl, s: dict):
    from .table import RtfTable

    if not isinstance(tbl, RtfTable) or not s:
        return tbl
    return _fill_obj(tbl, s, unset=tbl.style_defaulted)


def _fill_band(hf, s: dict):
    if hf is None or not s:
        return hf
    hf = normalize_hf(hf)
    # a band's border left as the function's default (rtf_header(): none;
    # rtf_footer(): a top rule) is unset; one built by hand without one too
    # (a border passed, even None for none, is the band's own)
    if hf.border_default is True or (hf.border_default is None and hf.border is None):
        return _fill_obj(hf, s, unset=("border",))
    return _fill_obj(hf, {k: v for k, v in s.items() if k != "border"})


def apply_style(st: RtfStyle | None, pages, sections, title_style, footnote_style):
    """The document's style applied to the parts of a report built from it:
    each section (with the shared font / colour) into its modules.  The shared
    level is the document defaults (:func:`doc_defaults`).  Returns the new
    ``(pages, sections, title_style, footnote_style)``; the arguments are not
    changed."""
    if st is None:
        return list(pages), list(sections), dict(title_style), dict(footnote_style)
    tb = _section(st, "table")
    new_pages = [{**p, "content": _fill_table(p.get("content"), tb)} for p in pages]
    ti = _section(st, "titles")
    fn = _section(st, "footnotes")
    hd = _section(st, "header")
    ft = _section(st, "footer")
    new_sections = [
        {**sec, "header": _fill_band(sec.get("header"), hd),
         "footer": _fill_band(sec.get("footer"), ft)}
        for sec in sections
    ]
    return (new_pages, new_sections,
            _fill_dict(title_style, ti), _fill_dict(footnote_style, fn))

"""Page geometry.

Ported from ``R/rtf_page.R`` and ``R/rtfreport.R`` (``.resolve_page_geometry``).
Defaults: landscape US Letter with uniform 0.75" margins.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from . import _commands as C
from .config import _UNSET, _resolve


@dataclass
class Page:
    """Page geometry for an RTF document.

    Args:
        paper_size: ``"letter"`` (default), ``"legal"``, ``"a4"``, ``"a3"``,
            ``"a5"`` (case-insensitive).  Ignored when ``width_in`` /
            ``height_in`` are given.
        orientation: ``"landscape"`` (default) or ``"portrait"``.
        width_in, height_in: Explicit page size in inches.  When supplied these
            win over ``paper_size`` and orientation is inferred
            (``width_in >= height_in`` means landscape).
        margin_*_in: The four page margins in inches (default 0.75).
        header_dist_in, footer_dist_in: Distance (inches) of the header/footer
            band from the page edge.  ``None`` derives it as the full top/bottom
            margin.
    """

    paper_size: str | None = "letter"
    orientation: str | None = "landscape"
    width_in: float | None = None
    height_in: float | None = None
    margin_top_in: float = 0.75
    margin_bottom_in: float = 0.75
    margin_left_in: float = 0.75
    margin_right_in: float = 0.75
    header_dist_in: float | None = None
    footer_dist_in: float | None = None

    def __post_init__(self) -> None:
        _check_orientation(self.orientation)

    def __str__(self) -> str:
        """What R's ``print(<rtf_page>)`` writes: the size, then the margins."""
        def num(v):
            return "?" if v is None else f"{v:.15g}"

        if self.width_in is not None or self.height_in is not None:
            size = f"{num(self.width_in)} x {num(self.height_in)} in"
        else:
            size = f"{self.paper_size or 'letter'} ({self.orientation or 'landscape'})"
        return (f"<rtf_page> {size} \n"
                f"  margins (in): top {num(self.margin_top_in)}, "
                f"bottom {num(self.margin_bottom_in)}, left {num(self.margin_left_in)}, "
                f"right {num(self.margin_right_in)}")

    def geometry(self) -> dict:
        """Resolve to twips: orientation, width, height, margins, band distances."""
        # checked again here, when the document is written: a page given as a
        # dict reads the page.orientation option then (R .resolve_page_geometry())
        _check_orientation(self.orientation)
        orientation, width_twips, height_twips = _resolve_geometry(
            self.paper_size, self.orientation, self.width_in, self.height_in
        )
        ml = C.in_to_twips(self.margin_left_in)
        mr = C.in_to_twips(self.margin_right_in)
        mt = C.in_to_twips(self.margin_top_in)
        mb = C.in_to_twips(self.margin_bottom_in)
        # the page's own distance, else the option, else from the margin (R)
        from .config import _opt

        hd = self.header_dist_in if self.header_dist_in is not None \
            else _opt("page.header_dist_in")
        fd = self.footer_dist_in if self.footer_dist_in is not None \
            else _opt("page.footer_dist_in")
        header_dist = C.in_to_twips(hd) if hd is not None else max(0, mt)
        footer_dist = C.in_to_twips(fd) if fd is not None else max(0, mb)
        return {
            "orientation": orientation,
            "width_twips": width_twips,
            "height_twips": height_twips,
            "margin_left_twips": ml,
            "margin_right_twips": mr,
            "margin_top_twips": mt,
            "margin_bottom_twips": mb,
            "header_dist_twips": header_dist,
            "footer_dist_twips": footer_dist,
        }


def check_page_writable(geo: dict) -> None:
    """Stop when the resolved page leaves nothing to write on (R
    ``.check_page_writable()``, #847): the left + right margins narrower than
    the page, the top + bottom ones lower than it, and a header / footer
    distance on the page."""
    def inch(tw):
        return f"{round(tw / 1440, 4):g}"
    w, h = geo["width_twips"], geo["height_twips"]
    lr = geo["margin_left_twips"] + geo["margin_right_twips"]
    tb = geo["margin_top_twips"] + geo["margin_bottom_twips"]
    if lr >= w:
        raise ValueError(f"The margins (L + R = {inch(lr)} in) leave no writable width "
                         f"on a {inch(w)} in wide page.")
    if tb >= h:
        raise ValueError(f"The margins (T + B = {inch(tb)} in) leave no writable height "
                         f"on a {inch(h)} in high page.")
    for k in ("header_dist", "footer_dist"):
        d = geo.get(f"{k}_twips")
        if d is not None and d >= h:
            raise ValueError(f"`{k}_in` ({inch(d)} in) is not on the {inch(h)} in high page.")


def rtf_page(
    paper_size=_UNSET,
    orientation=_UNSET,
    width_in: float | None = None,
    height_in: float | None = None,
    margin_top_in=_UNSET,
    margin_bottom_in=_UNSET,
    margin_left_in=_UNSET,
    margin_right_in=_UNSET,
    header_dist_in: float | None = None,
    footer_dist_in: float | None = None,
) -> Page:
    """Build a :class:`Page` (mirrors R's ``rtf_page()``).

    Any argument left unset falls back to the ``rtfreporter.page.*`` option and
    then the factory default (see :func:`~rtfreporter.rtfreporter_options`).
    """
    from ._rtext import _is_number

    if paper_size is not _UNSET and paper_size is not None and not isinstance(paper_size, str):
        raise ValueError('`paper_size` must be a single preset name (e.g. "A4") or None.')
    for nm, v in (("width_in", width_in), ("height_in", height_in),
                  ("margin_top_in", margin_top_in), ("margin_bottom_in", margin_bottom_in),
                  ("margin_left_in", margin_left_in), ("margin_right_in", margin_right_in),
                  ("header_dist_in", header_dist_in), ("footer_dist_in", footer_dist_in)):
        if v is _UNSET or v is None:
            continue
        if not _is_number(v) or not math.isfinite(v) or v <= 0:
            raise ValueError(f"`{nm}` must be a single positive number of inches, or None.")
    # with explicit dimensions an unpassed paper_size / orientation stays
    # unset: the dimensions decide (R)
    has_dims = width_in is not None or height_in is not None
    if has_dims and paper_size is _UNSET:
        paper_size = None
    if has_dims and orientation is _UNSET:
        orientation = None
    return Page(
        paper_size=_resolve(paper_size, "page.paper_size"),
        orientation=_resolve(orientation, "page.orientation"),
        width_in=width_in,
        height_in=height_in,
        margin_top_in=_resolve(margin_top_in, "page.margin_top_in"),
        margin_bottom_in=_resolve(margin_bottom_in, "page.margin_bottom_in"),
        margin_left_in=_resolve(margin_left_in, "page.margin_left_in"),
        margin_right_in=_resolve(margin_right_in, "page.margin_right_in"),
        header_dist_in=header_dist_in,
        footer_dist_in=footer_dist_in,
    )


def _check_orientation(orientation) -> None:
    if orientation is not None and orientation not in ("landscape", "portrait"):
        raise ValueError('`orientation` must be "landscape" or "portrait".')


def _resolve_geometry(
    paper_size: str | None,
    orientation: str | None,
    width_in: float | None,
    height_in: float | None,
) -> tuple[str, int, int]:
    if width_in is not None or height_in is not None:
        import warnings

        if paper_size is not None:
            warnings.warn("Both `paper_size` and `width_in`/`height_in` were supplied; the "
                          "explicit dimensions take precedence and `paper_size` is ignored.",
                          UserWarning, stacklevel=2)
        w = width_in if width_in is not None else 11.0
        h = height_in if height_in is not None else 8.5
        inferred = "landscape" if w >= h else "portrait"
        if orientation is not None and orientation != inferred:
            warnings.warn(f'`orientation = "{orientation}"` contradicts the given dimensions '
                          f"({w:g} x {h:g} in, => {inferred}); using the dimensions as given.",
                          UserWarning, stacklevel=2)
        return inferred, C.in_to_twips(w), C.in_to_twips(h)

    key = ("letter" if paper_size is None else paper_size).lower()
    if key not in C.PAPER_SIZES:
        known = ", ".join(C.PAPER_SIZES)
        raise ValueError(f'Unknown `paper_size` "{paper_size}". Known sizes: {known}.')
    base_w, base_h = C.PAPER_SIZES[key]
    long_side = C.in_to_twips(max(base_w, base_h))
    short_side = C.in_to_twips(min(base_w, base_h))
    orient = orientation or "landscape"
    if orient == "landscape":
        return "landscape", long_side, short_side
    return "portrait", short_side, long_side

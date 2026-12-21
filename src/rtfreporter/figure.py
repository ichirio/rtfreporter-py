"""Embedded PNG / JPEG figures.

Ported from ``R/rtfplot.R``.  Reads image dimensions and pixel density (PNG
``pHYs`` chunk, JPEG JFIF density) so a figure defaults to its native size at
its embedded DPI.
"""

from __future__ import annotations

import numbers
import os
import struct
import tempfile
from dataclasses import dataclass
from typing import Literal

_DEFAULT_DPI = 96
_UNSET: float = object()  # type: ignore[assignment]


def _read_png_dims(raw: bytes, path: str = "") -> tuple[int, int]:
    # R .read_png_dims(): the messages are R's
    if len(raw) < 24:
        raise ValueError("File too short to be a valid PNG.")
    if raw[:8] != b"\x89PNG\r\n\x1a\n" or raw[12:16] != b"IHDR":
        raise ValueError(f"Not a PNG file (no PNG signature): {path}")
    width, height = struct.unpack(">II", raw[16:24])
    return width, height


def _read_png_density(raw: bytes):
    """Return ``(dpi_x, dpi_y)`` from the PNG ``pHYs`` chunk, or ``None``."""
    i = 8
    n = len(raw)
    while i + 8 <= n:
        (length,) = struct.unpack(">I", raw[i : i + 4])
        ctype = raw[i + 4 : i + 8]
        if ctype == b"pHYs":
            d = raw[i + 8 : i + 8 + 9]
            if len(d) < 9:
                return None
            ppux, ppuy = struct.unpack(">II", d[0:8])
            unit = d[8]
            if unit == 1 and ppux > 0 and ppuy > 0:
                return ppux * 0.0254, ppuy * 0.0254
            return None
        if ctype in (b"IDAT", b"IEND"):
            break
        i += 12 + length  # 4 len + 4 type + data + 4 CRC
    return None


def _read_jpeg_dims(raw: bytes) -> tuple[int, int]:
    n = len(raw)
    i = 2
    while i < n - 4:
        if raw[i] == 0xFF:
            marker = raw[i + 1]
            if marker in (0xC0, 0xC1, 0xC2):
                height = (raw[i + 5] << 8) + raw[i + 6]
                width = (raw[i + 7] << 8) + raw[i + 8]
                return width, height
            seg_len = (raw[i + 2] << 8) + raw[i + 3]
            i += seg_len + 2
        else:
            i += 1
    raise ValueError("Could not locate SOF marker to read JPEG dimensions.")


def _read_jpeg_density(raw: bytes):
    n = len(raw)
    i = 2
    while i < n - 4:
        if raw[i] != 0xFF:
            i += 1
            continue
        marker = raw[i + 1]
        if marker == 0xE0 and i + 16 <= n and raw[i + 4 : i + 8] == b"JFIF":
            units = raw[i + 11]
            xd = (raw[i + 12] << 8) + raw[i + 13]
            yd = (raw[i + 14] << 8) + raw[i + 15]
            if units == 1 and xd > 0 and yd > 0:
                return float(xd), float(yd)
            if units == 2 and xd > 0 and yd > 0:
                return xd * 2.54, yd * 2.54
            return None
        if marker in (0xD8, 0xD9, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
        else:
            seg_len = (raw[i + 2] << 8) + raw[i + 3]
            i += 2 + seg_len
    return None


@dataclass
class Figure:
    """An embedded PNG or JPEG figure.

    Args:
        path: Path to a PNG or JPEG file.
        width_twips: Display width in twips.  ``None`` uses the native size at
            the image's DPI; if only ``height_twips`` is given, the width is
            derived from the aspect ratio.
        height_twips: Display height in twips (mirror of ``width_twips``).
        align: ``"center"`` (default), ``"left"``, or ``"right"``.
    """

    path: str
    width_twips: int | None = None
    height_twips: int | None = None
    align: str = "center"
    img_type: str = ""
    img_width: int = 0
    img_height: int = 0
    dpi_x: float | None = None
    dpi_y: float | None = None
    _raw: bytes = b""

    def __post_init__(self) -> None:
        with open(self.path, "rb") as fh:
            raw = fh.read()
        self._raw = raw
        # The type is the file's extension, as in R (rtfplot.R); R's EMF
        # files are not embedded here (docs/r-differences.md).
        ext = os.path.splitext(self.path)[1][1:].lower()
        if ext not in ("png", "jpg", "jpeg"):
            raise ValueError("rtfplot supports PNG and JPEG files only.")
        if ext == "png":
            self.img_type = "png"
            self.img_width, self.img_height = _read_png_dims(raw, self.path)
            density = _read_png_density(raw)
        else:
            self.img_type = "jpeg"
            self.img_width, self.img_height = _read_jpeg_dims(raw)
            density = _read_jpeg_density(raw)
        if density is not None:
            self.dpi_x, self.dpi_y = density
        if self.align not in ("left", "center", "right"):
            raise ValueError("`align` must be 'left', 'center', or 'right'.")
        for nm in ("width_twips", "height_twips"):
            v = getattr(self, nm)
            if v is None:
                continue
            if (isinstance(v, bool) or not isinstance(v, numbers.Real) or v != v
                    or v <= 0):
                raise ValueError(
                    f"`{nm}` must be None or a single positive number of twips.")
            # (R as.integer(): a fraction is cut, 1500.6 -> 1500)
            setattr(self, nm, int(v))

    def display_twips(self) -> dict:
        """Resolve the display size (twips), honouring explicit width/height."""
        # A missing DPI falls back to the `figure.default_dpi` option (R).
        from .config import _opt

        fallback = float(_opt("figure.default_dpi") or _DEFAULT_DPI)
        dpi_x = self.dpi_x if self.dpi_x and self.dpi_x > 0 else fallback
        dpi_y = self.dpi_y if self.dpi_y and self.dpi_y > 0 else fallback
        native_w = int(round(self.img_width / dpi_x * 1440))
        native_h = int(round(self.img_height / dpi_y * 1440))
        uw, uh = self.width_twips, self.height_twips
        if uw is not None:
            w = int(uw)
        elif uh is not None:
            w = int(round(uh * self.img_width / self.img_height))
        else:
            w = native_w
        if uh is not None:
            h = int(uh)
        elif uw is not None:
            h = int(round(uw * self.img_height / self.img_width))
        else:
            h = native_h
        return {"w": w, "h": h, "native_w": native_w, "native_h": native_h}

    def __str__(self) -> str:
        """What ``print()`` shows (R ``print.rtfplot()``): the image type and
        file, the native size and resolution, the display size and the
        alignment."""
        import os

        from .config import _opt

        disp = self.display_twips()
        if self.dpi_x and self.dpi_x > 0:
            dpi = f"{round(self.dpi_x):g} x {round(self.dpi_y or self.dpi_x):g} dpi"
        else:
            fallback = float(_opt("figure.default_dpi") or _DEFAULT_DPI)
            dpi = f"dpi unknown, assuming {fallback:g}"

        def tw(t):
            return f"{t / 1440:.2f} in ({t} twips)"

        return "\n".join([
            f"<rtfplot> {self.img_type.upper()}: {os.path.basename(self.path)}",
            f"  Native size:  {self.img_width} x {self.img_height} px  ({dpi})",
            f"  Display:      {tw(disp['w'])} wide x {tw(disp['h'])}",
            f"  Align:        {self.align}"])

    __repr__ = __str__


# -- Drawing an in-memory plot ----------------------------------------------
#
# Every figure in a report is a plot object a moment before it is a file (R
# #394).  So draw the object here, into a PNG at `render_width` x
# `render_height` inches and `render_dpi`, and embed that.  The resolution is
# taken from `render_dpi` rather than read back from the file, so the figure
# lands at exactly the size asked for, whatever the backend wrote.
#
# Dispatch is by capability rather than by package, as in R: an object with
# `savefig()` (a matplotlib Figure, a seaborn grid) is saved at the size, as is
# a matplotlib Axes's Figure; an object with `save(filename, width, height,
# dpi)` (a plotnine ggplot) saves itself, and a function of no arguments draws
# onto a fresh matplotlib figure of the size.  altair and plotly charts are
# not read: they are saved as a PNG by the caller.


def _rtfplot_is_object(x) -> bool:
    if isinstance(x, (str, os.PathLike)):
        return False
    if isinstance(x, (list, tuple)) and all(isinstance(v, (str, os.PathLike)) for v in x):
        # R: a character vector of other than one element names no class
        raise ValueError("A figure is one file path, or one plot object.")
    if x is None or isinstance(x, (bool, int, float, bytes, list, tuple)):
        got = "None" if x is None else f"a {type(x).__name__}"
        raise ValueError(f"A figure is one file path, or one plot object; got {got}.")
    return True


def _rtfplot_render(x, width, height, dpi) -> str:
    for nm, v in (("render_width", width), ("render_height", height), ("render_dpi", dpi)):
        if isinstance(v, bool) or not isinstance(v, numbers.Real) or not v > 0:
            raise ValueError(f"`{nm}` must be a single positive number.")
    mod = type(x).__module__.split(".")[0]
    if mod in ("altair", "plotly"):
        raise ValueError(
            f"Cannot draw a {mod} {type(x).__name__}: {mod} charts are not read.  "
            "Save it as a PNG yourself (altair: chart.save('f.png'); plotly: "
            "fig.write_image('f.png')) and pass the file path."
        )
    if not hasattr(x, "savefig") and hasattr(x, "get_figure") and hasattr(x, "plot"):
        # a matplotlib Axes (seaborn's axes-level functions, lifelines' KM plot
        # and pandas' .plot() return one): draw the Figure it is on
        fig = x.get_figure()
        x = getattr(fig, "figure", fig)  # a SubFigure's root Figure
    fd, path = tempfile.mkstemp(suffix=".png")
    os.close(fd)
    ok = False
    try:
        if hasattr(x, "savefig"):
            fig = getattr(x, "figure", x)  # a seaborn grid holds its Figure
            old = fig.get_size_inches() if hasattr(fig, "get_size_inches") else None
            try:
                if old is not None:
                    fig.set_size_inches(width, height)
                x.savefig(path, dpi=dpi)
            finally:
                if old is not None:
                    fig.set_size_inches(*old)
        elif hasattr(x, "save") and callable(x.save):
            x.save(filename=path, width=width, height=height, dpi=dpi, units="in",
                   verbose=False)
        elif callable(x):
            import matplotlib.pyplot as plt

            fig = plt.figure(figsize=(width, height))
            try:
                x()
                fig.savefig(path, dpi=dpi)
            finally:
                plt.close(fig)
        else:
            raise ValueError(
                f"Cannot draw a {type(x).__name__}: a plot object needs a savefig() "
                "(matplotlib) or save() (plotnine) method, or is a function of no "
                "arguments that draws with matplotlib.  Save the figure yourself and "
                "pass the file path."
            )
        ok = True
    finally:
        if not ok:
            os.unlink(path)
    return path


def _check_draw_device(png_device, render_format) -> None:
    """``png_device`` / ``render_format`` for a plot object (R
    ``.rtfplot_png_device()`` / ``.rtfplot_format()``), with the values
    Python can draw only: a plot is drawn by its own library's PNG writer
    (matplotlib's Agg, which plotnine uses too), so ``png_device`` is
    ``"auto"`` and ``render_format`` is ``"png"``; ``None`` means each."""
    if render_format is not None and render_format != "png":
        raise ValueError('`render_format` must be "png".')
    if png_device is not None and png_device != "auto":
        raise ValueError('`png_device` must be "auto".')


def rtfplot(
    x,
    width_twips: int | None = None,
    height_twips: int | None = None,
    align: str = "center",
    render_width: float = _UNSET,
    render_height: float = _UNSET,
    render_dpi: float = _UNSET,
    png_device: Literal["auto"] | None = None,
    render_format: Literal["png"] | None = None,
) -> Figure:
    """Create an embedded :class:`Figure` -- a PNG or JPEG file, or a plot
    object drawn here and then embedded.

    Args:
        x: A figure.  Either the path to a **PNG or JPEG** file, or a plot
            object to draw: a **matplotlib** ``Figure`` (or anything with a
            ``savefig()`` method, such as a seaborn grid), a matplotlib
            ``Axes`` (drawn as its Figure: seaborn's axes-level plots,
            lifelines' KM plot, pandas' ``.plot()``), a **plotnine** plot
            (anything with ``save(filename, width, height, dpi)``), or a
            **function of no arguments** that draws with matplotlib -- it is
            called on a fresh figure of the render size.
        width_twips: Display width in twips.  ``None`` (default) uses the
            image's native size at its DPI; if only ``height_twips`` is given,
            the width is derived from the native aspect ratio.
        height_twips: Display height in twips (mirror of ``width_twips``).
        align: ``"center"`` (default), ``"left"``, or ``"right"``.
        render_width, render_height: Size **in inches** to draw a plot object
            at (default 6.5 x 4.5, which fits a portrait letter page).  This is
            also the size the figure takes on the page unless ``width_twips`` /
            ``height_twips`` say otherwise.  Refused for a file, which has its
            size already.
        render_dpi: Resolution to draw a plot object at (default 300).  It
            decides how sharp the figure is, **not** how big.
        png_device: The PNG device a plot object is drawn with: ``"auto"``,
            the plot library's own PNG writer (matplotlib's Agg; plotnine
            draws with matplotlib).  ``None`` (default) is ``"auto"``.  Refused
            for a file.
        render_format: The file format a plot object is drawn as: ``"png"``.
            ``None`` (default) is ``"png"``.  Refused for a file.

    EMF output (R's devEMF) and R's ragg / png devices are not supported in
    Python; figures are PNG.

    A matplotlib figure is drawn at the render size and its own size is put
    back afterwards.  Drawing needs the plotting library itself
    (``pip install rtfreporter[plot]`` for matplotlib).
    """
    if _rtfplot_is_object(x):
        _check_draw_device(png_device, render_format)
        rw = 6.5 if render_width is _UNSET else render_width
        rh = 4.5 if render_height is _UNSET else render_height
        rd = 300 if render_dpi is _UNSET else render_dpi
        path = _rtfplot_render(x, rw, rh, rd)
        fig = Figure(path=path, width_twips=width_twips, height_twips=height_twips, align=align)
        # We drew it, so we know its resolution.
        fig.dpi_x = fig.dpi_y = float(rd)
        return fig
    if (any(v is not _UNSET for v in (render_width, render_height, render_dpi))
            or png_device is not None or render_format is not None):
        raise ValueError(
            "`render_width`, `render_height`, `render_dpi`, `png_device` and "
            "`render_format` say how to draw a plot object; a file already has a "
            "size and a resolution."
        )
    if not os.path.isfile(x):
        raise FileNotFoundError(f"Image file not found: {os.fspath(x)}")
    # R rtfplot(): the file's extension says what it is; any other is refused
    # (R also reads .emf, which Python does not yet).
    if os.path.splitext(os.fspath(x))[1].lower() not in (".png", ".jpg", ".jpeg"):
        raise ValueError("rtfplot supports PNG and JPEG files only.")
    return Figure(path=os.fspath(x), width_twips=width_twips, height_twips=height_twips,
                  align=align)

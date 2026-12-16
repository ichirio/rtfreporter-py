"""A table as console text, and a wireframe plot of it.

Ported from ``R/rtftable.R`` (``format.rtftable()``, ``print.rtftable()``,
``summary.rtftable()``) and ``R/plot.R`` (``plot.rtftable()``).  The text is
R's line for line: the column headers (spanning ones too), the cells under
each column's alignment and horizontal rules where the table's border zones
are set, then the metadata block.  Box-drawing characters are used unless the
``print_ascii`` option is set or the console cannot write them.
"""

from __future__ import annotations

import sys
import unicodedata

from ._rtext import r_as_character


def _disp_width(x) -> int:
    """Display columns of a string: a wide / fullwidth character counts two."""
    return sum(2 if unicodedata.east_asian_width(c) in ("W", "F") else
               0 if unicodedata.combining(c) else 1 for c in str(x))


def _pad_cell(text: str, width: int, align: str = "left") -> str:
    gap = width - _disp_width(text)
    if gap <= 0:
        return text
    if align == "right":
        return " " * gap + text
    if align == "center":
        left = gap // 2
        return " " * left + text + " " * (gap - left)
    return text + " " * gap


def _uses_unicode() -> bool:
    from .config import _opt

    if _opt("print_ascii"):
        return False
    enc = (getattr(sys.stdout, "encoding", None) or "").lower().replace("-", "")
    return enc in ("utf8", "cp65001")


def _rule_char(side, unicode: bool):
    if side is None:
        return None
    style = getattr(side, "style", None) or "single"
    if style == "none":
        return None
    if not unicode:
        return "=" if style in ("double", "thick") else "-"
    return {"double": "═", "thick": "━", "dot": "┈",
            "dash": "┄"}.get(style, "─")


def leaf_labels(tbl) -> list[str] | None:
    """Each column's label: the longest a label row or a one-column cell
    gives it (R ``.flatten_col_header_labels()``)."""
    nc = len(tbl.column_names)
    if not tbl.col_header or nc < 1:
        return None
    best = [""] * nc

    def bump(j, lab):
        if 0 <= j < nc and len(lab) > len(best[j]):
            best[j] = lab

    for row in tbl.col_header:
        if row.kind == "labels":
            for j, lab in enumerate((row.labels or [])[:nc]):
                bump(j, lab or "")
        else:
            for cell in row.spans or []:
                if cell.start == cell.end:
                    bump(cell.start, str(cell.label or ""))
    return best


def _lines(s: str) -> list[str]:
    z = s.split("\n") if s else []
    return z or [""]


def format_lines(tbl, n=10) -> list[str]:
    """The table body as console lines (R ``format.rtftable()``)."""
    unicode = _uses_unicode()
    tbl = tbl.sections()[0]  # several data frames: the first one's table (R)
    nc, nr = len(tbl.column_names), len(tbl.rows)
    if nc == 0:
        return []
    cs = tbl.col_spec
    sep = "  "
    sepw = len(sep)
    leaf = leaf_labels(tbl) or list(tbl.column_names)

    try:
        n = float(n)
    except (TypeError, ValueError):
        n = 10.0
    if n != n:
        n = 10.0
    nshow = int(max(0, min(n, nr)))
    colcells = [[r_as_character(r[j] if j < len(r) else None) for r in tbl.rows[:nshow]]
                for j in range(nc)]
    leaf_lines = [_lines(leaf[j] or "") for j in range(nc)]

    width = []
    for j in range(nc):
        dl = max((_disp_width(v) for v in colcells[j]), default=0)
        hl = max(_disp_width(v) for v in leaf_lines[j])
        width.append(max(dl, hl, 1))

    bd = tbl.border

    def side(zone, s):
        z = getattr(bd, zone, None) if bd is not None else None
        return getattr(z, s, None) if z is not None else None

    span_rows = [r for r in tbl.col_header if r.kind != "labels"]
    for row in span_rows:
        for cell in row.spans or []:
            cols = range(cell.start, cell.end + 1)
            need = max([_disp_width(v) for v in str(cell.label or "").split("\n")] + [0])
            avail = sum(width[c] for c in cols) + sepw * (len(cols) - 1)
            if need > avail:
                deficit, k = need - avail, len(cols)
                add = [deficit // k] * k
                for i in range(deficit % k):
                    add[i] += 1
                for i, c in enumerate(cols):
                    width[c] += add[i]
    total_w = sum(width) + sepw * (nc - 1)

    def render_cells(cells_lines, aligns, valign="top"):
        h = max([len(lj) for lj in cells_lines] + [1])
        out = []
        for li in range(h):
            parts = []
            for j in range(nc):
                lj = cells_lines[j]
                idx = li - (h - len(lj)) if valign == "bottom" else li
                txt = lj[idx] if 0 <= idx < len(lj) else ""
                parts.append(_pad_cell(txt, width[j], aligns[j]))
            out.append(sep.join(parts))
        return out

    def render_span(row):
        by_from = {c.start: c for c in row.spans or []}
        units, units_ul = [], []
        col = 0
        while col < nc:
            cell = by_from.get(col)
            if cell is not None:
                to = cell.end
                fw = sum(width[col:to + 1]) + sepw * (to - col)
                lab = str(cell.label or "")
                units.append((_lines(lab), fw, cell.align or "center"))
                ul_on = ((cell.underline or cell.border is not None
                          or side("spanning", "bottom") is not None) and lab != "")
                units_ul.append(_rule_char(_SINGLE, unicode) * fw if ul_on else " " * fw)
                col = to + 1
            else:
                units.append(([""], width[col], "left"))
                units_ul.append(" " * width[col])
                col += 1
        h = max(len(u[0]) for u in units)
        labels = []
        for li in range(h):
            parts = []
            for ln, w, al in units:
                idx = li - (h - len(ln))
                parts.append(_pad_cell(ln[idx] if idx >= 0 else "", w, al))
            labels.append(sep.join(parts))
        ul = sep.join(units_ul)
        return labels, ul, ul.strip(" ") != ""

    out: list[str] = []

    def rule(ch):
        if ch is not None:
            out.append(ch * total_w)

    for t in tbl.titles or []:
        out.append(_pad_cell(str(t), total_w, "center"))
    rule(_rule_char(side("header", "top"), unicode))

    hdr_rows = tbl.col_header or []
    if not hdr_rows:
        from .table import HeaderRow

        hdr_rows = [HeaderRow(kind="labels", labels=list(tbl.column_names) or leaf)]
    for row in hdr_rows:
        if row.kind == "labels":
            lab = [str(v) for v in (row.labels or [])]
            lab += [""] * (nc - len(lab))
            cells = [_lines(lab[j]) for j in range(nc)]
            h_align = [(cs[j].header_align or cs[j].align) or "center" for j in range(nc)]
            out.extend(render_cells(cells, h_align, valign="bottom"))
        else:
            labels, ul, has_ul = render_span(row)
            out.extend(labels)
            if has_ul:
                out.append(ul)

    rule(_rule_char(side("header", "bottom"), unicode))
    rule(_rule_char(side("first_row", "top"), unicode))
    if nshow > 0:
        d_align = [cs[j].align or "left" for j in range(nc)]
        for i in range(nshow):
            cells = [_lines(colcells[j][i]) for j in range(nc)]
            out.extend(render_cells(cells, d_align, valign=tbl.cell_valign or "top"))
    if nshow < nr:
        more = nr - nshow
        dots = "\u2026" if unicode else "..."
        out.append(f"{dots} ({more} more row{'' if more == 1 else 's'})")
    rule(_rule_char(side("last_row", "bottom") or side("body", "bottom"), unicode))
    for f in tbl.footnotes or []:
        out.append(str(f))
    return out


class _Single:
    style = "single"


_SINGLE = _Single()


def _fmt_label_line(labs, width: int = 64) -> str:
    import re

    s = " | ".join(re.sub(r"[\r\n]+", " ", v) for v in labs)
    if len(s) > width:
        s = s[:width - 1] + "…"
    return s


def _num(x) -> str:
    """A number as R's ``paste()`` writes it."""
    return r_as_character(x)


def meta_lines(tbl) -> list[str]:
    """The metadata block (R ``.rtftable_meta_lines()``)."""
    nr, nc = len(tbl.rows), len(tbl.column_names) or len(tbl.col_spec)
    # R lists the labels of a header that was given; a header that is the
    # column names (R: no col_header) is not listed
    if tbl.is_multi:
        out = [f"<rtftable> {len(tbl.section_sizes)} tables, {nr} body rows x {nc} columns"]
        given = tbl.col_header_list[0] is not None
        tbl = tbl.sections()[0]
        hdr = tbl.col_header
    else:
        out = [f"<rtftable> {nr} row{'' if nr == 1 else 's'} x {nc} columns"]
        hdr = tbl.col_header or []
        given = not (len(hdr) == 1 and hdr[0].kind == "labels"
                     and list(hdr[0].labels or []) == list(tbl.column_names))
    labs = leaf_labels(tbl) if given else None
    if labs is not None and any(labs):
        out.append("  Columns:    " + _fmt_label_line(labs))
    nhdr = len(tbl.col_header or [])
    if nhdr > 1:
        out.append(f"  Header rows: {nhdr} (spanning)")
    rt = tbl.row_title if tbl.row_title is not None else [0]
    # R counts columns from 1; this is the 0-based position the argument takes
    out.append("  Row title:  col " + ", ".join(str(int(v)) for v in rt))
    out.append("  Borders:    " + ("none" if tbl.border is None else "set"))
    if tbl.col_rel_width is not None:
        width = "relative " + ":".join(_num(v) for v in tbl.col_rel_width)
    elif tbl.column_widths_twips is not None:
        width = f"fixed ({', '.join(_num(v) for v in tbl.column_widths_twips)} twips)"
    else:
        width = "auto / inherited"
    out.append("  Widths:     " + width)
    if tbl.markup:
        out.append("  Markup:     " + ", ".join(
            m for m in ("script", "relational") if m in tbl.markup))
    if tbl.cell_styles is not None:
        out.append(f"  Cell styles: set ({len(tbl.cell_styles)} rows)")
    if tbl.titles is not None:
        out.append(f"  Titles:     {len(tbl.titles)} line(s)")
    if tbl.footnotes is not None:
        out.append(f"  Footnotes:  {len(tbl.footnotes)} line(s)")
    return out


def print_text(tbl, n=10) -> str:
    """What R's ``print(<rtftable>)`` writes: the body, a blank line, the
    metadata block."""
    body = format_lines(tbl, n)
    return ("\n".join(body) + "\n" if body else "") + "\n" + "\n".join(meta_lines(tbl)) + "\n"


def plot_table(tbl, width: float = 8, ax=None):
    """A wireframe of the table's layout (R ``plot.rtftable()``): the header
    band, the data band, the column guides at their relative widths and the
    table's header / last-row rules.  Needs matplotlib
    (``pip install rtfreporter[plot]``); returns the Axes."""
    try:
        import matplotlib.pyplot as plt
    except ImportError as e:  # pragma: no cover - depends on the install
        raise ImportError("plot() needs matplotlib: pip install rtfreporter[plot]") from e
    ncols = len(tbl.column_names)
    if ax is None:
        _, ax = plt.subplots()
    if ncols == 0:
        return ax
    if tbl.column_widths_twips is not None:
        rel = [float(v) for v in tbl.column_widths_twips]
    elif tbl.col_rel_width is not None:
        rel = [float(v) for v in tbl.col_rel_width]
    else:
        rel = [1.0] * ncols
    tot, acc, xs = sum(rel), 0.0, [0.0]
    for v in rel:
        acc += v
        xs.append(acc / tot * width)
    n_header = (1 if tbl.is_multi and not tbl.multi_header_set
                else max(len(tbl.col_header or []), 1))
    n_data = len(tbl.rows)
    total = n_header + 2
    ax.set_xlim(0, width)
    ax.set_ylim(total, 0)
    ax.set_axis_off()
    n_dfs = len(tbl.section_sizes) if tbl.is_multi else 1
    ax.set_title(f"<rtftable> {ncols} col x {n_data} data rows"
                 + (f" ({n_dfs} data.frames)" if n_dfs > 1 else ""), fontsize=10)
    ax.add_patch(plt.Rectangle((0, 0), width, n_header, color="0.9", lw=0))
    ax.text(width / 2, n_header / 2, f"column header x {n_header}",
            ha="center", va="center", fontweight="bold", fontsize=9)
    ax.text(width / 2, n_header + 1, f"data rows ({n_data})",
            ha="center", va="center", fontsize=9)
    for x in xs[1:]:
        ax.plot([x, x], [0, total], color="0.85", ls=":", lw=1)
    b = tbl.border
    if b is not None:
        if b.header is not None and b.header.top is not None:
            ax.plot([0, width], [0, 0], color="black", lw=2)
        if b.header is not None and b.header.bottom is not None:
            ax.plot([0, width], [n_header, n_header], color="black", lw=2)
        if b.last_row is not None and b.last_row.bottom is not None:
            ax.plot([0, width], [total, total], color="black", lw=2)
    return ax


# -- plot() for borders and documents (R plot.R) ------------------------------


def _plt():
    try:
        import matplotlib.pyplot as plt
    except ImportError as e:  # pragma: no cover - depends on the install
        raise ImportError("plot() needs matplotlib: pip install rtfreporter[plot]") from e
    return plt


def _side_spec(side):
    ls = {"dash": "--", "dot": ":"}.get(side.style, "-")
    lw = 3 if side.style == "thick" else 2 if side.style == "double" else 1
    return {"ls": ls, "lw": lw, "color": side.color or "black"}


def _draw_side(ax, side, x0, x1, y):
    if side is None:
        return
    spec = _side_spec(side)
    ax.plot([x0, x1], [y, y], **spec)
    if side.style == "double":
        ax.plot([x0, x1], [y + 0.15, y + 0.15], **spec)


def _draw_vside(ax, side, y0, y1, x):
    if side is None:
        return
    spec = _side_spec(side)
    ax.plot([x, x], [y0, y1], **spec)
    if side.style == "double":
        ax.plot([x + 0.15, x + 0.15], [y0, y1], **spec)


def _canvas(ax, xlim, ylim, title, aspect=True):
    plt = _plt()
    if ax is None:
        _, ax = plt.subplots()
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    if aspect:
        ax.set_aspect("equal")
    ax.set_axis_off()
    ax.set_title(title, fontsize=9)
    return ax


def plot_border_side(x, ax=None):
    """A swatch of the line in its own style, width and colour (R
    ``plot.rtf_border_line()``); returns the Axes."""
    ax = _canvas(ax, (0, 10), (0, 4), f"<rtf_border_line: {x.style}, {x.width} twips"
                 + (f", {x.color}" if x.color else "") + ">")
    _draw_side(ax, x, 1, 9, 2)
    return ax


def plot_border(x, ax=None):
    """A square showing which of the four edges carry a border (R
    ``plot.rtf_border()``); returns the Axes."""
    plt = _plt()
    ax = _canvas(ax, (0, 10), (0, 10), "<rtf_border>")
    ax.add_patch(plt.Rectangle((2, 2), 6, 6, fill=False, ec="0.8", ls=":"))
    _draw_side(ax, x.top, 2, 8, 8)
    _draw_side(ax, x.bottom, 2, 8, 2)
    _draw_vside(ax, x.left, 2, 8, 2)
    _draw_vside(ax, x.right, 2, 8, 8)
    return ax


def plot_table_border(x, ax=None):
    """A schematic table showing which zone gives which border (R
    ``plot.rtf_table_border()``); returns the Axes."""
    plt = _plt()
    ax = _canvas(ax, (0, 12), (0, 10), "<rtf_table_border>", aspect=False)
    zones = [("header", 7.5, 9, x.header), ("first_row", 6, 7.5, x.first_row or x.body),
             ("body", 3, 6, x.body), ("last_row", 1.5, 3, x.last_row or x.body)]
    for label, y0, y1, b in zones:
        ax.add_patch(plt.Rectangle((2, y0), 8, y1 - y0, fill=False, ec="0.8", ls=":"))
        ax.text(1.7, (y0 + y1) / 2, label, ha="right", va="center", fontsize=8)
        if b is None:
            continue
        _draw_side(ax, b.top, 2, 10, y1)
        _draw_side(ax, b.bottom, 2, 10, y0)
        _draw_vside(ax, b.left, y0, y1, 2)
        _draw_vside(ax, b.right, y0, y1, 10)
    return ax


def plot_document(doc, max_pages=12):
    """A grid of page thumbnails: the header / footer bands, the title,
    the content and the footnote of each page (R ``plot.rtf_document()``).
    Returns the matplotlib Figure."""
    from .figure import Figure
    from .table import RtfTable

    plt = _plt()
    pages = doc._pages
    n_total = len(pages)
    n_show = min(n_total, int(max_pages))
    if n_show == 0:
        fig, ax = plt.subplots()
        ax.set_axis_off()
        ax.set_title("<rtf_document -- no pages yet>")
        return fig
    ncol = min(n_show, 4)
    nrow = -(-n_show // ncol)
    fig, axes = plt.subplots(nrow, ncol, squeeze=False)
    geo = doc.page.geometry()
    pw, ph = geo["width_twips"] / 1440, geo["height_twips"] / 1440

    def rect(ax, x0, y0, x1, y1, **kw):
        ax.add_patch(plt.Rectangle((x0, y0), x1 - x0, y1 - y0, **kw))

    for i, ax in enumerate(axes.flat):
        ax.set_axis_off()
        if i >= n_show:
            continue
        ax.set_xlim(0, pw)
        ax.set_ylim(ph, 0)
        ax.set_aspect("equal")
        ax.set_title(f"Page {i + 1} / {n_total}", fontsize=8)
        rect(ax, 0, 0, pw, ph, fill=False, ec="black")
        rect(ax, 0.5, 0.4, pw - 0.5, 0.9, color="0.92", lw=0)
        ax.text(pw / 2, 0.65, "header", ha="center", va="center", fontsize=6, color="0.4")
        rect(ax, 0.5, ph - 0.9, pw - 0.5, ph - 0.4, color="0.92", lw=0)
        ax.text(pw / 2, ph - 0.65, "footer", ha="center", va="center", fontsize=6, color="0.4")
        rect(ax, 0.6, 1.0, pw - 0.6, 1.5, color="0.97", lw=0)
        ax.text(pw / 2, 1.25, "title", ha="center", va="center", fontsize=6, color="0.5")
        ct = pages[i].get("content")
        label = ("table" if isinstance(ct, RtfTable) else
                 "figure" if isinstance(ct, Figure) else "content")
        rect(ax, 0.6, 1.7, pw - 0.6, ph - 1.4, fc="white", ec="0.6")
        ax.text(pw / 2, (1.7 + ph - 1.4) / 2, label, ha="center", va="center",
                fontsize=8, fontweight="bold")
        rect(ax, 0.6, ph - 1.3, pw - 0.6, ph - 1.0, color="0.97", lw=0)
        ax.text(pw / 2, ph - 1.15, "footnote", ha="center", va="center", fontsize=5, color="0.5")
    if n_total > n_show:
        fig.text(0.5, 0.01, f"({n_total - n_show} more page(s) not shown -- "
                 f"pass max_pages = {n_total})", ha="center", fontsize=8, color="0.5")
    return fig

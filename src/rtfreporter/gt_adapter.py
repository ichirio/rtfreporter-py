"""Full-featured ``great_tables`` (GT) adapter.

Ported from the R package's ``R/gt_adapter.R``.  Reads a ``great_tables.GT``
object into the pieces :func:`~rtfreporter.rtftable` consumes:

* the **rendered/display body** (``fmt_*`` formatted values, hidden columns
  dropped, row groups interleaved as indented stub rows),
* **column labels** (``cols_label``) and **multi-level spanners**
  (``tab_spanner``) as stacked header rows,
* per-column **alignment** and **widths**,
* per-cell **styles** from ``tab_style`` (bold / italic / underline / align /
  text colour and cell borders) mapped onto the table model's ``cell_styles``
  and header channels,
* **title + subtitle** into the title block and **footnotes + source notes**
  into the footnote block, with gt's **footnote marks** (``^{1}``) on the
  cells, labels, spanners, titles and footnote lines, numbered as gt numbers
  them,
* best-effort **summary / grand-summary rows** where the installed
  great_tables version exposes them.

Which of these metadata channels are read is controlled by ``read_meta`` -- a
token mechanism equivalent to the R adapter's (see :data:`GT_META_TOKENS`).
The clean reshaped body is *always* produced; only the metadata channels are
gated.

**Dependency philosophy** (inherited from the R package): prefer great_tables'
public API; when unavailable, read the object's own data slots directly.  Every
version-fragile read is isolated behind a small helper with a fallback, so a
great_tables upgrade degrades gracefully rather than crashing.
"""

from __future__ import annotations

import math
import re
import warnings
from dataclasses import dataclass, replace
from typing import Any

from .borders import Border, BorderSide, merge_border
from .table import HeaderRow, SpanCell

#: The metadata tokens ``read_meta`` may enable for a GT object.  ``True`` reads
#: them all, ``False`` reads none (the clean body is still produced), and a
#: list/tuple of these names reads exactly the named channels.
GT_META_TOKENS = (
    "col_header",
    "alignment",
    "spanning",
    "widths",
    "titles",
    "footnotes",
    "footnote_marks",
    "styles",
)

#: The token a data frame's ``read_meta`` may name (R's data.frame adapter).
FRAME_META_TOKENS = ("labels",)

# solid/double/dashed/dotted/hidden -> rtfreporter border styles.
_BORDER_STYLE_MAP = {
    "solid": "single",
    "double": "double",
    "dashed": "dash",
    "dotted": "dot",
    "hidden": "none",
}

# A minimal CSS named-colour table (great_tables accepts hex or names).  Unknown
# names fall back to "no colour" (the RTF default), matching the R adapter's
# graceful behaviour when a colour cannot be resolved.
_NAMED_COLORS = {
    "black": "#000000",
    "white": "#FFFFFF",
    "red": "#FF0000",
    "green": "#008000",
    "lime": "#00FF00",
    "blue": "#0000FF",
    "yellow": "#FFFF00",
    "orange": "#FFA500",
    "gray": "#808080",
    "grey": "#808080",
    "silver": "#C0C0C0",
    "navy": "#000080",
    "purple": "#800080",
    "maroon": "#800000",
    "teal": "#008080",
    "olive": "#808000",
    "aqua": "#00FFFF",
    "cyan": "#00FFFF",
    "fuchsia": "#FF00FF",
    "magenta": "#FF00FF",
}


# ============================================================================
#  read_meta token resolution (shared, equivalent to R's .resolve_meta_tokens)
# ============================================================================


def resolve_meta_tokens(read, allowed, label: str) -> tuple[str, ...]:
    """Resolve a ``read_meta`` value to the concrete set of tokens to read.

    Args:
        read: ``False``/``None`` (no tokens), ``True`` (all ``allowed``), or an
            iterable of token names.
        allowed: The tokens valid for this adapter.
        label: A short adapter name used in the error message.

    Returns:
        A tuple of the tokens to read (possibly empty).

    Raises:
        ValueError: If ``read`` contains a token not in ``allowed``.
    """
    if read is None or read is False:
        return ()
    if read is True:
        return tuple(allowed)
    if isinstance(read, str):
        read = [read]
    try:
        tokens = list(read)
    except TypeError as exc:  # not iterable
        raise ValueError(
            "`read_meta` must be False/True or a list of token names."
        ) from exc
    if not all(isinstance(t, str) for t in tokens):
        # R: c(TRUE, FALSE) is neither one flag nor tokens
        raise ValueError("`read_meta` must be False/True or a list of token names.")
    bad =[t for t in tokens if t not in allowed]
    if bad:
        # a token only another adapter reads is skipped (a list mixing
        # adapters shares one `read_meta`); one no adapter reads stops (R)
        everything = (*GT_META_TOKENS, *FRAME_META_TOKENS)
        unknown = [t for t in bad if t not in everything]
        if unknown:
            def q(ts):
                return ", ".join(f"‘{t}’" for t in ts)
            others = [t for t in everything if t not in allowed]
            raise ValueError(
                f"Unknown {label} `read_meta` token(s): {q(unknown)}.  Allowed: "
                f"{q(allowed)}; tokens only another adapter reads are skipped: {q(others)}"
            )
        tokens = [t for t in tokens if t not in bad]
    return tuple(tokens)


# ============================================================================
#  Detection + version-fragile slot access
# ============================================================================


def is_gt(x) -> bool:
    """Return True if ``x`` is a great_tables ``GT`` object (cheap duck-check)."""
    return type(x).__name__ == "GT" and hasattr(x, "_tbl_data") and hasattr(x, "_boxhead")


def _slot(gt, name, default=None):
    """Read ``gt.<name>`` defensively (returns ``default`` on any failure)."""
    try:
        return getattr(gt, name)
    except Exception:  # pragma: no cover - defensive
        return default


# ============================================================================
#  Small value helpers
# ============================================================================


def _is_na(v) -> bool:
    if v is None:
        return True
    if isinstance(v, float) and math.isnan(v):
        return True
    try:
        import pandas as pd

        res = pd.isna(v)
        if res is True:
            return True
    except Exception:
        pass
    return False


_TAG_RE = re.compile(r"<[^>]+>")
_BR_RE = re.compile(r"<br\s*/?>", re.IGNORECASE)


_MARK_SPAN_RE = re.compile(r"<span[^>]*gt_footnote_marks[^>]*>.*?</span>", re.DOTALL)
_SUP_RE = re.compile(r"<sup>(.*?)</sup>", re.DOTALL)


def _mark_span(m) -> str:
    """A footnote-mark span as ``^{mark}`` markup; one holding only spaces is
    no mark (R .convert_footnote_marks())."""
    sp = m.group(0)
    sup = _SUP_RE.search(sp)
    mark = sup.group(1) if sup else _TAG_RE.sub("", sp)
    mark = re.sub("[\u200b\u00a0]", "", mark).strip()
    return "^{" + mark + "}" if mark else ""


def _strip_html(s: str) -> str:
    """Strip the HTML great_tables' HTML formatters can emit; ``<br>`` -> newline;
    a footnote-mark span -> ``^{mark}``; an entity -> its character (gt in R
    writes the character, great_tables some as entities: ``&mdash;``)."""
    if "<" not in s and "&" not in s:
        return s
    if "gt_footnote_marks" in s:
        s = _MARK_SPAN_RE.sub(_mark_span, s)
    s = _BR_RE.sub("\n", s)
    s = _TAG_RE.sub("", s)
    s = (
        s.replace("&nbsp;", " ")
        .replace("&amp;", "&")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
    )
    if "&" in s:
        import html

        s = html.unescape(s)
    if not s.strip():
        return ""
    return s


def _to_text(v) -> str:
    if _is_na(v):
        return ""
    return str(v)


def _flatten_label(label) -> str:
    if label is None:
        return ""
    if isinstance(label, (list, tuple)):
        return " ".join(_flatten_label(x) for x in label if x is not None)
    if type(label).__name__ in ("Html", "Md") and hasattr(label, "text"):
        # html() / md(): its text, as R reads it -- rendered, tags stripped,
        # <br> a line break
        try:
            from great_tables._text import _process_text

            return _strip_html(_process_text(label)).strip()
        except Exception:  # pragma: no cover - version-fragile
            return _strip_html(str(label.text))
    return str(label)


def _normalize_color(x) -> str | None:
    """``"#RRGGBB"`` / ``"#RGB"`` / a CSS name -> ``"#RRGGBB"``; ``None`` if unusable.

    An ``"#RRGGBBAA"`` alpha suffix is dropped.  Returns ``None`` for anything
    that cannot be resolved so the caller simply omits the colour.
    """
    if x is None:
        return None
    s = str(x).strip()
    if not s:
        return None
    if s.startswith("#"):
        hexpart = s[1:]
        if len(hexpart) in (3, 4) and all(c in "0123456789abcdefABCDEF" for c in hexpart):
            hexpart = "".join(c * 2 for c in hexpart[:3])
        if len(hexpart) >= 6 and all(c in "0123456789abcdefABCDEF" for c in hexpart[:6]):
            return "#" + hexpart[:6].upper()
        return None
    return _NAMED_COLORS.get(s.lower())


def _color_is_transparent(raw) -> bool:
    """A transparent / zero-alpha border colour yields NO border (R gotcha)."""
    if raw is None:
        return False
    s = str(raw).strip().lower()
    if s == "transparent":
        return True
    # 8-digit hex "#RRGGBBAA" with AA == 00.
    if s.startswith("#") and len(s) >= 9 and s[7:9] == "00":
        return True
    return False


# ============================================================================
#  tab_style() -> (border, text) extraction
# ============================================================================


def _style_class(obj) -> str:
    return type(obj).__name__


def _px_or_pt_to_twips(weight) -> int:
    """great_tables border weight ('1px' / '2pt' / int) -> twips (px x15, pt x20)."""
    if weight is None:
        return 15
    s = str(weight).strip().lower()
    m = re.match(r"^([0-9.]+)\s*(px|pt)?$", s)
    if not m:
        return 15
    num = float(m.group(1))
    unit = m.group(2)
    if unit == "pt":
        return max(1, int(round(num * 20)))
    return max(1, int(round(num * 15)))  # px and bare numbers


def _border_side_from_decl(color, style, weight) -> BorderSide | None:
    """One great_tables border declaration -> :class:`BorderSide` or ``None``."""
    if _color_is_transparent(color):
        return None
    rtf_style = _BORDER_STYLE_MAP.get(str(style or "solid").lower())
    if rtf_style is None:
        return None
    if rtf_style == "none":
        return BorderSide(style="none")
    width = _px_or_pt_to_twips(weight)
    hexcol = _normalize_color(color)
    if hexcol == "#000000":
        hexcol = None  # black is the RTF default; omit it
    return BorderSide(style=rtf_style, width=width, color=hexcol)


def _borders_from_cellstyle(cs) -> Border | None:
    """A great_tables ``CellStyleBorders`` -> :class:`Border` (or ``None``)."""
    sides = getattr(cs, "sides", "all")
    if isinstance(sides, str):
        sides = [sides]
    sides = list(sides or [])
    if "all" in sides:
        sides = ["top", "bottom", "left", "right"]
    side = _border_side_from_decl(
        getattr(cs, "color", "#000000"),
        getattr(cs, "style", "solid"),
        getattr(cs, "weight", "1px"),
    )
    if side is None:
        return None
    kw = {s: side for s in sides if s in ("top", "bottom", "left", "right")}
    if not kw:
        return None
    return Border(**kw)


def _text_from_cellstyle(cs) -> dict:
    """A great_tables ``CellStyleText`` -> a dict of the fields rtfreporter keeps."""
    out: dict[str, Any] = {}
    if str(getattr(cs, "weight", "") or "") == "bold":
        out["bold"] = True
    if str(getattr(cs, "style", "") or "") == "italic":
        out["italic"] = True
    decorate = getattr(cs, "decorate", None)
    if decorate is not None and "underline" in str(decorate):
        out["underline"] = True
    align = str(getattr(cs, "align", "") or "")
    if align in ("left", "center", "right"):
        out["align"] = align
    color = _normalize_color(getattr(cs, "color", None))
    if color is not None:
        out["color"] = color
    return out


def _split_style_set(style_list) -> tuple[Border | None, dict]:
    """A great_tables style set (list of CellStyle*) -> (border, text-dict)."""
    border: Border | None = None
    text: dict[str, Any] = {}
    for cs in style_list or []:
        cls = _style_class(cs)
        if cls == "CellStyleBorders":
            b = _borders_from_cellstyle(cs)
            if b is not None:
                border = b if border is None else merge_border(border, b)
        elif cls == "CellStyleText":
            text.update(_text_from_cellstyle(cs))
        # CellStyleFill / CellStyleCss have no RTF counterpart; ignored.
    return border, text


@dataclass
class _LocStyle:
    """Accumulated (border, text) for one styled location."""

    border: Border | None = None
    text: dict[str, Any] | None = None

    def merge(self, border: Border | None, text: dict) -> None:
        if border is not None:
            self.border = border if self.border is None else merge_border(self.border, border)
        if text:
            if self.text is None:
                self.text = {}
            self.text.update(text)


def _styles_by_location(gt) -> dict[str, dict]:
    """Fold ``gt._styles`` into per-location accumulators.

    Returns a dict with keys ``"label"`` (by column var), ``"spanner"`` (by
    spanner id), ``"body"`` (by ``(var, rownum)``) and ``"stub"`` (by rownum).
    Later declarations override earlier ones per field (great_tables' order).
    """
    acc = {"label": {}, "spanner": {}, "body": {}, "stub": {}}
    styles = _slot(gt, "_styles") or []
    for si in styles:
        border, text = _split_style_set(getattr(si, "styles", None))
        if border is None and not text:
            continue
        loc = getattr(si, "locname", None)
        loc_cls = _style_class(loc)
        if loc_cls == "LocColumnLabels":
            key = getattr(si, "colname", None)
            bucket = "label"
        elif loc_cls == "LocSpannerLabels":
            grp = getattr(si, "grpname", None)
            # grpname may be a list of spanner ids.
            for sid in (grp if isinstance(grp, (list, tuple)) else [grp]):
                if sid is None:
                    continue
                acc["spanner"].setdefault(str(sid), _LocStyle()).merge(border, text)
            continue
        elif loc_cls == "LocBody":
            key = (getattr(si, "colname", None), getattr(si, "rownum", None))
            bucket = "body"
        elif loc_cls == "LocStub":
            key = getattr(si, "rownum", None)
            bucket = "stub"
        else:
            continue  # title / stubhead / row groups / footnotes: no per-cell home
        if key is None or (isinstance(key, tuple) and key[0] is None):
            continue
        acc[bucket].setdefault(key, _LocStyle()).merge(border, text)
    return acc


# ============================================================================
#  Boxhead / body reshaping
# ============================================================================


def _type_name(col) -> str:
    t = getattr(col, "type", None)
    name = getattr(t, "name", None)
    if name:
        return name
    return str(t).rsplit(".", 1)[-1]


def _raw_columns(tbl_data) -> dict[str, list]:
    """A pandas/polars frame -> ``{column_name: [values]}`` (no hard dependency)."""
    mod = type(tbl_data).__module__.split(".")[0]
    if mod == "polars":
        return {k: list(v) for k, v in tbl_data.to_dict(as_series=False).items()}
    # pandas (duck-typed).
    return {str(c): list(tbl_data[c]) for c in tbl_data.columns}


def _gt_version() -> str:
    try:
        from importlib.metadata import version

        return version("great_tables")
    except Exception:  # pragma: no cover
        return "version unknown"


def _display_matrix(gt) -> dict[str, list[str]]:
    """Rendered/display value for every data column (formatted where available)."""
    raw = _raw_columns(gt._tbl_data)
    disp = {c: [_to_text(v) for v in vals] for c, vals in raw.items()}
    try:
        built = gt._build_data(context="html")
        body = _raw_columns(built._body.body)
        for c, bvals in body.items():
            if c not in disp:
                continue
            col = disp[c]
            for i, bv in enumerate(bvals):
                if i < len(col) and not _is_na(bv):
                    col[i] = _strip_html(_to_text(bv))
    except Exception as e:  # pragma: no cover - version-fragile
        # Do not fall back to the unformatted values: the table would print
        # other numbers than the GT shows, with nothing to say so.
        raise RuntimeError(
            "Could not read the formatted values of this GT object with the "
            f"installed great_tables ({_gt_version()}): {type(e).__name__}: {e}"
        ) from e
    return disp


@dataclass
class _Boxh:
    group_var: str | None
    stub_var: str | None
    default_vars: list[str]
    align: dict[str, str | None]
    width: dict[str, Any]
    #: Every stub column, in boxhead order (``rowname_col=["g", "id"]``).
    stub_vars: list[str] | None = None


def _read_boxhead(gt) -> _Boxh:
    boxhead = _slot(gt, "_boxhead") or []
    group_var = stub_var = None
    stub_vars: list[str] = []
    default_vars: list[str] = []
    align: dict[str, str | None] = {}
    width: dict[str, Any] = {}
    for col in boxhead:
        var = getattr(col, "var", None)
        tname = _type_name(col)
        align[var] = getattr(col, "column_align", None)
        width[var] = getattr(col, "column_width", None)
        if tname == "row_group" and group_var is None:
            group_var = var
        elif tname == "stub":
            stub_vars.append(var)
            if stub_var is None:
                stub_var = var
        elif tname == "default":
            default_vars.append(var)
        # "hidden" columns are dropped.
    return _Boxh(group_var, stub_var, default_vars, align, width, stub_vars)


def _stub_rows(gt):
    """Return ``(rows_meta, group_order)`` where rows_meta is a list of
    ``(data_idx, group_id, rowname, indent)`` and group_order the render order
    of group ids (empty when the table has no row groups)."""
    stub = _slot(gt, "_stub")
    rows_meta = []
    group_order: list = []
    if stub is not None:
        try:
            group_order = [g for g in (getattr(stub, "group_ids", None) or []) if g is not None]
            for r in stub:
                rows_meta.append(
                    (
                        getattr(r, "rownum_i", len(rows_meta)),
                        getattr(r, "group_id", None),
                        getattr(r, "rowname", None),
                        int(getattr(r, "indent", 0) or 0),
                    )
                )
        except Exception as e:  # pragma: no cover - version-fragile
            # Do not drop the row groups and stub labels without a word.
            raise RuntimeError(
                "Could not read the row groups and stub of this GT object with "
                f"the installed great_tables ({_gt_version()}): {type(e).__name__}: {e}"
            ) from e
    return rows_meta, group_order


# ============================================================================
#  Footnote marks (R .gt_footnote_marks())
# ============================================================================
#
#  gt numbers its footnote marks when it renders the table: the places a
#  footnote is attached are put in reading order -- title, subtitle, stubhead,
#  spanners (top level first), column labels, then the body (row by row in
#  render order, stub first) -- each distinct footnote text takes the next
#  number in that order, and the number goes through the ``footnotes_marks``
#  option (numbers, letters, symbols).  A place with several footnotes carries
#  the marks joined by ",".  The footer prints each (mark, text) once, the
#  notes with no location first (``footnotes_order``: "marks_last", the
#  default; "marks_first"; "preserve_order").  read_meta token:
#  "footnote_marks".

#: great_tables location class -> (gt's locname, gt's locnum).
_FOOTNOTE_LOCS = {
    "LocTitle": ("title", 1.0),
    "LocSubTitle": ("subtitle", 2.0),
    "LocStubhead": ("stubhead", 2.5),
    "LocSpannerLabels": ("columns_groups", 3.0),
    "LocColumnLabels": ("columns_columns", 4.0),
    "LocBody": ("data", 5.0),
    "LocStub": ("stub", 5.0),
    "LocRowGroups": ("row_groups", 5.0),
    "LocSummary": ("summary_cells", 5.0),
    "LocSummaryStub": ("summary_cells", 5.0),
    "LocGrandSummary": ("grand_summary_cells", 6.0),
    "LocGrandSummaryStub": ("grand_summary_cells", 6.0),
}

#: "standard" / "extended" footnote mark sets (gt's).
_MARK_SYMBOLS = ["*", "\u2020", "\u2021", "\u00a7", "\u2016", "\u00b6"]


def _gt_option(gt, name, default):
    opts = _slot(gt, "_options")
    opt = getattr(opts, name, None) if opts is not None else None
    v = getattr(opt, "value", None) if opt is not None else None
    return default if v is None or (isinstance(v, (list, tuple, str)) and not len(v)) else v


def _mark_symbols(ids: list[int], marks) -> list[str]:
    """Footnote numbers -> marks by the ``footnotes_marks`` option; past the
    end of a set the marks double ("**", "aa") (R .gt_mark_symbols())."""
    if marks == "numbers":
        return [str(i) for i in ids]
    if marks == "LETTERS":
        sym = [chr(c) for c in range(ord("A"), ord("Z") + 1)]
    elif marks == "letters":
        sym = [chr(c) for c in range(ord("a"), ord("z") + 1)]
    elif marks == "standard":
        sym = _MARK_SYMBOLS[:4]
    elif marks == "extended":
        sym = _MARK_SYMBOLS
    else:
        sym = [str(m) for m in (marks if isinstance(marks, (list, tuple)) else [marks])]
    return [sym[(i - 1) % len(sym)] * ((i - 1) // len(sym) + 1) for i in ids]


def _mark_spec(mark: str, spec) -> str:
    """A mark dressed as the ``footnotes_spec_ref`` / ``_ftr`` option asks, as
    ``^{mark}`` superscript markup when the spec has "^" (R .gt_mark_spec())."""
    spec = spec if isinstance(spec, str) else "^i"
    if "." in spec:
        mark = mark + "."
    if "(" in spec:
        mark = "(" + mark
    if "[" in spec:
        mark = "[" + mark
    if ")" in spec:
        mark = mark + ")"
    if "]" in spec:
        mark = mark + "]"
    return "^{" + mark + "}" if "^" in spec else mark


def _add_mark(label: str, mark: str | None) -> str:
    """``label`` with gt's footnote mark(s) after it (R .gt_add_mark())."""
    return label + mark if mark else label


def _put_mark(text: str, mark) -> str:
    """A body cell with its mark: ``(mark, "left")`` goes before the text and a
    no-break space, as gt places a mark on a right-aligned cell (R reads it
    so); else after it."""
    if not mark:
        return text
    m, side = mark
    return f"{m}\u00a0{text}" if side == "left" else f"{text}{m}"


def _footnote_text(texts) -> str | None:
    if texts is None:
        return None
    parts = [_flatten_label(t) for t in (texts if isinstance(texts, (list, tuple)) else [texts])]
    parts = [t for t in parts if t]
    return " ".join(parts) if parts else None


def _gt_footnote_marks(gt, bx: _Boxh, rows_meta, group_order) -> dict | None:
    """gt's footnote marks: ``label`` (by column var), ``spanner`` (by
    spanner id), ``stubhead`` / ``title`` / ``subtitle`` (a mark or None),
    ``group`` (by row-group id), ``body`` (by ``(data row, var)``, ``""`` for
    the stub: ``(mark, side)``) and ``lines`` (the footnote lines, each
    ``"^{mark} text"`` or the bare text of a note with no location, in gt's
    order).  ``None`` when the table has no footnotes (R .gt_footnote_marks())."""
    fns = list(_slot(gt, "_footnotes") or [])
    if not fns:
        return None
    default_vars = list(bx.default_vars)
    stub_vars = list(bx.stub_vars or [])
    heading = _slot(gt, "_heading")
    has_title = bool(_flatten_label(getattr(heading, "title", None))) if heading else False
    has_sub = bool(_flatten_label(getattr(heading, "subtitle", None))) if heading else False

    # body rows in render order: a group's rows together, in the groups' order
    if group_order:
        order = sorted(range(len(rows_meta)),
                       key=lambda k: (group_order.index(rows_meta[k][1])
                                      if rows_meta[k][1] in group_order else len(group_order), k))
    else:
        order = list(range(len(rows_meta)))
    pos = {rows_meta[k][0]: n + 1 for n, k in enumerate(order)}
    group_rows: dict = {}
    for data_idx, gid, _r, _i in rows_meta:
        group_rows.setdefault(gid, []).append(pos[data_idx])
    spanners = {str(getattr(sp, "spanner_id", "")): sp for sp in (_slot(gt, "_spanners") or [])}

    recs = []  # (idx, loc, locnum, rownum, colnum, text, col, grp, rowkey, placement)
    for i, f in enumerate(fns):
        cls = type(getattr(f, "locname", None)).__name__
        if getattr(f, "locname", None) is None:
            loc, locnum = "none", 0.0
        elif cls in _FOOTNOTE_LOCS:
            loc, locnum = _FOOTNOTE_LOCS[cls]
        else:
            continue
        text = _footnote_text(getattr(f, "footnotes", None))
        col = getattr(f, "colname", None)
        grp = getattr(f, "grpname", None)
        rn = getattr(f, "rownum", None)
        if text is None:
            continue
        if loc in ("data", "columns_columns") and col not in default_vars:
            continue
        if col is not None and col not in default_vars + stub_vars:
            continue
        if (loc == "title" and not has_title) or (loc == "subtitle" and not has_sub):
            continue
        if loc == "row_groups" and grp not in group_rows:
            continue
        rownum = colnum = None
        if loc in ("data", "stub"):
            rownum = pos.get(rn) if rn is not None else None
            if loc == "data":
                colnum = default_vars.index(col) + 1
            elif col is None or col not in stub_vars:
                colnum = 0
            else:
                colnum = -(len(stub_vars) - stub_vars.index(col))
        elif loc == "row_groups":
            rownum, colnum = min(group_rows[grp]) - 0.1, 1
        elif loc == "summary_cells":
            rows = group_rows.get(grp) or [0]
            rownum = (rn or 0) / 100 + max(rows)
            colnum = default_vars.index(col) + 1 if col in default_vars else 0
        elif locnum == 6.0:
            rownum = rn
            colnum = default_vars.index(col) + 1 if col in default_vars else 0
        elif loc == "columns_columns":
            rownum, colnum = -1, default_vars.index(col) + 1
        elif loc == "columns_groups":
            sp = spanners.get(str(grp))
            vis = [default_vars.index(v) + 1 for v in (getattr(sp, "vars", None) or [])
                   if v in default_vars] if sp is not None else []
            if not vis:
                continue
            rownum = -(float(getattr(sp, "spanner_level", 0)) + 1)
            colnum = min(vis)
        stage = {"data": 1, "stub": 1, "row_groups": 2, "summary_cells": 3,
                 "columns_columns": 5, "columns_groups": 6}.get(loc, 4 if locnum == 6.0 else 0)
        placement = getattr(getattr(f, "placement", None), "name", None) or "auto"
        recs.append({"i": i, "loc": loc, "locnum": locnum, "rownum": rownum,
                     "colnum": colnum, "text": text, "col": col, "grp": grp, "rn": rn,
                     "stage": stage, "placement": placement})
    if not recs:
        return None

    def na_last(v):
        return (v is None, 0 if v is None else v)

    # gt's working order before it sorts (its numbering order under
    # "preserve_order"), then its reading order
    recs.sort(key=lambda r: (r["stage"], r["i"]))
    order_opt = _gt_option(gt, "footnotes_order", "marks_last")
    if order_opt != "preserve_order":
        recs = [r for _, r in sorted(
            enumerate(recs), key=lambda e: (e[1]["locnum"], na_last(e[1]["rownum"]),
                                            na_last(e[1]["colnum"]), e[0]))]
    placed = [r for r in recs if r["loc"] != "none"]
    texts = list(dict.fromkeys(r["text"] for r in placed))
    syms = _mark_symbols([texts.index(r["text"]) + 1 for r in placed],
                         _gt_option(gt, "footnotes_marks", "numbers"))
    for r, m in zip(placed, syms, strict=True):
        r["mark"] = m
    ref = _gt_option(gt, "footnotes_spec_ref", "^i")

    def joined(at, key):
        out: dict = {}
        for r in placed:
            if r["loc"] == at:
                out.setdefault(r[key], []).append(r["mark"])
        return {k: _mark_spec(",".join(sorted(v)), ref) for k, v in out.items()}

    def one(at):
        m = joined(at, "loc")
        return m.get(at)

    # the body: a cell's marks, by id, joined; before a right-aligned cell's
    # text (gt's "auto" placement), else after it
    cell: dict = {}
    for r in placed:
        if r["loc"] not in ("data", "stub") or r["rn"] is None:
            continue
        # a stub note: "" on the one stub column; with several, its column
        # -- one with no column on each, as R gets it from gt (R #1187)
        if r["loc"] == "data":
            keys = [(r["rn"], r["col"])]
        elif len(stub_vars) > 1:
            keys = [(r["rn"], v) for v in
                    ([r["col"]] if r["col"] in stub_vars else stub_vars)]
        else:
            keys = [(r["rn"], "")]
        for key in keys:
            cell.setdefault(key, {"ids": [], "placement": r["placement"]})["ids"].append(
                texts.index(r["text"]) + 1)
    body = {}
    for key, v in cell.items():
        ids = sorted(set(v["ids"]))
        m = ",".join(_mark_symbols(ids, _gt_option(gt, "footnotes_marks", "numbers")))
        side = v["placement"]
        if side not in ("left", "right"):
            var = key[1] if key[1] else bx.stub_var
            side = ("left" if bx.align.get(var) == "right" and var not in stub_vars
                    else "right")
        body[key] = (_mark_spec(m, ref), side)

    # the summary rows' cells: by (group, row, var) / (row, var), after the value
    summ: dict = {}
    for r in placed:
        if r["loc"] == "summary_cells" and r["col"] is not None:
            summ.setdefault((r["grp"], r["rn"], r["col"]), []).append(r["mark"])
        elif r["locnum"] == 6.0 and r["col"] is not None:
            summ.setdefault((None, r["rn"], r["col"]), []).append(r["mark"])
    summary = {k: _mark_spec(",".join(sorted(v)), ref) for k, v in summ.items()}

    none = [r for r in recs if r["loc"] == "none"]
    rows = (sorted(recs, key=lambda r: r["i"]) if order_opt == "preserve_order"
            else placed + none if order_opt == "marks_first" else none + placed)
    ftr = _gt_option(gt, "footnotes_spec_ftr", "^i")
    lines, seen = [], set()
    for r in rows:
        k = (r.get("mark"), r["text"])
        if k in seen:
            continue
        seen.add(k)
        lines.append(r["text"] if r.get("mark") is None
                     else f"{_mark_spec(r['mark'], ftr)} {r['text']}")
    return {"label": joined("columns_columns", "col"),
            "spanner": {str(k): v for k, v in joined("columns_groups", "grp").items()},
            "stubhead": one("stubhead"), "title": one("title"),
            "subtitle": one("subtitle"), "group": joined("row_groups", "grp"),
            "body": body, "summary": summary, "lines": lines}


# ============================================================================
#  Central mapping: GT -> rtftable kwargs
# ============================================================================


@dataclass
class GTResult:
    """The reshaped GT table plus the metadata channels rtfreporter can use."""

    column_names: list[str]
    rows: list[list[Any]]
    col_header: list[HeaderRow] | None
    col_spec: list[dict] | None
    cell_styles: list | None
    col_rel_width: list[float] | None
    column_widths_twips: list[int] | None
    titles: list[str] | None
    footnotes: list[str] | None


def gt_to_result(gt, read_meta=True, stub_indent: int = 2) -> GTResult:
    """Read a great_tables ``GT`` object into a :class:`GTResult`.

    Args:
        gt: A ``great_tables.GT`` object.
        read_meta: ``True`` / ``False`` / a list of :data:`GT_META_TOKENS`.
        stub_indent: No-break spaces prepended to each stub row that sits
            under a group label, per level (R: two).
    """
    if not is_gt(gt):
        # R .gt_to_rtftable_kwargs(): "`gt_obj` must be a gt_tbl."
        raise TypeError("`gt` must be a great_tables GT object.")
    tokens = resolve_meta_tokens(read_meta, GT_META_TOKENS, "gt")

    bx = _read_boxhead(gt)
    if not bx.default_vars and not bx.stub_var and not bx.stub_vars:
        raise ValueError("The gt table has no column to read: as_rtftable() needs at "
                         "least one visible column.")
    disp = _display_matrix(gt)
    n_data = max((len(v) for v in disp.values()), default=0)
    rows_meta, group_order = _stub_rows(gt)
    if not rows_meta:
        rows_meta = [(i, None, None, 0) for i in range(n_data)]

    # Several stub columns (``rowname_col=["g", "id"]``): each is a column of
    # its own, its values as in the data, the rows in data order -- as R
    # reads one (its slots path, R .gt_body_from_slots()), so with no row-group
    # headings.  great_tables keeps only the last stub column as the rowname.
    stub_vars = list(bx.stub_vars or [])
    multi_stub = len(stub_vars) > 1
    if multi_stub:
        group_order = []
        rows_meta = [(i, None, None, 0) for i in range(n_data)]

    has_groups = bool(group_order)
    # with row groups and no stub column, a group's heading and the indent of
    # its rows go in the first column (R .gt_interleave_groups())
    has_stub = bx.stub_var is not None
    stub_off = len(stub_vars) if multi_stub else (1 if has_stub else 0)

    default_vars = bx.default_vars
    stub_name = bx.stub_var or ("__group__" if has_groups else "__stub__")
    stub_names = list(stub_vars) if multi_stub else ([stub_name] if has_stub else [])
    # R names the stub column "rowname" (gt's ``::rowname::``), so a verb
    # addresses it by that name whatever the source column was called; a body
    # column literally called "rowname" becomes "rowname.1" (R make.unique()).
    if stub_names:
        stub_names[0] = "rowname"
    column_names = _make_unique(stub_names + list(default_vars))
    ncols = len(column_names)

    # gt's footnote marks, numbered as gt numbers them (R .gt_footnote_marks())
    fmarks = _gt_footnote_marks(gt, bx, rows_meta, group_order) \
        if "footnote_marks" in tokens else None
    # The marks in the body: by (data row, column var), "" for the one stub
    # column; several stub columns each by its var (R .gt_put_cell_marks(),
    # rtfreporter#1160)
    body_marks = fmarks["body"] if fmarks is not None else {}

    # ---- reshape the body: interleave group labels, indent stub rows --------
    out_rows: list[list[Any]] = []
    data_to_out: dict[int, int] = {}

    def _emit_data_row(data_idx, rowname, indent_levels):
        cells = []
        if multi_stub:
            for v in stub_vars:
                col = disp.get(v, [])
                cells.append(_put_mark(col[data_idx] if data_idx < len(col) else "",
                                       body_marks.get((data_idx, v))))
        elif has_stub:
            text = "" if rowname is None else str(rowname)
            text = _put_mark(text, body_marks.get((data_idx, "")))
            if indent_levels > 0:
                # no-break spaces, as R (and gtsummary, tfrmt) indent them
                text = "\u00a0" * (indent_levels * stub_indent) + text
            cells.append(text)
        for v in default_vars:
            col = disp.get(v, [])
            text = col[data_idx] if data_idx < len(col) else ""
            cells.append(_put_mark(text, body_marks.get((data_idx, v))))
        if not has_stub and not multi_stub and indent_levels > 0 and cells:
            cells[0] = "\u00a0" * (indent_levels * stub_indent) + str(cells[0])
        data_to_out[data_idx] = len(out_rows)
        out_rows.append(cells)

    if has_groups:
        by_group: dict[Any, list] = {}
        for (data_idx, gid, rowname, indent) in rows_meta:
            by_group.setdefault(gid, []).append((data_idx, rowname, indent))
        seen = set()
        for gid in list(group_order) + [g for g in by_group if g not in group_order]:
            if gid not in by_group or gid in seen:
                continue
            seen.add(gid)
            if gid is None or _is_na(gid) or gid == "":
                # a row of no group: no heading, not indented (R)
                for (data_idx, rowname, indent) in by_group[gid]:
                    _emit_data_row(data_idx, rowname, indent)
                continue
            label = _add_mark(_flatten_label(gid),
                              (fmarks or {}).get("group", {}).get(gid))
            # a group row's other cells are "" (R), not missing: `na` leaves them
            out_rows.append([label] + [""] * (stub_off + len(default_vars) - 1))
            summ = _group_summary_rows(gt, gid) if has_stub else []
            _put_summary_rows(out_rows, summ, "top", gid, default_vars, fmarks)
            for (data_idx, rowname, indent) in by_group[gid]:
                _emit_data_row(data_idx, rowname, 1 + indent)
            _put_summary_rows(out_rows, summ, "bottom", gid, default_vars, fmarks)
    else:
        for (data_idx, _gid, rowname, indent) in rows_meta:
            _emit_data_row(data_idx, rowname, indent)

    # ---- summary / grand-summary rows (best effort) -------------------------
    if not multi_stub:  # R's slots path reads the data only
        n_top = _append_summary_rows(gt, out_rows, default_vars, stub_off, has_stub, fmarks)
        if n_top:  # grand summary rows on top: the body rows move down
            data_to_out = {d: o + n_top for d, o in data_to_out.items()}

    # ---- column labels ------------------------------------------------------
    labels = list(column_names)
    if "col_header" in tokens:
        if has_stub:
            # the stubhead over the first stub column, or one label each when
            # it has one per stub column (R .gt_stubhead_labels())
            sh = _slot(gt, "_stubhead")
            if isinstance(sh, (list, tuple)) and len(sh) == stub_off and stub_off > 1:
                for k in range(stub_off):
                    labels[k] = _flatten_label(sh[k])
            else:
                labels[0] = _flatten_label(sh) or ""
                for k in range(1, stub_off):
                    labels[k] = ""
            labels[0] = _add_mark(labels[0], (fmarks or {}).get("stubhead"))
        for j, v in enumerate(default_vars):
            lab = _boxhead_label(gt, v)
            labels[stub_off + j] = _add_mark(lab if lab is not None else v,
                                             (fmarks or {}).get("label", {}).get(v))

    # ---- per-cell styles ----------------------------------------------------
    sty = _styles_by_location(gt) if "styles" in tokens else None

    # ---- header rows: spanners (multi-level) + labels -----------------------
    header_rows: list[HeaderRow] = []
    if "spanning" in tokens:
        header_rows.extend(
            _spanner_rows(gt, default_vars, stub_off, ncols, sty,
                          (fmarks or {}).get("spanner", {}))
        )

    # ---- col_spec: alignment + label text styling ---------------------------
    col_spec_map: dict[int, dict] = {}
    if "alignment" in tokens:
        for j in range(ncols):
            var = column_names[j] if not (has_stub and j == 0) else bx.stub_var
            if multi_stub and j < stub_off:
                var = stub_vars[j]
            a = bx.align.get(var) if var is not None else None
            if a not in ("left", "center", "right"):
                a = "left"
            col_spec_map.setdefault(j, {"col": j})["align"] = a

    label_row = _build_label_row(labels, sty, stub_off, default_vars, col_spec_map, ncols)
    header_rows.append(label_row)

    col_spec = [col_spec_map[j] for j in sorted(col_spec_map)] if col_spec_map else None
    col_header = header_rows if ("col_header" in tokens or "spanning" in tokens) else None

    # ---- body / stub cell styles -> cell_styles -----------------------------
    cell_styles = None
    if (sty is not None and sty["body"] and has_groups
            and any(g is None or _is_na(g) or g == "" for _d, g, _r, _i in rows_meta)):
        # some rows in no row group: R cannot map the rows (R
        # .gt_body_row_map()), so it skips the body styles -- as here
        warnings.warn("as_rtftables(): gt row-group layout not recognized; "
                      "body tab_style() styling was skipped.", stacklevel=2)
        sty = {**sty, "body": {}}
    if sty is not None and (sty["body"] or sty["stub"]):
        cell_styles = _build_cell_styles(
            sty, data_to_out, len(out_rows), ncols, default_vars, stub_off, has_stub
        )

    # ---- widths -------------------------------------------------------------
    col_rel_width = None
    column_widths_twips = None
    if "widths" in tokens:
        col_rel_width, column_widths_twips = _parse_widths(
            bx, column_names, has_stub and not multi_stub
        )

    # ---- titles / footnotes -------------------------------------------------
    titles = _extract_titles(gt, fmarks) if "titles" in tokens else None
    footnotes = _extract_footnotes(gt, fmarks) if "footnotes" in tokens else None

    return GTResult(
        column_names=column_names,
        rows=out_rows,
        col_header=col_header,
        col_spec=col_spec,
        cell_styles=cell_styles,
        col_rel_width=col_rel_width,
        column_widths_twips=column_widths_twips,
        titles=titles,
        footnotes=footnotes,
    )


def _boxhead_label(gt, var) -> str | None:
    boxhead = _slot(gt, "_boxhead") or []
    for col in boxhead:
        if getattr(col, "var", None) == var:
            return _flatten_label(getattr(col, "column_label", None))
    return None


def _make_unique(names: list[str]) -> list[str]:
    """R ``make.unique()``: a repeated name gets ``.1``, ``.2``, ... in order."""
    seen = set(names)
    out, count = [], {}
    for i, n in enumerate(names):
        if n in names[:i]:
            k = count.get(n, 0)
            while True:
                k += 1
                cand = f"{n}.{k}"
                if cand not in seen:
                    break
            count[n] = k
            seen.add(cand)
            out.append(cand)
        else:
            out.append(n)
    return out


def _spanner_rows(gt, default_vars, stub_off, ncols, sty, marks=None) -> list[HeaderRow]:
    spanners = _slot(gt, "_spanners") or []
    if not spanners:
        return []
    levels = sorted({int(getattr(s, "spanner_level", 0)) for s in spanners}, reverse=True)
    pos_of = {v: stub_off + i for i, v in enumerate(default_vars)}
    rows: list[HeaderRow] = []
    for lv in levels:
        cells: list[SpanCell] = []
        for sp in spanners:
            if int(getattr(sp, "spanner_level", 0)) != lv:
                continue
            svars = [v for v in (getattr(sp, "vars", None) or []) if v in pos_of]
            if not svars:
                continue
            idxs = sorted(pos_of[v] for v in svars)
            if any(idxs[k + 1] - idxs[k] != 1 for k in range(len(idxs) - 1)):
                continue  # non-contiguous under the visible columns; skip
            label = _flatten_label(getattr(sp, "spanner_label", "") or "")
            label = _add_mark(label, (marks or {}).get(str(getattr(sp, "spanner_id", ""))))
            # gt centres a spanner unless tab_style(cell_text(align=)) says
            # otherwise, so the cell is centred, not left to take its first
            # column's header alignment (R #1023).
            cell = SpanCell(start=idxs[0], end=idxs[-1], label=label, align="center")
            if sty is not None:
                s = sty["spanner"].get(str(getattr(sp, "spanner_id", "")))
                if s is not None:
                    cell = _apply_style_to_spancell(cell, s)
            cells.append(cell)
        if not cells:
            continue
        covered = set()
        for c in cells:
            covered.update(range(c.start, c.end + 1))
        # the columns no spanner covers: one empty cell per run of them, as
        # R's col_header fills a spanning row (two stub columns: one cell)
        j = 0
        while j < ncols:
            if j in covered:
                j += 1
                continue
            k = j
            while k + 1 < ncols and k + 1 not in covered:
                k += 1
            cells.append(SpanCell(start=j, end=k, label=""))
            j = k + 1
        cells.sort(key=lambda c: c.start)
        rows.append(HeaderRow(kind="spanning", spans=cells))
    return rows


def _apply_style_to_spancell(cell: SpanCell, s: _LocStyle) -> SpanCell:
    text = s.text or {}
    return replace(
        cell,
        align=text.get("align", cell.align),
        bold=bool(text.get("bold", cell.bold)),
        italic=bool(text.get("italic", cell.italic)),
        underline=bool(text.get("underline", cell.underline)),
        border=s.border if s.border is not None else cell.border,
    )


def _build_label_row(labels, sty, stub_off, default_vars, col_spec_map, ncols) -> HeaderRow:
    """Build the bottom label row.

    Text bold/italic/align ride on ``col_spec`` (``header_*``); a per-cell
    border or underline (which the labels renderer cannot express) promotes the
    whole row to single-column spanning cells, exactly as R's adapter does.
    """
    promote = False
    label_styles: dict[int, _LocStyle] = {}
    if sty is not None:
        pos_of = {v: stub_off + i for i, v in enumerate(default_vars)}
        for var, s in sty["label"].items():
            j = pos_of.get(var)
            if j is None:
                continue
            label_styles[j] = s
            text = s.text or {}
            spec = col_spec_map.setdefault(j, {"col": j})
            if text.get("bold"):
                spec["header_bold"] = True
            if text.get("italic"):
                spec["header_italic"] = True
            if text.get("align"):
                spec["header_align"] = text["align"]
            if s.border is not None or text.get("underline"):
                promote = True

    if not promote:
        return HeaderRow(kind="labels", labels=list(labels))

    spans: list[SpanCell] = []
    for j in range(ncols):
        s = label_styles.get(j)
        text = (s.text if s else None) or {}
        spec = col_spec_map.get(j, {})
        spans.append(
            SpanCell(
                start=j,
                end=j,
                label=labels[j] if j < len(labels) else "",
                align=spec.get("header_align"),
                bold=bool(spec.get("header_bold", False)),
                italic=bool(spec.get("header_italic", False)),
                underline=bool(text.get("underline", False)),
                border=s.border if s else None,
                # a labels row promoted to cells (R): the verbs that address
                # the labels row by column reach it (R #1041)
                promoted=True,
            )
        )
    return HeaderRow(kind="spanning", spans=spans)


def _build_cell_styles(sty, data_to_out, n_out, ncols, default_vars, stub_off, has_stub):
    pos_of = {v: stub_off + i for i, v in enumerate(default_vars)}
    rows: list[dict | None] = [None] * n_out

    def _entry(out_idx):
        e = rows[out_idx]
        if e is None:
            e = {}
            rows[out_idx] = e
        return e

    def _set(entry, key, j, value):
        seq = entry.get(key)
        if seq is None:
            seq = [None] * ncols
            entry[key] = seq
        seq[j] = value

    def _apply(out_idx, j, s: _LocStyle):
        entry = _entry(out_idx)
        text = s.text or {}
        if text.get("bold"):
            _set(entry, "bold", j, True)
        if text.get("italic"):
            _set(entry, "italic", j, True)
        if text.get("underline"):
            _set(entry, "underline", j, True)
        if text.get("align"):
            _set(entry, "align", j, text["align"])
        if text.get("color"):
            _set(entry, "color", j, text["color"])
        if s.border is not None:
            seq = entry.get("border")
            if seq is None:
                seq = [None] * ncols
                entry["border"] = seq
            seq[j] = s.border if seq[j] is None else merge_border(seq[j], s.border)

    for (var, rownum), s in sty["body"].items():
        j = pos_of.get(var)
        out_idx = data_to_out.get(rownum)
        if j is None or out_idx is None:
            continue
        _apply(out_idx, j, s)

    if has_stub:
        for rownum, s in sty["stub"].items():
            out_idx = data_to_out.get(rownum)
            if out_idx is None:
                continue
            _apply(out_idx, 0, s)

    if not any(r is not None for r in rows):
        return None
    return rows


def _parse_widths(bx: _Boxh, column_names, has_stub):
    """Parse boxhead widths to ``col_rel_width`` (pct) or ``column_widths_twips`` (px).

    Only applied when *every* output column carries a width of the same kind,
    matching the R adapter (a partial width map is dropped rather than guessed).
    """
    def var_for(j):
        if has_stub and j == 0:
            return bx.stub_var
        return column_names[j]

    kinds = []
    px_vals = []
    pct_vals = []
    for j in range(len(column_names)):
        w = bx.width.get(var_for(j))
        parsed = _parse_one_width(w)
        kinds.append(parsed[0])
        px_vals.append(parsed[1])
        pct_vals.append(parsed[1])
    if kinds and all(k == "px" for k in kinds):
        return None, [max(1, int(round(v * 15))) for v in px_vals]
    if kinds and all(k == "pct" for k in kinds):
        return [float(v) for v in pct_vals], None
    return None, None


def _parse_one_width(w):
    if w is None:
        return ("missing", 0.0)
    s = str(w).strip().lower()
    m = re.match(r"^([0-9.]+)\s*px$", s)
    if m:
        return ("px", float(m.group(1)))
    m = re.match(r"^([0-9.]+)\s*%$", s)
    if m:
        return ("pct", float(m.group(1)))
    return ("unknown", 0.0)


def _extract_titles(gt, fmarks=None) -> list[str] | None:
    heading = _slot(gt, "_heading")
    if heading is None:
        return None
    lines = []
    for field in ("title", "subtitle", "preheader"):
        v = _flatten_label(getattr(heading, field, None))
        if v:
            lines.append(_add_mark(v, (fmarks or {}).get(field)))
    return lines or None


def _extract_footnotes(gt, fmarks=None) -> list[str] | None:
    out: list[str] = []
    # with the marks, each line starts with its mark, in gt's order
    for fn in ([] if fmarks is not None else _slot(gt, "_footnotes") or []):
        texts = getattr(fn, "footnotes", None)
        if not texts:
            continue
        for t in texts if isinstance(texts, (list, tuple)) else [texts]:
            v = _flatten_label(t)
            if v:
                out.append(v)
    if fmarks is not None:
        out.extend(fmarks["lines"])
    for note in _slot(gt, "_source_notes") or []:
        v = _flatten_label(note)
        if v:
            out.append(v)
    return out or None


def _group_summary_rows(gt, gid) -> list:
    """A row group's ``summary_rows()`` entries (great_tables' SummaryRowInfo)."""
    try:
        return list(getattr(_slot(gt, "_summary_rows"), "_d", {}).get(gid, []) or [])
    except Exception:  # pragma: no cover - defensive
        return []


def _put_summary_rows(out_rows, entries, side, gid, default_vars, fmarks):
    """A group's summary rows on ``side`` ("top" / "bottom") of its rows, as gt
    prints them: the label indented under the heading, a cell's footnote mark
    after its value (R .gt_summary_rows())."""
    marks = (fmarks or {}).get("summary", {})
    for k, info in enumerate(e for e in entries if getattr(e, "side", "bottom") == side):
        values = getattr(info, "values", None) or {}
        label = _flatten_label(getattr(info, "label", "") or "")
        cells = ["\u00a0\u00a0" + label]
        for v in default_vars:
            cells.append(_add_mark(_to_text(values.get(v)) if v in values else "",
                                   marks.get((gid, k, v))))
        out_rows.append(cells)


def _append_summary_rows(gt, out_rows, default_vars, stub_off, has_stub, fmarks=None):
    """Add the grand-summary rows to the body where gt prints them: at the end,
    or at the top with ``side="top"`` (R .gt_insert_summary_rows()).  Returns
    the number of rows put at the top.

    great_tables exposes the grand summary as ``SummaryRowInfo`` entries with
    a ``values`` dict; each is a labelled full-width stub row.
    """
    grand = _slot(gt, "_summary_rows_grand")
    if not grand:
        return 0
    try:
        entries = list(getattr(grand, "_d", {}).get("grand", []))
    except Exception:  # pragma: no cover - defensive
        return 0
    top = []
    marks = (fmarks or {}).get("summary", {})
    for k, info in enumerate(entries):
        values = getattr(info, "values", None) or {}
        label = _flatten_label(getattr(info, "label", "") or "")
        cells = []
        if has_stub:
            cells.append(label)
        for v in default_vars:
            cells.append(_add_mark(_to_text(values.get(v)) if v in values else "",
                                   marks.get((None, k, v))))
        (top if getattr(info, "side", "bottom") == "top" else out_rows).append(cells)
    out_rows[:0] = top
    return len(top)

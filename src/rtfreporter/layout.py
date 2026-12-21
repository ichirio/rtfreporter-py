"""A document's blocks as printed pages (R ``rtf_layout()``).

Ported from ``R/layout.R``.  Nothing is measured: a block begins a page when it
says so (``page_break=True``, the default), when it is the document's first, or
when it is a later page of its table (``rtf_tables()`` made those break); a
block with ``page_break=False`` goes on the page before it, under what is
there.  What does not fit, the reader (Word, LibreOffice) carries on to the
next page: fitting a page is the program's to arrange, and ``print()`` of the
layout shows the rows and figure sizes it has to go by.

A block is one content with its placement, the dict ``rtf_tables()`` and
``rtf_figures()`` add to the document: ``content``, ``title``, ``footnote``,
``name``, ``page_break``, ``space_before``, ``cont_title``, ``group``,
``page_in_group`` and ``section`` (``{"label", "align"}`` where an
``auto_section`` heading opens a section, else ``None``).
"""

from __future__ import annotations

import warnings

from ._run_tokens import _as_page_values, _merge_page_values
from .figure import Figure
from .table import RtfTable


def _content_page_values(ct):
    """A content's page values: those of a table's pagination metadata (where
    ``as_rtftables()`` put them); none for anything else (R
    ``.content_page_values()``)."""
    return _as_page_values(ct.page_values) if isinstance(ct, RtfTable) else None


def _segment_values(seg):
    """A segment's values: those ``rtf_layout()`` gave it, else its content's
    (R ``.segment_values()``)."""
    return _as_page_values(seg.get("values")) or _content_page_values(seg.get("content"))


def _page_values_of(segments, used=(), page=None):
    """A page's values, from its segments: each column that of the first
    segment with a value for it.  ``used``: the columns a band names; a later
    segment with another value for one of them is said (``page``: its number).
    (R ``.page_values_of()``.)"""
    out = None
    for s in segments:
        v = _segment_values(s)
        if not v:
            continue
        for nm in v:
            if out and nm in out and nm in used and v[nm] != out[nm]:
                warnings.warn(
                    f"Page {page}: {{{nm}}} is '{out[nm]}' in its header / footer -- "
                    f"the first table on the page with a value for it; a later "
                    f"table there has '{v[nm]}'.", UserWarning, stacklevel=2)
        out = _merge_page_values(out, v)
    return out


def _title_add_row(block, row):
    """A title block with one row more at its end (R ``.title_add_row()``)."""
    if block is None:
        rows = []
    elif isinstance(block, (str, dict)):
        rows = [block]
    else:
        rows = list(block)
    return rows + [row]


def _text_rows(x) -> int:
    """How many rows a title or footnote block has."""
    if x is None:
        return 0
    return 1 if isinstance(x, (str, dict)) else len(x)


def _segment_block_style(style, border):
    """The style a segment's title or footnote block is drawn with: the
    document's, with the content's own block border over its border (R
    ``.segment_block_style()``)."""
    if border is None:
        return style
    return {**(style or {}), "border": border}


def _layout(blocks, explicit_pages=(), warn: bool = True) -> dict:
    """The pages of ``blocks`` (R ``.rtf_layout()``).

    ``explicit_pages``: the pages ``rtf_section(page=n)`` names.  ``warn=False``:
    ``print()`` shows the layout without saying again what the rendering will
    say.  Returns ``{"pages": [...], "n_blocks": n}``.
    """
    pages: list[dict] = []
    for i, b in enumerate(blocks, start=1):
        pig = b.get("page_in_group", 1)
        # a table's later page begins a page (rtf_tables() made it break, too)
        flow = (not b.get("page_break", True)) and pig <= 1 and len(pages) > 0
        # cont_title: under the title of a table's later pages, wherever its
        # pages come from (first_rows, or the table's own pagination)
        title = b.get("title")
        if b.get("cont_title") is not None and pig > 1:
            title = _title_add_row(title, {"text": b["cont_title"], "align": "left"})
        seg = {
            "block": i,
            "name": b.get("name") or None,
            "content": b.get("content"),
            "title": title,
            "footnote": b.get("footnote"),
            "space_before": b.get("space_before") or 0,
            "group": b.get("group", i),
            "page_in_group": pig,
            "section": b.get("section"),
            "values": _content_page_values(b.get("content")),
        }
        # the content's own title / footnote block border, when it has one
        for key in ("title_border", "footnote_border"):
            if b.get(key) is not None:
                seg[key] = b[key]
        if flow:
            pages[-1]["segments"].append(seg)
        else:
            pages.append({"number": len(pages) + 1, "section": None,
                          "section_start": False, "section_label": None,
                          "auto_section": None, "segments": [seg]})
    # A page's auto_section heading: that of the first block on it that has
    # one (rtf_tables(auto_section = True)).  RTF begins a section only at a
    # page, so a page has one heading: a later block's different heading is
    # said and not used, and no page break is added for it.  A page whose
    # blocks have none stays in the section open before it.
    for k, page in enumerate(pages, start=1):
        # the page's values by column, for a {<column>} token in its header or
        # footer: each column that of the first block on it with a value for it
        page["values"] = _page_values_of(page["segments"])
        secs = [s["section"] for s in page["segments"] if s["section"] is not None]
        if not secs:
            continue
        first = secs[0]
        page["auto_section"] = {"label": first["label"], "label_align": first["align"]}
        other = [lab for lab in dict.fromkeys(s["label"] for s in secs)
                 if lab != first["label"]]
        if warn and other:
            others = "', '".join(other)
            warnings.warn(
                f"rtf_layout(): page {k} holds the auto_section headings "
                f"'{first['label']}' and '{others}'; a page has one: "
                f"'{first['label']}' is its heading (auto_title names a table on "
                "its title).",
                UserWarning, stacklevel=2)
    # The sections the pages are in: one begins on page 1, on a page
    # rtf_section(page = n) names, and on a page an auto_section heading opens
    # -- an explicit section on that page wins over it (R #548).
    explicit = set(explicit_pages)
    sec = 0
    for k, page in enumerate(pages, start=1):
        auto = page["auto_section"]
        starts = k == 1 or k in explicit or auto is not None
        if starts:
            sec += 1
        page["section"] = sec
        page["section_start"] = starts
        page["section_label"] = auto["label"] if auto is not None and k not in explicit else None
    return {"pages": pages, "n_blocks": len(blocks)}


def _paper_desc(doc) -> str:
    """``"letter landscape, 9 pt"``: the page and the document's font size."""
    from .rtf_style import doc_defaults

    pg = doc.page
    if pg.width_in is not None or pg.height_in is not None:
        w = "?" if pg.width_in is None else f"{pg.width_in:g}"
        h = "?" if pg.height_in is None else f"{pg.height_in:g}"
        size = f"{w} x {h} in"
    else:
        size = f"{pg.paper_size or 'letter'} {pg.orientation or 'landscape'}"
    hp = doc_defaults(doc.style).font_size_half_points
    return f"{size}, {hp / 2:g} pt"


def _content_desc(ct) -> str:
    """What a content is, in a few words: its kind and its rows or size."""
    if isinstance(ct, RtfTable):
        n = ct.nrows
        return f"rtftable {n} row{'' if n == 1 else 's'}"
    if isinstance(ct, Figure):
        d = ct.display_twips()
        return f"rtfplot {d['w'] / 1440:.1f} x {d['h'] / 1440:.1f} in"
    return type(ct).__name__


class RtfPages:
    """A document's contents as printed pages (R ``rtf_pages``).

    Attributes:
        pages: One dict per printed page, with ``number`` (the page number, as
            ``rtf_section(page=)`` counts it), ``section`` (the section the page
            is in, counted from 1), ``section_start`` (``True`` where a section
            begins: page 1, a page ``rtf_section`` starts one on, or a page an
            ``auto_section`` heading opens), ``section_label`` (that heading, or
            ``None``) and ``segments``: the blocks on the page, top to bottom,
            each a dict with ``block`` (its position in the document), ``name``,
            ``content`` (an ``RtfTable`` or ``Figure``), ``title`` (with
            ``cont_title``'s line on a table's later pages), ``footnote``,
            ``space_before``, ``group`` and ``page_in_group`` (which table, and
            which page of it), ``title_border`` / ``footnote_border`` (the
            content's own title / footnote block border, present only when it
            has one) and ``section`` (the ``auto_section`` heading the
            block opens, or ``None``) and ``values`` (the columns its table
            was cut on and this page's value of each, a dict, or ``None``: the
            ``{<column>}`` tokens of a title, footnote, header or footer are
            filled from it); and the page's own ``values``: each column that
            of the first block on the page with a value for it.
        n_blocks: The number of blocks.
        paper: The page size and font size, for printing.
    """

    def __init__(self, pages: list[dict], n_blocks: int, paper: str,
                 label: str = "rtf_pages") -> None:
        self.pages = pages
        self.n_blocks = n_blocks
        self.paper = paper
        #: What the first line of the printout calls it (``"rtf_document"`` for
        #: the print of a document).
        self.label = label

    def _group_pages(self) -> dict:
        out: dict = {}
        for p in self.pages:
            for s in p["segments"]:
                out[s["group"]] = out.get(s["group"], 0) + 1
        return out

    def _lines(self) -> list[str]:
        """One line per block, its page's number on the page's first."""
        group_pages = self._group_pages()
        rows: list[list[str]] = []
        for p in self.pages:
            for si, s in enumerate(p["segments"]):
                first = si == 0
                sec = ""
                if first and p["section_start"]:
                    sec = (f"[sec {p['section']}]" if p["section_label"] is None
                           else f"[sec {p['section']} \"{p['section_label']}\"]")
                what = _content_desc(s["content"])
                grp = group_pages.get(s["group"])
                if grp is not None and grp > 1:
                    what = f"{what} ({s['page_in_group']}/{grp})"
                extra = []
                if _text_rows(s["title"]):
                    extra.append(f"title {_text_rows(s['title'])}")
                if _text_rows(s["footnote"]):
                    extra.append(f"foot {_text_rows(s['footnote'])}")
                if not first and s["space_before"] > 0:
                    extra.append(f"space {s['space_before']}")
                rows.append([f"page {p['number']}" if first else "+", sec,
                             s["name"] or "", what, "  ".join(extra)])
        if not rows:
            return []
        # a block on the page before it: "+" under the end of "page n"
        w = max(len(r[0]) for r in rows)
        for r in rows:
            r[0] = r[0].rjust(w) if r[0] == "+" else r[0].ljust(w)
        for j in (1, 2, 3):
            w = max(len(r[j]) for r in rows)
            for r in rows:
                r[j] = r[j].ljust(w)
        # (an empty column takes no room: two spaces apart, never four)
        keep = [j for j in range(5) if any(r[j] for r in rows)]
        return [(" " + "  ".join(r[j] for j in keep)).rstrip(" ") for r in rows]

    def __repr__(self) -> str:
        n_pages = len(self.pages)
        if not n_pages:
            return f"{self.label}: no contents yet ({self.paper})"
        head = (f"{self.label}: {self.n_blocks} block{'' if self.n_blocks == 1 else 's'} "
                f"on {n_pages} page{'' if n_pages == 1 else 's'} ({self.paper})")
        return "\n".join([head, *self._lines()])

    __str__ = __repr__


def rtf_layout(doc) -> RtfPages:
    """Lay a document's contents out as printed pages (mirrors R ``rtf_layout()``).

    Shows how the contents added by :func:`~rtfreporter.rtf_tables` and
    :func:`~rtfreporter.rtf_figures` fall on the pages
    :func:`~rtfreporter.generate_rtfreport` writes.  Each content is a block; a
    block begins a page unless it was added with ``page_break=False``, in which
    case it goes on the page before it, under what is there.  A table's own
    later pages (those of :func:`~rtfreporter.as_rtftables`) always begin a
    page, and so does the document's first content.

    A page has one ``auto_section`` heading (see :func:`~rtfreporter.rtf_tables`):
    that of the first block on it that has one.  A later block on the same page
    with a different heading gets a warning, and its heading is not used; no
    page break is added for it.  A page whose blocks have none stays in the
    section before it.  An ``rtf_section(page=n)`` on the page wins over its
    heading.

    Nothing is measured: the pages are decided by ``page_break`` and by the
    tables' own pagination (``max_rows``, ``split``, ``first_rows``) alone.  A
    page holding more than fits is carried on by the reader (Word,
    LibreOffice), and the page numbers written into the file are then off by
    those pages.  Fitting a page is the program's to arrange; ``print()`` of
    the result shows the rows of each table and the size of each figure to
    arrange it by.

    Args:
        doc: An :class:`~rtfreporter.RtfDocument` (from
            :func:`~rtfreporter.rtf_document`).

    Returns:
        An :class:`RtfPages`: ``pages`` (one dict per printed page, see
        :class:`RtfPages`), ``n_blocks`` and ``paper``.  ``print()`` shows one
        line per block.
    """
    from .document import RtfDocument

    if not isinstance(doc, RtfDocument):
        raise TypeError("`doc` must be an rtf_document object")
    explicit = {sec["from_page"] for sec in doc._sections if sec.get("explicit")}
    lay = _layout(doc._pages, explicit)
    return RtfPages(lay["pages"], lay["n_blocks"], _paper_desc(doc))

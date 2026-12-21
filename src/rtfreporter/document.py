"""The :class:`RtfDocument` builder and the RTF render driver.

Provides R's functions (``rtf_document()``, ``rtf_tables()``,
``generate_rtfreport()``, ...) and the same names as methods, which chain as
R's pipe does (``rtf_document().rtf_tables(t).generate_rtfreport(path)``).

Ported from ``R/pipe-composition.R`` (the pipe API) and the driver at the tail
of ``R/generate_rtfreport.R``.
"""

from __future__ import annotations

import copy
import inspect
import numbers
import os
import re
from dataclasses import dataclass, replace
from typing import Literal

from . import _commands as C
from . import render as R
from ._escape import hf_column_tokens, resolve_markup
from ._fonts import FONT_LANGS as _FONT_LANGS
from ._rtext import as_list, is_vector
from ._run_tokens import page_values_context
from .element_style import element_style, resolve_block_width
from .figure import Figure, rtfplot
from .footnote_band import footnote_hf, footnote_rows
from .header_footer import HeaderFooter, normalize_hf
from .layout import _layout, _page_values_of, _segment_block_style, _segment_values
from .page import Page, rtf_page
from .rtf_style import (
    DocDefaults,
    RtfStyle,
    apply_style,
    check_style_arg,
    doc_defaults,
    merge_style,
)
from .table import RtfTable, rtftable

#: "Argument not given", where ``None`` is itself a value (a section that
#: switches the watermark off).
_NOT_GIVEN = object()


def _font_names(font_table) -> list | None:
    """A font table -- a list of fonts, each a family name, a dict of them per
    script slot, or a ``{"name": ...}`` dict as R writes it -- as a list of
    fonts, first = the document default (R ``.font_specs()``)."""
    from ._fonts import FONT_SLOTS, check_font

    if font_table is None:
        return None
    if isinstance(font_table, str):
        font_table = [font_table]
    if not font_table:
        raise ValueError(
            "`font_table` must be a non-empty list of fonts, each a list with a `name`: "
            "a family name, or a named vector of them per script slot, e.g. "
            '[{"name": "Arial"}].')
    names = []
    for f in font_table:
        if isinstance(f, dict) and "name" in f and not set(f) & set(FONT_SLOTS):
            f = f.get("name")
        if not isinstance(f, (str, dict)):
            raise ValueError("`font_table` must be a list of font family names.")
        if f == "":
            continue
        names.append(check_font(f, "font_table"))
    return names or None


#: The slots ``font_lang`` tags (R ``.FONT_SLOTS`` without ``hansi``, which
#: takes the ``latin`` language).
_FONT_LANG_SLOTS = ("latin", "east_asian", "complex")


def _check_color_table(x) -> list[str] | None:
    """``color_table``: "#RRGGBB" colours, a single one as a string (R
    ``.check_color_table()``)."""
    if x is None:
        return None
    if isinstance(x, str):
        x = [x]
    elif is_vector(x):
        x = as_list(x)
    if (not isinstance(x, list)
            or not all(isinstance(c, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", c) for c in x)):
        raise ValueError("`color_table` must be a character vector of 6-digit hex colours "
                         'such as "#1F4E79".')
    return list(x) or None


def _check_font_lang(x, arg: str = "font_lang") -> dict[str, str] | None:
    """``font_lang``: a language per font slot, ``{"east_asian": "ja"}`` (R
    ``.check_font_lang()``; a dict for R's named vector).  Returned in slot
    order."""
    if x is None:
        return None
    if (not isinstance(x, dict) or not x
            or not all(isinstance(k, str) and k for k in x)
            or not all(isinstance(v, str) for v in x.values())):
        raise ValueError(f"`{arg}` must be a dict of languages per font slot, "
                         'e.g. {"east_asian": "ja"}.')
    if set(x) - set(_FONT_LANG_SLOTS):
        raise ValueError(f"`{arg}`: names must be distinct slots among "
                         + ", ".join(_FONT_LANG_SLOTS) + ".")
    bad = [v for v in x.values() if v not in _FONT_LANGS]
    if bad:
        raise ValueError(f"`{arg}`: unknown language(s) "
                         + ", ".join(f'"{v}"' for v in dict.fromkeys(bad))
                         + "; use " + ", ".join(_FONT_LANGS) + ".")
    return {s: x[s] for s in _FONT_LANG_SLOTS if s in x}


def _collect_fonts(report) -> list:
    """Every font an element asks for, in R's order (``.collect_report_fonts()``):
    the title and footnote blocks', each page's first content's, the
    sections' bands', then a page's later contents' (``page_break=False``)."""
    def tf(ct):
        return ct.font if isinstance(ct, RtfTable) else None

    wanted = [report.title_style.get("font"), report.footnote_style.get("font")]
    for page in report.pages:
        segs = page["segments"]
        if segs:
            wanted.append(tf(segs[0].get("content")))
    for sec in report.sections:
        for band in (sec.get("header"), sec.get("footer")):
            wanted.append(getattr(band, "font", None))
    for page in report.pages:
        for seg in page["segments"][1:]:
            wanted.append(tf(seg.get("content")))
    return [f for f in wanted if f]


@dataclass
class _Report:
    """Flat model consumed by the render driver."""

    page: Page
    doc_defaults: DocDefaults
    color_table: list[str] | None
    sections: list[dict]
    pages: list[dict]
    title_style: dict
    footnote_style: dict
    watermark: object = None
    font_table: list | None = None
    font_lang: dict | None = None


class RtfDocument:
    """A composable RTF document of sections and content pages.

    Each *page* holds exactly one content item (a table or figure) plus an
    optional title and footnote.  Each *section* carries a running header and
    footer that apply from a given page onward.

    Example:
        >>> from rtfreporter import rtf_document, rtf_header, rtf_footer
        >>> doc = (
        ...     rtf_document()
        ...     .rtf_section(
        ...         header=rtf_header([{"l": "Protocol XYZ", "r": "Page {AUTO_PAGE}"}]),
        ...         footer=rtf_footer([{"c": "CONFIDENTIAL"}]),
        ...     )
        ...     .rtf_tables({"Subject": ["001"], "Age": [34]},
        ...                 titles=[["Demographics"]])
        ... )
        >>> rtf = doc.generate_rtfreport()
    """

    def __init__(
        self,
        page: Page | None = None,
        style: RtfStyle | None = None,
        color_table: list[str] | None = None,
        program: str | None = None,
        watermark=None,
        font_table=None,
        tokens=None,
        program_fallback: str | None = None,
        font_lang=None,
        file: str | None = None,
    ) -> None:
        from ._run_tokens import _check_program, _check_user_tokens
        from .watermark import normalize_watermark

        if isinstance(file, os.PathLike):
            file = os.fspath(file)
        if file is not None and (not isinstance(file, str) or not file):
            raise ValueError("`file` must be a single string: the RTF file's path.")

        # no page: the page options, read here, when the document is made (R);
        # a dict: rtf_page() of its settings, as R's named list
        if page is None:
            page = rtf_page()
        self.page = _as_page(page)
        #: The program ``{PROGRAM}`` names (R ``rtf_document(program=)``).
        if program is not None and (not isinstance(program, str) or not program):
            raise ValueError("`program` must be a single string: the program's path.")
        self.program = program
        #: The program named when none is said or found (R #566).
        self.program_fallback = _check_program(program_fallback, "program_fallback")
        #: Tokens of one's own, ``{"STUDY": "ABC-123"}`` (R #564).
        _check_user_tokens(tokens)
        self.tokens = dict(tokens) if tokens else None
        #: The watermark on every page (R ``rtf_document(watermark=)``).
        self.watermark = normalize_watermark(watermark)
        #: The declared fonts, first = the document default (R ``font_table``);
        #: ``None`` declares the ``font`` option's family alone, read here,
        #: when the document is made, as R reads it.
        self.font_table = _font_names(font_table)
        if self.font_table is None:
            # the font option is the default then: checked as R checks it
            from ._fonts import check_font
            from .config import _opt

            check_font(_opt("font"), "rtfreporter_options(font)")
            self.font_table = _font_names([_opt("font")])
        #: A language per font slot, ``{"east_asian": "ja"}`` (R ``font_lang``);
        #: ``None`` takes the ``font_lang`` option, read here (as R reads it)
        #: and again at render while it is still ``None``.
        from .config import _opt

        self.font_lang = _check_font_lang(font_lang if font_lang is not None
                                          else _opt("font_lang"))
        #: The RTF file :func:`generate_rtfreport` writes when it is given no
        #: ``file_path`` (R ``rtf_document(file=)``).
        self.file = file
        #: The document's :func:`~rtfreporter.rtf_style`, or ``None``.
        self.style = check_style_arg(style, "rtf_document")
        self.color_table = _check_color_table(color_table)
        self._sections: list[dict] = []
        self._pages: list[dict] = []
        #: Block-level style for the title / footnote blocks (R #292 / #296):
        #: ``font_size_half_points``, ``row_height_twips``, ``markup``,
        #: ``align`` and (footnote only) ``border``.
        self.title_style: dict = {}
        self.footnote_style: dict = {}

    def __repr__(self) -> str:
        """The document's layout as ``rtf_layout()`` makes it: the number of
        contents (blocks) and printed pages, the page and font size, and one
        line per content (R ``print.rtf_document()``)."""
        from .layout import RtfPages, _paper_desc

        explicit = {sec["from_page"] for sec in self._sections if sec.get("explicit")}
        lay = _layout(self._pages, explicit, warn=False)
        return repr(RtfPages(lay["pages"], lay["n_blocks"], _paper_desc(self),
                             label="rtf_document"))

    __str__ = __repr__

    def plot(self, max_pages: int = 12):
        """Page thumbnails: the bands, title, content and footnote of each
        page (R ``plot.rtf_document()``).  Needs matplotlib; returns the
        matplotlib Figure."""
        from ._print import plot_document

        return plot_document(self, max_pages=max_pages)

    # -- copy-on-modify ------------------------------------------------------

    def _copy(self) -> RtfDocument:
        """Return an independent copy, as R's copy-on-modify semantics require.

        Every builder below works on a copy, so the document handed in is never
        changed.  This matters when a base document (shared page setup, colour
        table, fonts) is reused to start several reports: in R that is safe, and
        it must be safe here too.
        """
        new = RtfDocument.__new__(RtfDocument)
        new.page = self.page
        new.style = self.style
        new.color_table = list(self.color_table) if self.color_table else None
        new.program = self.program
        new.program_fallback = self.program_fallback
        new.tokens = dict(self.tokens) if self.tokens else None
        new.watermark = self.watermark
        new.font_table = list(self.font_table) if self.font_table else None
        new.font_lang = dict(self.font_lang) if self.font_lang else None
        new.file = self.file
        new._sections = [dict(section) for section in self._sections]
        new._pages = [dict(page) for page in self._pages]
        new.title_style = dict(self.title_style)
        new.footnote_style = dict(self.footnote_style)
        return new

    # -- section / content builders -----------------------------------------

    def _add_section(
        self,
        header: HeaderFooter | None = None,
        footer: HeaderFooter | None = None,
        from_page: int | None = None,
        watermark=_NOT_GIVEN,
    ) -> RtfDocument:
        """Start a new section with a running ``header`` / ``footer``.

        Returns a **new** document; the receiver is left unchanged.

        Args:
            header, footer: Bands built with :func:`~rtfreporter.rtf_header` /
                :func:`~rtfreporter.rtf_footer`.  ``None`` inherits the previous
                section's band.
            from_page: 1-based first page of the section.  ``None`` uses the
                next page to be added.
        """
        # a band is an rtf_header() / rtf_footer(), its rows (a list, a dict
        # or the text) or None (R .check_secinfo())
        for k, v in (("header", header), ("footer", footer)):
            if v is not None and not isinstance(v, (HeaderFooter, list, tuple, dict, str)):
                raise TypeError(f"`{k}` must be an rtf_{k}() or None, not a "
                                f"{type(v).__name__}.")
        new = self._copy()
        # a section given its page is explicit: it wins that page over an
        # auto section (R #548); one with no page is the running header the
        # auto sections build on (R's ``rtf_section(page = NULL)``)
        explicit = from_page is not None
        if from_page is None:
            from_page = len(new._pages) + 1
        section = {"header": header, "footer": footer, "from_page": int(from_page),
                   "explicit": explicit}
        if watermark is not _NOT_GIVEN:
            from .watermark import normalize_watermark

            section["watermark"] = normalize_watermark(watermark)
        new._sections.append(section)
        return new

    def _block(self, content, title, footnote) -> dict:
        """One content that begins a page, a table of its own (R ``.rtf_block()``)."""
        first = max((b.get("group", 0) for b in self._pages), default=0)
        return {"title": title, "content": content, "footnote": footnote,
                "name": getattr(content, "name", None) or None, "group": first + 1,
                "page_in_group": 1, "page_break": True, "space_before": 0,
                "cont_title": None, "section": None}

    def _set_titles(self, titles) -> RtfDocument:
        """Set the title of each existing page from a parallel list."""
        new = self._copy()
        for i, t in enumerate(titles):
            if i < len(new._pages):
                new._pages[i]["title"] = t
                # the titles given are the whole titles: rtf_tables(cont_title=)'s
                # line, which the layout adds, goes with the ones they replace
                new._pages[i]["cont_title"] = None
        return new

    def _set_footnotes(self, footnotes) -> RtfDocument:
        """Set the footnote of each existing page from a parallel list."""
        new = self._copy()
        for i, f in enumerate(footnotes):
            if i < len(new._pages):
                new._pages[i]["footnote"] = f
        return new

    # -- output --------------------------------------------------------------

    def _to_rtf(self, program: str | None = None,
                program_fallback: str | None = None) -> str:
        """Render the whole document to an RTF string (what
        ``generate_rtfreport(doc)`` with no file returns).

        Args:
            program: The program the run tokens (``{PROGRAM}`` ...) name;
                ``None`` uses the document's, then the ``program`` option, then
                finds it (see :func:`generate_rtfreport`).
            program_fallback: Overrides the document's ``program_fallback``.
        """
        from ._run_tokens import run_context

        with run_context(
            program if program is not None else self.program,
            program_fallback if program_fallback is not None else self.program_fallback,
            self.tokens,
        ):
            return _generate(self._report())

    def _write(self, path: str, overwrite: bool = True, program: str | None = None,
               program_fallback: str | None = None) -> str:
        """Render and write the document to ``path``.

        Args:
            path: Destination ``.rtf`` file path.
            overwrite: When ``False``, raises if the file already exists.
            program, program_fallback: As in :meth:`_to_rtf`.

        Returns:
            The path written.
        """
        import os

        if os.path.exists(path) and not overwrite:
            raise FileExistsError("`file_path` already exists and `overwrite = False`.")
        rtf = self._to_rtf(program=program, program_fallback=program_fallback)
        with open(path, "w", encoding="ascii", newline="\n") as fh:
            fh.write(rtf)
        return path

    # -- R's piped verbs as methods (#64) -------------------------------------
    # Each calls the function of the same name with this document first and
    # returns what it returns, so ``doc.rtf_tables(t).rtf_titles([...])``
    # chains as R's ``doc |> rtf_tables(t) |> rtf_titles(...)`` does.

    def rtf_titles(self, *args, **kwargs):
        """Method form of :func:`~rtfreporter.rtf_titles` (``self`` is ``doc``)."""
        return rtf_titles(self, *args, **kwargs)

    def rtf_footnotes(self, *args, **kwargs):
        """Method form of :func:`~rtfreporter.rtf_footnotes` (``self`` is ``doc``)."""
        return rtf_footnotes(self, *args, **kwargs)

    def rtf_tables(self, *args, **kwargs):
        """Method form of :func:`~rtfreporter.rtf_tables` (``self`` is ``doc``)."""
        return rtf_tables(self, *args, **kwargs)

    def rtf_figures(self, *args, **kwargs):
        """Method form of :func:`~rtfreporter.rtf_figures` (``self`` is ``doc``)."""
        return rtf_figures(self, *args, **kwargs)

    def rtf_section(self, *args, **kwargs):
        """Method form of :func:`~rtfreporter.rtf_section` (``self`` is ``doc``)."""
        return rtf_section(self, *args, **kwargs)

    def rtf_layout(self):
        """Method form of :func:`~rtfreporter.rtf_layout` (``self`` is ``doc``)."""
        from .layout import rtf_layout

        return rtf_layout(self)

    def rtf_config(self, *args, **kwargs):
        """Method form of :func:`~rtfreporter.rtf_config` (``self`` is ``doc``)."""
        return rtf_config(self, *args, **kwargs)

    def rtf_text_tokens(self):
        """Method form of :func:`~rtfreporter.rtf_text_tokens` (``self`` is ``doc``)."""
        from .text_tokens import rtf_text_tokens

        return rtf_text_tokens(self)

    def generate_rtfreport(self, *args, **kwargs):
        """Method form of :func:`~rtfreporter.generate_rtfreport` (``self`` is ``doc``)."""
        return generate_rtfreport(self, *args, **kwargs)

    def _sections_with_auto(self, layout_pages, explicit) -> list[dict]:
        """The sections, and one on each page an ``auto_section`` heading opens.

        The page's own explicit section wins over it: two sections starting on
        one page leave the first with no pages (R #548).  An auto section's
        band is the running header (the section added with no page) with the
        heading as a row more.
        """
        sections = [dict(sec) for sec in self._sections]
        base = _auto_section_base(self)
        # an auto section's footer is the running header's section's (R:
        # default_sec$footer)
        default = next((sec for sec in reversed(self._sections) if not sec.get("explicit")),
                       None)
        base_footer = default.get("footer") if default else None
        added = False
        for p in layout_pages:
            auto = p.get("auto_section")
            if auto is None or p["number"] in explicit:
                continue
            header = _auto_section_header(base, auto["label"], auto["label_align"])
            footer = base_footer
            for sec in [sec for sec in sections if sec["from_page"] == p["number"]]:
                # the running header's own section, with no page of its own to
                # show on, goes; an inherited footer stays
                sections.remove(sec)
                footer = footer or sec.get("footer")
            sec_new = {"header": header, "footer": footer,
                       "from_page": p["number"], "explicit": False, "auto": True}
            # and its watermark (R: default_sec$watermark)
            if default is not None and "watermark" in default:
                sec_new["watermark"] = default["watermark"]
            sections.append(sec_new)
            added = True
        if added:
            # R keeps the running header (its "_default" section) only as the
            # template of the auto sections: once there is one, the running
            # header is no section of its own, and the first section starts
            # on page 1 (.resolve_sections()) -- so pages before the first
            # heading show that heading's band
            sections = [sec for sec in sections if sec.get("explicit") or sec.get("auto")]
        return sections

    def _report(self) -> _Report:
        # The blocks as printed pages (R rtf_layout()): the sections come from
        # them -- one on each page rtf_section(page = n) names, then one on each
        # page an auto_section heading opens -- and the pages are drawn from
        # them.
        explicit = {sec["from_page"] for sec in self._sections if sec.get("explicit")}
        sections = self._sections_with_auto(_layout(self._pages, explicit)["pages"],
                                            explicit)
        # The document's style (R #804): the shared level as the document
        # defaults, each section into its modules where they left a key
        # unset (see rtf_style.py).
        blocks, sections, title_style, footnote_style = apply_style(
            self.style, self._pages, sections, self.title_style,
            self.footnote_style)
        # a page's own title / content / footnote are its first segment's (R
        # .rtfreport_add_page())
        pages = [{**p, **{k: p["segments"][0][k] for k in ("title", "content", "footnote")}}
                 for p in _layout(blocks, explicit, warn=False)["pages"]]
        return _Report(
            page=self.page,
            doc_defaults=doc_defaults(self.style),
            color_table=self.color_table,
            sections=sections,
            pages=pages,
            title_style=title_style,
            footnote_style=footnote_style,
            watermark=self.watermark,
            font_table=self.font_table,
            font_lang=self.font_lang,
        )


def _as_page(page):
    """``page`` as a :class:`Page`: R's ``rtf_document(page = )`` takes an
    ``rtf_page()`` or a named list of its settings (a dict here); a setting
    left out takes its option, as ``rtf_page()`` gives it."""
    if page is None or isinstance(page, Page):
        return page
    if isinstance(page, dict):
        # R's named list reads the page.orientation option when the document
        # is written, and checks it there (.resolve_page_geometry()): the
        # option's value is kept as it is and checked by Page.geometry()
        lazy = not any(k in page for k in ("orientation", "width_in", "height_in"))
        try:
            pg = rtf_page(**({**page, "orientation": None} if lazy else page))
        except TypeError:
            known = inspect.signature(rtf_page).parameters
            bad = [k for k in page if k not in known]
            if not bad:   # every setting is known: a TypeError of a value, as it is
                raise
            raise ValueError(f"`page` has a setting rtf_page() does not know: "
                             f"{', '.join(map(str, bad))}.") from None
        if lazy:
            from .config import _UNSET, _resolve

            pg.orientation = _resolve(_UNSET, "page.orientation")
        return pg
    hint = (f'  For a paper size write page=rtf_page(paper_size="{page}").'
            if isinstance(page, str) else "")
    # what it is, in R's words (R .describe_page_arg())
    if isinstance(page, str):
        what = f'the string "{page}"'
    elif is_vector(page):
        what = "an unnamed list"
    elif isinstance(page, numbers.Real) and not isinstance(page, bool):
        what = "a numeric"
    else:
        what = f"a {type(page).__name__}"
    raise ValueError('`page` must be an rtf_page() object or a dict of its settings '
                     f'(e.g. {{"paper_size": "A4"}}), not {what}.{hint}')


# -- functional layer ---------------------------------------------------------


def rtf_document(
    font_table=None,
    color_table: list[str] | None = None,
    page: Page | dict | None = None,
    watermark=None,
    program: str | None = None,
    tokens=None,
    program_fallback: str | None = None,
    font_lang=None,
    style: RtfStyle | None = None,
    file: str | None = None,
) -> RtfDocument:
    """Create a new :class:`RtfDocument` (mirrors R's ``rtf_document()``).

    This is the head of the module-level "pipe" API
    (``rtf_document() -> rtf_tables() -> ... -> generate_rtfreport()``); the
    same-name :class:`RtfDocument` methods chain as R's pipe does.

    Args:
        style: The document's look, one :func:`~rtfreporter.rtf_style`
            object: a shared level (font, size, row height, padding, markup,
            the title and footnote form) and one section per module
            (``table``, ``titles``, ``footnotes``, ``header``, ``footer``).  A
            module's own argument wins over it.  ``None`` (default): none.
        program: The path of the program that writes this document, for the
            ``{PROGRAM}`` / ``{PROGRAM_FULL}`` / ``{PROGRAM_NAME}`` /
            ``{PROGRAM_DIR}`` run tokens: the place to say it, once per
            program.  ``generate_rtfreport(program=)`` overrides it for one
            call.  ``None`` leaves it to that argument, then the ``program``
            option, then finds it (the script Python runs, the notebook
            Jupyter runs; see :func:`generate_rtfreport`).
        tokens: Tokens of one's own for this document's headers, footers,
            titles and footnotes: a dict, ``{"STUDY": "ABC-123", "CUTOFF":
            "01JUN2026"}``, written ``{STUDY}``.  A name is upper case -- a
            letter, then letters, digits or ``_`` -- and not one of
            rtfreporter's own (:func:`~rtfreporter.rtf_text_tokens`); a value
            is one string or number.  ``rtfreporter_options(tokens=)`` sets
            them for a session; the document's value wins.  Not in column
            headers: those take their values from ``set_col_header(values=)``.
        program_fallback: The program to name when none is said
            (``program``, the option) and none is found: the last resort,
            e.g. the program a report is to be written to.  Said in a message
            when used.
        page: The page, an :func:`~rtfreporter.rtf_page` or a dict of its
            settings (R's named list, ``{"paper_size": "letter",
            "orientation": "landscape"}``): a setting left out takes its
            option.  ``None`` (default): every setting from the options.
        watermark: A diagonal word behind the page body on every page: an
            :func:`~rtfreporter.rtf_watermark`, or a bare string
            (``"DRAFT"``) for the defaults.  A section can override it
            (:func:`rtf_section`), ``None`` there switching it off.
        font_table: The fonts to declare, first = the document default: a list
            of family names (or ``{"name": ...}`` dicts).  ``None`` declares
            the ``font`` option's family.  A font an element asks for (a table's,
            a title's, a header's ``font=``) is added after these.
        font_lang: A language per font slot, a dict such as
            ``{"east_asian": "ja"}``: slots ``"latin"``, ``"east_asian"``,
            ``"complex"``; languages ``"ja"``, ``"zh-Hans"``, ``"zh-Hant"``,
            ``"ko"``, ``"ar"``, ``"he"``, ``"en"``.  The latin language sets
            the document language (``\\deflang``) and the character set every
            font is declared with (``\\fcharset``); the east_asian and
            complex ones set ``\\deflangfe`` / ``\\adeflang``.  ``None``
            (default): the ``font_lang`` option, else none.  (R's fonts per
            script slot, ``font = c(latin = , east_asian = )``, are not
            ported: a font here is one family.)
        file: The RTF file the document is written to: one string, a path.
            :func:`generate_rtfreport` writes there when it is given no
            ``file_path`` (one given wins).  ``None`` (default): none, and
            ``generate_rtfreport()`` needs ``file_path``.

    The arguments are R's, in R's order: ``rtf_document(font_table,
    color_table, page, watermark, program, tokens, program_fallback,
    font_lang, style, file)``.
    """
    return RtfDocument(page=page, style=style,
                       color_table=color_table, program=program,
                       watermark=watermark, font_table=font_table,
                       tokens=tokens, program_fallback=program_fallback,
                       font_lang=font_lang, file=file)


def rtf_config(
    doc: RtfDocument,
    font_table=None,
    color_table=None,
    page=None,
    watermark=_NOT_GIVEN,
    font_lang=_NOT_GIVEN,
    style=None,
) -> RtfDocument:
    """Return a copy of ``doc`` with page / style / colour overrides.

    Mirrors R's ``rtf_config()``: whole-object replacements for ``color_table``,
    per-field merges for ``page`` and ``style``.  ``page`` may be a full
    :class:`~rtfreporter.Page` object (replaces the whole object) or a dict of
    field overrides (merged onto the current object); an
    :func:`~rtfreporter.rtf_style` sets only the keys it gives, over the
    document's (the later wins).

    Args:
        doc: The :class:`RtfDocument` to reconfigure.
        page: A :class:`~rtfreporter.Page` or a dict of :class:`Page` field
            overrides.
        style: An :func:`~rtfreporter.rtf_style`, **merged key by key** over
            the document's style: a key it sets wins, the others stay.
        color_table: A replacement colour table (list of hex strings).
        watermark: A new watermark (an :func:`~rtfreporter.rtf_watermark` or a
            string); ``None`` / ``""`` removes it.  Not given: unchanged.
        font_table: A replacement font table (see :func:`rtf_document`).
        font_lang: A replacement language per font slot (see
            :func:`rtf_document`); ``None`` removes it (R's ``NA``).  Not
            given: unchanged.

    Returns:
        A new :class:`RtfDocument` (the pages and sections are carried over).
    """
    if not isinstance(doc, RtfDocument):
        raise TypeError("`doc` must be an RtfDocument.")
    new_page = doc.page
    if page is not None:
        new_page = replace(doc.page, **page) if isinstance(page, dict) else page
    check_style_arg(style, "rtf_config")
    new_style = merge_style(doc.style, style)
    new_colors = doc.color_table if color_table is None else color_table

    out = RtfDocument(page=new_page, style=new_style, color_table=new_colors,
                      program=doc.program,
                      watermark=doc.watermark if watermark is _NOT_GIVEN else watermark,
                      font_table=doc.font_table if font_table is None else font_table,
                      tokens=doc.tokens, program_fallback=doc.program_fallback,
                      font_lang=doc.font_lang if font_lang is _NOT_GIVEN else font_lang,
                      file=doc.file)
    out._sections = list(doc._sections)
    out._pages = list(doc._pages)
    out.title_style = dict(doc.title_style)
    out.footnote_style = dict(doc.footnote_style)
    return out


#: Where the auto-appended section label sits in its header row.
_LABEL_SLOT = {"left": "l", "center": "c", "right": "r"}


def _auto_section_base(doc: RtfDocument) -> HeaderFooter | None:
    """The running header that every auto-section builds on.

    Captured **once**, before any auto-sections are added, so each section is
    the base plus its own label -- never the previous section's label as well.
    Corresponds to R's ``"_default"`` section entry: a section added with no
    page (``rtf_section(doc, header=)``), never one given its page.
    """
    for section in reversed(doc._sections):
        if not section.get("explicit") and section.get("header") is not None:
            return section["header"]
    return None


def _auto_section_header(
    base: HeaderFooter | None, label: str, label_align: str
) -> HeaderFooter:
    """``base`` plus one row carrying the section ``label``.

    Mirrors R's ``.build_auto_section_header()``: every section keeps the
    report's running header and gains its own heading row.  With no base the
    label becomes the whole header.
    """
    slot = _LABEL_SLOT.get(label_align)
    if slot is None:
        raise ValueError(
            '`section_label_align` must be "left", "center" or "right"; '
            f"got {label_align!r}."
        )
    label_row = {slot: label}
    if base is None:
        return HeaderFooter(rows=[label_row])
    return replace(base, rows=list(base.rows) + [label_row])


def _open_auto_section(doc: RtfDocument, header: HeaderFooter) -> RtfDocument:
    r"""Open an auto-section, superseding an empty one that starts on the page.

    R keeps the running header as a template rather than a section, so it emits
    exactly one section per named element.  Here the base header is a real
    section, and if no pages were added under it yet, it starts on the same page
    as the first auto-section and would never render -- only an extra
    ``\sectd``.  Replacing it keeps the emitted sections identical to R's.
    """
    # an explicit ``rtf_section(page = n)`` wins the page an auto section
    # would start on (R #548)
    page = len(doc._pages) + 1
    if any(sec.get("explicit") and sec["from_page"] == page for sec in doc._sections):
        return doc
    new = doc._add_section(header=header)
    if len(new._sections) >= 2 and new._sections[-2]["from_page"] == new._sections[-1]["from_page"]:
        superseded = new._sections.pop(-2)
        # Keep an inherited footer that the dropped section carried.
        if new._sections[-1].get("footer") is None:
            new._sections[-1]["footer"] = superseded.get("footer")
    return new


def _check_section_align(label_align) -> None:
    if label_align not in _LABEL_SLOT:
        raise ValueError(
            '`section_label_align` must be "left", "center" or "right"; '
            f"got {label_align!r}."
        )


def _cut_table(tbl: RtfTable, k: int) -> list[RtfTable]:
    """Rows 1..k and k+1..n of a table: the same columns, headers, widths and
    styles; the body rows, their cell styles and the blank rows divided (a
    blank row at the cut is dropped).  R ``.rtftable_cut()``."""
    if tbl.is_multi:
        raise ValueError("only a table of one data frame is cut.")
    n = len(tbl.rows)
    if k < 1 or k >= n:
        raise ValueError("the cut is within the rows: 1 to n - 1.")
    parts = []
    for first in (True, False):
        sel = slice(0, k) if first else slice(k, n)
        x = tbl.copy()
        x.rows = [list(r) for r in tbl.rows[sel]]
        if tbl.cell_styles is not None and len(tbl.cell_styles) == n:
            x.cell_styles = list(tbl.cell_styles[sel])
        x.blank_rows = ([b for b in tbl.blank_rows if b < k] if first
                        else [b - k for b in tbl.blank_rows if b > k])
        parts.append(x)
    return parts


def _content_split(tables, k: int) -> list:
    """One table as pages, its first ``k`` rows the first page and the rest
    paginated as the table says (R ``.content_split()``).  A data frame goes
    through :func:`~rtfreporter.as_rtftables`; a built table is cut there, its
    rest one page; a list of one is its one."""
    from .adapters import as_rtftables

    refused = ValueError(
        "rtf_tables(): `first_rows` takes one table -- a data frame or an "
        "rtftable;\n  pages already built take it where they are built: "
        "as_rtftables(first_rows = )."
    )
    items = _as_table_list(tables)
    if len(items) != 1:
        raise refused
    x = items[0]
    if isinstance(x, RtfTable):
        return [x] if k >= len(x.rows) else _cut_table(x, k)
    return as_rtftables(x, first_rows=k)


def _check_blocks_args(page_break, space_before, n_new: int, fn: str) -> list[bool]:
    """``page_break`` for every page (R ``.rtf_add_blocks()``'s checks)."""
    pb = list(page_break) if isinstance(page_break, (list, tuple)) else [page_break]
    if (not pb or not all(isinstance(v, bool) for v in pb) or len(pb) not in (1, n_new)):
        raise ValueError(f"{fn}(): `page_break` is True or False, one for every "
                         f"page or one each ({n_new}).")
    if (isinstance(space_before, bool) or not isinstance(space_before, numbers.Real)
            or space_before != space_before or space_before < 0
            or space_before != round(space_before)):
        raise ValueError(f"{fn}(): `space_before` is a whole number of empty "
                         "lines, 0 or more.")
    return [pb[0]] * n_new if len(pb) == 1 else pb


def _add_blocks(doc: RtfDocument, contents, titles, footnotes, group, page_in_group,
                page_break=True, space_before=0, fn="rtf_tables", cont_title=None,
                sections=None) -> RtfDocument:
    """The one place ``rtf_tables()`` and ``rtf_figures()`` add to a document:
    each content page becomes a block with its title, footnote and placement
    (R ``.rtf_add_blocks()``).  The pages say which table each is a page of
    (``group``, ``page_in_group``); a table's later pages always begin a page."""
    n_new = len(contents)
    pb = _check_blocks_args(page_break, space_before, n_new, fn)
    # the groups go on from the document's: a call's first content begins one
    first = max((b.get("group", 0) for b in doc._pages), default=0)
    out = doc._copy()
    for i, ct in enumerate(contents):
        title, footnote = titles[i], footnotes[i]
        if isinstance(ct, RtfTable):
            if title is None and ct.titles is not None:
                title = ct.titles
            if footnote is None and ct.footnotes is not None:
                footnote = ct.footnotes
        out._pages.append({
            "title": title, "content": ct, "footnote": footnote,
            "name": getattr(ct, "name", None) or None,
            "group": first + group[i], "page_in_group": page_in_group[i],
            "page_break": pb[i] or page_in_group[i] > 1,
            "space_before": int(space_before), "cont_title": cont_title,
            "section": sections[i] if sections is not None else None,
            # the content's own title / footnote block border, over the document's
            **({"title_border": ct.titles_border}
               if getattr(ct, "titles_border", None) is not None else {}),
            **({"footnote_border": ct.footnotes_border}
               if getattr(ct, "footnotes_border", None) is not None else {}),
        })
    return out


def rtf_tables(
    doc: RtfDocument,
    tables,
    titles=None,
    footnotes=None,
    auto_section: bool = False,
    section_label_align: str = "left",
    auto_title: bool = False,
    title_label_align: str = "left",
    page_break=True,
    first_rows: int | None = None,
    space_before: int = 0,
    cont_title: str | None = None,
) -> RtfDocument:
    """Add one or more table content pages to ``doc`` (mirrors R ``rtf_tables()``).

    Args:
        doc: The :class:`RtfDocument` to add to.
        tables: A single table input (an :class:`~rtfreporter.RtfTable`, dict of
            columns, DataFrame, or great_tables ``GT``) or a list/tuple of
            them (one page each).  A list of ``GT`` objects is R's
            ``gt_group``: the pages of one table, a member each.  A
            dict whose values are tables (or lists of pages, or DataFrames) is
            R's named list, ``{"A": t1, "B": t2}``: a value of one page is
            named by its key, which ``auto_title`` / ``auto_section`` print;
            one of several pages keeps its pages' own names.
        titles: A parallel list (one per table) or a single block applied to
            every table.  A title row whose whole text is ``"{PAGE_HEADING}"`` is where
            ``auto_title`` puts the page's name (the row keeps its own align,
            bold, ...); a page with no name loses the row.
        footnotes: As ``titles``: a parallel list (one per table) or a single
            block applied to every table.
        auto_section: When ``True``, a section opens where the page **name
            changes**; its header is the running header plus a row carrying the
            name.  A page name is a heading, so a run of pages sharing one (the
            pages of a group that outgrew ``max_rows``) is one section, and an
            unnamed page falls through into the section already in effect.
            Page names come from :func:`~rtfreporter.combine_sections` or from
            ``split="by_value"``.  A printed page has one such heading: that of
            the first table on it that has one (see :func:`~rtfreporter.rtf_layout`).
        section_label_align: Where the auto-appended label sits --
            ``"left"`` (default), ``"center"`` or ``"right"``.
        auto_title: When ``True``, a named page's name is appended as the
            **last row of its title block**, just above the table; titles
            already there (from ``titles`` or carried by the table) are kept
            before it.  Composes with ``auto_section``.
        title_label_align: Alignment of that row (default ``"left"``).
        page_break: ``True`` (the default): each table begins a new page.
            ``False``: a table goes on under the content before it, on the
            page that one ends on.  One value for every table, or a list with
            one each.  Nothing is measured: what does not fit, the reader
            (Word, LibreOffice) carries to the next page by itself -- with no
            title, no column header and no footnote there; fitting the page is
            the program's to arrange.  To go on with the title, column header
            and footnote on pages of its own, give ``first_rows``.  A table's
            own later pages (those of :func:`~rtfreporter.as_rtftables`) always
            begin a page; so does the document's first content.  This is the
            break *before* the table, not after the content that precedes it.
            A page has one ``auto_section`` heading: that of the first table on
            it that has one; a later table on the page with another heading
            gets a warning (``auto_title`` names it on its title), and no page
            break is added for it.  The page header and footer are the
            section's; a static ``{PAGE}`` / ``{TOTAL_PAGES}`` counts the pages
            as written, which are right when each page holds what fits it.
            :func:`~rtfreporter.rtf_layout` shows the pages as written.
        first_rows: With ``page_break=False``, the rows of the table that go on
            the page before it.  ``None`` (the default): the whole table goes
            on.  The rest is paginated as the table says
            (:func:`~rtfreporter.as_rtftables`'s ``max_rows`` / ``split``), each
            page with its title, column header and footnote.  ``tables`` is then
            one table: a data frame (its rest one page; for ``max_rows`` give
            ``as_rtftables(first_rows=)`` the pages) or an
            :class:`~rtfreporter.RtfTable` (cut there, its rest one page).
        space_before: With ``page_break=False``, empty lines between the
            content before and this table (0: the title's own blank line alone).
        cont_title: A line under the title of each later page of a table
            (``"(continued)"``): the pages after the shared one of
            ``first_rows``, and a table's own later pages
            (:func:`~rtfreporter.as_rtftables`'s ``max_rows`` pages).  ``None``:
            none.  :func:`~rtfreporter.rtf_titles` replaces the titles whole,
            this line too.  Not ``as_rtftables``'s ``cont_label``, which marks a
            group cut across pages.

    A table's format is set where the table is built --
    :func:`~rtfreporter.rtftable` or :func:`~rtfreporter.as_rtftables` --
    not here; raw data (a dict of columns or a DataFrame) becomes one page
    with :func:`~rtfreporter.rtftable`'s defaults.

    Returns:
        A **new** document; ``doc`` is left unchanged (as in R).
    """
    if not isinstance(doc, RtfDocument):
        raise TypeError("`doc` must be an RtfDocument.")
    if first_rows is not None and all(
            page_break if isinstance(page_break, (list, tuple)) else [page_break]):
        raise ValueError("rtf_tables(): `first_rows` is the rows a table puts on the "
                         "page before it: page_break = False.")
    if auto_title and title_label_align not in ("left", "center", "right"):
        raise ValueError('`title_label_align` must be "left", "center", or "right".')
    if first_rows is not None:
        from .adapters import _check_first_rows

        # The pages of one table: one group, its pages 1, 2, ...
        items = _content_split(tables, _check_first_rows(first_rows))
        group = [1] * len(items)
        in_group = list(range(1, len(items) + 1))
    else:
        # a great_tables GT is its pages (as_rtftables()), and a list of GT
        # objects is R's gt_group: the pages of one table (R .rtf_content())
        from .gt_adapter import is_gt

        one_table = (isinstance(tables, (list, tuple)) and bool(tables)
                     and all(is_gt(t) for t in tables)) or is_gt(tables)
        if _is_named_contents(tables):
            items = _named_contents(tables)
        elif one_table:
            from .adapters import as_rtftables

            items = as_rtftables(list(tables) if isinstance(tables, tuple) else tables)
        else:
            items = []
            listed = isinstance(tables, (list, tuple)) and not (
                tables and isinstance(tables[0], dict))
            for i, t in enumerate(_as_table_list(tables), start=1):
                if is_gt(t):
                    from .adapters import as_rtftables

                    items.extend(as_rtftables(t))
                else:
                    # an element's error names it (R .rtf_content.list())
                    items.append(_as_content(t, i if listed else None))
        # An item that is a later page of its table (as_rtftables() marked it)
        # goes on the table before it; any other begins a table of its own.
        group, in_group = [], []
        for it in items:
            pi = getattr(it, "page_index", None)
            pi = pi if pi is not None and pi > 1 else 1
            if one_table and group:
                pi = in_group[-1] + 1
            if group and pi > 1:
                group.append(group[-1])
                in_group.append(in_group[-1] + 1)
            else:
                group.append((group[-1] if group else 0) + 1)
                in_group.append(pi)
    n = len(items)
    tlist = _broadcast_blocks(titles, n, name="titles") or [None] * n
    flist = _broadcast_blocks(footnotes, n, name="footnotes") or [None] * n
    # auto_section: the heading a page opens a section with, where the page
    # NAME CHANGES -- a page name is a heading, so consecutive pages that carry
    # the same one are one section of several pages (R #433); an unnamed page
    # falls through into the section already in effect.  rtf_layout() opens
    # the sections.
    sections = [None] * n
    if auto_section:
        open_label = None
        for i, tbl in enumerate(items):
            label = getattr(tbl, "name", None)
            if label and str(label) != open_label:
                _check_section_align(section_label_align)
                open_label = str(label)
                sections[i] = {"label": open_label, "align": section_label_align}
    for i, tbl in enumerate(items):
        _title_check_marker(tlist[i] if tlist[i] is not None
                            else getattr(tbl, "titles", None), "rtf_tables()")
    for i, tbl in enumerate(items):
        # auto_title: the page name as the LAST row of its title block, after
        # the titles given or carried by the table -- or at the block's
        # {PAGE_HEADING} row, where it has one.
        label = getattr(tbl, "name", None)
        title = tlist[i]
        if auto_title and label:
            if title is None:
                title = getattr(tbl, "titles", None)
            tlist[i] = _title_place_heading(
                title, {"text": str(label), "align": title_label_align, "heading": True},
                "rtf_tables()")
    # a {PAGE_HEADING} row no heading took (auto_title off, an unnamed
    # page) is dropped: it never prints
    tlist = [_title_drop_marker(t) for t in tlist]
    # cont_title: a line under the title of a table's later pages, which
    # rtf_layout() adds -- those of first_rows and of the table's own
    # pagination alike
    if cont_title is not None and not isinstance(cont_title, str):
        raise ValueError("rtf_tables(): `cont_title` is one line of text, or None.")
    return _add_blocks(doc, items, tlist, flist, group, in_group, page_break=page_break,
                       space_before=space_before, fn="rtf_tables",
                       cont_title=cont_title, sections=sections)


def rtf_figures(
    doc: RtfDocument,
    figures,
    width_twips: int | None = None,
    height_twips: int | None = None,
    align: str = "center",
    titles=None,
    footnotes=None,
    page_break=True,
    space_before: int = 0,
    render_width: float | None = None,
    render_height: float | None = None,
    render_dpi: float | None = None,
    png_device: Literal["auto"] | None = None,
    render_format: Literal["png"] | None = None,
) -> RtfDocument:
    """Add one or more figure content pages to ``doc`` (mirrors R ``rtf_figures()``).

    Args:
        doc: The :class:`RtfDocument` to add to.
        figures: An image path (PNG / JPEG), a plot object (anything
            :func:`~rtfreporter.rtfplot` can draw: a matplotlib figure, a
            plotnine plot, a function that draws) or a
            :class:`~rtfreporter.Figure`, or a list of them; one page each.
        width_twips: Display width for the paths; ``None`` = the full writable
            width.
        height_twips: Display height for the paths; ``None`` = from the image's
            aspect ratio.
        align: ``"center"`` (default), ``"left"`` or ``"right"``, for the paths.
            A :class:`~rtfreporter.Figure` already built with
            :func:`~rtfreporter.rtfplot` keeps its own settings.
        titles, footnotes: One block per figure, or one common to all.
        page_break: ``True`` (the default): each figure begins a new page.
            ``False``: a figure goes on under the content before it; nothing is
            measured -- one that does not fit what is left of the page, the
            reader moves to the next, its title left behind.  One value for
            every figure, or one each; the document's first content always
            begins a page.  As :func:`rtf_tables`'s ``page_break``.
        space_before: With ``page_break=False``, empty lines between the
            content before and this figure.
        render_width, render_height, render_dpi, png_device, render_format:
            How to draw the **plot objects** in ``figures``, as
            :func:`~rtfreporter.rtfplot` takes them: size in inches,
            resolution, PNG device (``"auto"``) and file format (``"png"``).
            ``None`` (default) is ``rtfplot()``'s own default (6.5 x 4.5 in,
            300 dpi, PNG).  A file path ignores them (a file has its size
            already), and a figure given as an ``rtfplot()`` keeps the
            settings it was built with.  EMF output (R's devEMF) and R's
            ragg / png devices are not supported in Python; figures are PNG.
    """
    fig_kwargs = {"width_twips": width_twips, "height_twips": height_twips, "align": align}
    # How to draw a plot object: only what was given, so rtfplot() keeps its
    # own defaults for the rest (and a file path is never handed any).
    draw_args = {k: v for k, v in (("render_width", render_width),
                                   ("render_height", render_height),
                                   ("render_dpi", render_dpi),
                                   ("png_device", png_device),
                                   ("render_format", render_format)) if v is not None}
    if not isinstance(doc, RtfDocument):
        raise TypeError("`doc` must be an RtfDocument.")
    single = not isinstance(figures, (list, tuple))
    if single:
        figures = [figures]
    n = len(figures)
    tlist = _broadcast_blocks(titles, n, name="titles", unit="figure") or [None] * n
    flist = _broadcast_blocks(footnotes, n, name="footnotes", unit="figure") or [None] * n
    # A table (a dict of columns, a data frame, an rtftable ...) is not a
    # figure: it goes in rtf_tables() (R rtf_figures()).
    for i, fig in enumerate(figures):
        if isinstance(fig, (dict, RtfTable)) or (hasattr(fig, "columns")
                                                  and hasattr(fig, "shape")):
            raise ValueError(f"Item {i + 1}: a '{type(fig).__name__}' is not a figure; "
                             "a table goes in rtf_tables().")
    objs = []
    for i, fig in enumerate(figures):
        if not isinstance(fig, Figure):
            # rtfplot() knows what can be drawn; say which item it was.
            try:
                drawn = not isinstance(fig, (str, os.PathLike))
                fig = rtfplot(fig, **fig_kwargs, **(draw_args if drawn else {}))
            except (ValueError, TypeError, OSError) as e:
                if single and (fig is None or isinstance(fig, (numbers.Real, bytes))):
                    # R: one value that is no figure (a drawing function, a
                    # path or a plot object is one, and its error names it)
                    raise ValueError(
                        "`figures` must be a figure or a list of file paths, plot "
                        "objects or rtfplot() objects") from e
                raise type(e)(f"Item {i + 1}: {e}") from e
        objs.append(fig)
    # Each figure a block of its own
    return _add_blocks(doc, objs, tlist, flist, list(range(1, n + 1)), [1] * n,
                       page_break=page_break, space_before=space_before,
                       fn="rtf_figures")


def rtf_titles(
    doc: RtfDocument,
    titles,
    font_size_half_points: int | None = None,
    row_height_twips: int | None = None,
    markup=None,
    font: str | dict | None = None,
    align: str | None = None,
    border=None,
) -> RtfDocument:
    """Assign per-page titles (mirrors R ``rtf_titles()``).

    ``titles`` is a list of one block per page, or a single block common to
    all; a string is a one-line block for every page (R's character vector).

    Args:
        font_size_half_points, row_height_twips, markup, align: Style for the
            title block, overriding the document default.  Anything left
            ``None`` is inherited.  A size given without a height recomputes
            the height from that size; an explicit height always wins.
            ``align`` sets the block's default row alignment; a per-row
            ``align`` still beats it.
        font: Font family for the block, or a dict of them per script slot
            (``{"latin": ..., "east_asian": ...}``); declared in the font
            table as needed.
        border: ``None`` (default) for no rule, or an
            :class:`~rtfreporter.Border` for the title block as a whole:
            ``top`` above the first row, ``bottom`` below the last,
            ``inside_h`` between rows, ``left`` / ``right`` on the outer edges
            of every row.  A row's own ``border`` is merged side by side over
            it.  It is drawn in the table form (``title_format="table"``); the
            text form ignores it and warns.
    """
    from .borders import Border

    if not isinstance(doc, RtfDocument):
        raise TypeError("`doc` must be an RtfDocument.")
    n = len(doc._pages)
    if n == 0:
        raise ValueError(
            "Cannot set titles before any content has been added.  Call rtf_titles() "
            "after rtf_tables() / rtf_figures(): it sets the titles of the pages already "
            "added (one block per page, or one for all).  Or pass `titles =` to "
            "rtf_tables() / rtf_figures().")
    blocks = list(_broadcast_blocks(titles, n, require_list=True, name="titles"))
    # a page's heading (auto_title's row) stays, under the titles given --
    # at the block's {PAGE_HEADING} row, where it has one; a page with none
    # loses that row
    for i in range(n):
        _title_check_marker(blocks[i])
        old = doc._pages[i].get("title")
        kept = [r for r in _block_rows(old) if isinstance(r, dict) and r.get("heading")]
        for r in kept:
            blocks[i] = _title_place_heading(blocks[i], r)
        blocks[i] = _title_drop_marker(blocks[i])
    st = element_style(font_size_half_points, row_height_twips, markup, align,
                       verb="rtf_titles", font=font)
    if border is not None:
        if not isinstance(border, Border):
            raise TypeError("`rtf_titles(border=)` must be None or an rtf_border() object.")
        st["border"] = border
    new = doc._set_titles(blocks)
    if st:
        new.title_style = st
    return new


def rtf_footnotes(
    doc: RtfDocument,
    footnotes,
    font_size_half_points: int | None = None,
    row_height_twips: int | None = None,
    markup=None,
    font: str | dict | None = None,
    align: str | None = None,
    border=None,
) -> RtfDocument:
    """Assign per-page footnotes (mirrors R ``rtf_footnotes()``).

    Same shape as :func:`rtf_titles`: a list with one block per page (or length
    1, common to all).  A block is a list of rows; a row is a single string, or
    a dict ``{"l": ..., "c": ..., "r": ...}`` giving up to three cells
    positioned left / centre / right -- the same row model
    :func:`~rtfreporter.rtf_footer` uses.  A bare string lands in whichever
    slot ``align`` selects.  ``None`` per element suppresses the footnote for
    that page.  A string on its own is a one-line block for every page (R's
    character vector): ``rtf_footnotes(doc, "Percentages use N.")``.

    Args:
        border: ``None`` (default) for **no rule** -- unlike the page footer,
            the footnote draws none unless asked.  A
            :class:`~rtfreporter.Border` is the whole block's: ``top`` above
            the first row, ``inside_h`` between rows, ``bottom`` below the
            last row, e.g. ``border=rtf_border(top=True)``.
        font_size_half_points, row_height_twips, markup, align: Style for the
            block, overriding the document default (see :func:`rtf_titles`).
        font: Font family for the block, or a dict of them per script slot
            (``{"latin": ..., "east_asian": ...}``); declared in the font
            table as needed.
    """
    from .borders import Border

    if not isinstance(doc, RtfDocument):
        raise TypeError("`doc` must be an RtfDocument.")
    n = len(doc._pages)
    if n == 0:
        raise ValueError(
            "Cannot set footnotes before any content has been added.  Call rtf_footnotes() "
            "after rtf_tables() / rtf_figures(): it sets the footnotes of the pages already "
            "added (one block per page, or one for all).  Or pass `footnotes =` to "
            "rtf_tables() / rtf_figures().")
    blocks = _broadcast_blocks(footnotes, n, require_list=True, name="footnotes")
    st = element_style(
        font_size_half_points, row_height_twips, markup, align, verb="rtf_footnotes",
        font=font,
    )
    if border is not None:
        if not isinstance(border, Border):
            raise TypeError("`rtf_footnotes(border=)` must be None or an rtf_border() object.")
        st["border"] = border
    new = doc._set_footnotes(blocks)
    if st:
        new.footnote_style = st
    return new


def rtf_section(
    doc: RtfDocument,
    page: int | None = None,
    header=None,
    footer=None,
    watermark=_NOT_GIVEN,
) -> RtfDocument:
    """Attach a running header/footer from a given page onward (R ``rtf_section()``).

    Args:
        doc: The :class:`RtfDocument`.
        page: 1-based first *page number* of the section (``None`` = the next
            page to be added).  Page numbers are 1-based (they are page numbers,
            not zero-based indices).  A list starts several sections at once
            (R's page vector): ``header`` / ``footer`` / ``watermark`` are then
            a list with one per page, or one value for every section.
        header, footer: Bands built with :func:`~rtfreporter.rtf_header` /
            :func:`~rtfreporter.rtf_footer`.  ``None`` inherits the previous
            section's band.
        watermark: This section's watermark, overriding the document's (R
            ``secinfo$watermark``); ``None`` switches it off for this section.
            Not given: the document's.
    """
    if not isinstance(doc, RtfDocument):
        raise TypeError("`doc` must be an RtfDocument.")
    if isinstance(page, (list, tuple)):
        # several sections at once (R's page vector with a secinfo list): a
        # band list has one band per page; a single band goes on each
        n = len(page)

        def each(v, nm):
            # (a string is one band, or one watermark, for every page named,
            # as in R)
            if isinstance(v, (list, tuple)):
                if len(v) != n:
                    raise ValueError(f"Length of page ({n}) must match length of {nm} "
                                     f"({len(v)}).")
                return list(v)
            return [v] * n

        hs, fs, ws = each(header, "header"), each(footer, "footer"), each(watermark, "watermark")
        for p, h, f, w in zip(page, hs, fs, ws, strict=True):
            doc = doc._add_section(header=h, footer=f, from_page=p, watermark=w)
        return doc
    return doc._add_section(header=header, footer=footer, from_page=page,
                           watermark=watermark)


def _resolve_text_block_format(x, default):
    """A title / footnote format: "text" or "table"; ``None`` the default
    (R ``.resolve_text_block_format()``)."""
    if x is None:
        return default
    x = str(x)
    if x not in ("text", "table"):
        raise ValueError(
            f'`title_format` / `footnote_format` must be "text" or "table"; got \'{x}\'.'
        )
    return x


def generate_rtfreport(doc: RtfDocument | None = None, file_path: str | None = None,
                       overwrite: bool = True,
                       program: str | None = None,
                       program_fallback: str | None = None,
                       report: RtfDocument | None = None) -> str:
    """Render ``report`` and write it to ``file_path`` (mirrors R ``generate_rtfreport()``).

    **Run tokens.**  Beside the page tokens (``{PAGE}``, ``{TOTAL_PAGES}``,
    ...), a header, footer, title or footnote can say which program wrote the
    file and when, filled as the file is written:

    * ``{PROGRAM}`` -- the program path, as given;
    * ``{PROGRAM_FULL}`` -- the same path made absolute (from the working
      folder when the file is written), with the system's separator;
    * ``{PROGRAM_NAME}``, ``{PROGRAM_DIR}`` -- its file name and its folder;
    * ``{DATETIME}`` / ``{DATETIME:<format>}`` -- the time of this call (or
      the ``render_time`` option), the same on every page.

    The program is said once, where the document is made --
    ``rtf_document(program=)``; ``program=`` here overrides it for one call;
    ``rtfreporter_options(program=)`` sets one for the session.  When none is
    said and a ``{PROGRAM...}`` token is used, it is found, in this order:
    the script Python runs (``__main__.__file__``, else ``sys.argv[0]``),
    then the notebook Jupyter runs (when the kernel knows it: VS Code, or
    Jupyter Server 2's ``JPY_SESSION_NAME``), then ``program_fallback``.  A
    program found (or the fallback) is said in a message on stderr; one said
    is not.  The file name is completed to the one on disk: a file that is
    there gets its real case; a name with no extension becomes the program
    of that name in its folder (``.py``, ``.ipynb``), else gets ``.py``.  No
    program at all is an error.

    Tokens of one's own -- ``{STUDY}`` -- come from
    ``rtf_document(tokens=)`` and ``rtfreporter_options(tokens=)`` (the
    document's value wins); :func:`~rtfreporter.rtf_text_tokens` lists every
    token.

    The file can be said where the document is made too:
    ``rtf_document(file="output/t_dm.rtf")``, and then
    ``generate_rtfreport(doc)`` writes it; a ``file_path`` given here wins.

    Args:
        doc: The :class:`RtfDocument` to render.
        file_path: Destination ``.rtf`` path.  ``None`` (default): the
            document's own, ``rtf_document(file=)``; one given here wins.
            With neither, nothing is written and the RTF text is returned.
        overwrite: Whether to write over an existing file.  ``True`` (the
            default, as in R): a report program is run again and again.
            ``False`` raises when the file is there.  Anything but ``True`` or
            ``False`` is an error.
        program: Overrides, for this one file, the program the document names
            (``rtf_document(program=)``).  ``None`` uses the document's, then
            the ``program`` option, then finds it.
        program_fallback: Overrides, for this one file, the document's
            ``rtf_document(program_fallback=)``: the program to name when none
            is said and none is found.
        report: *Superseded* by ``doc`` (the name the other document
            functions use); still working, not warned.  Written by name with
            the file by position (``generate_rtfreport("out.rtf",
            report=doc)``), the file is taken from the first argument, as R
            does.

    Returns:
        The path written; with no file, the RTF text.
    """
    # `report=` is superseded by `doc` (R #594); written by name with the file
    # by position, the file came in as `doc`
    if report is not None:
        if doc is not None and file_path is None:
            file_path = doc
        doc = report
    if not isinstance(doc, RtfDocument):
        raise TypeError("`doc` must be an RtfDocument (from rtf_document()).")
    # the file: the one given, else the document's own (rtf_document(file=))
    if file_path is None:
        file_path = doc.file
    if not isinstance(overwrite, bool):
        raise ValueError("`overwrite` must be True or False.")
    # no file at all: the RTF text itself (R 0.9.1, rtfreporter#1174)
    if file_path is None:
        return doc._to_rtf(program=program, program_fallback=program_fallback)
    if isinstance(file_path, os.PathLike):
        file_path = os.fspath(file_path)
    if not isinstance(file_path, str) or not file_path:
        raise ValueError("`file_path` must be a single string: the RTF file's path.")
    return doc._write(file_path, overwrite=overwrite, program=program,
                    program_fallback=program_fallback)


def _as_content(t, item: int | None):
    """One item of ``rtf_tables()``'s list as a page (R ``.rtf_content()``):
    a table as it is, data through :func:`rtftable`, anything else a figure
    (a file path or a plot object), drawn by :func:`rtfplot`."""
    from .figure import Figure, rtfplot
    from .pagination import Frame

    if isinstance(t, (RtfTable, Figure)):
        return t
    # a Frame (set_blank_rows(), a split's page) is data, as rtftable() takes it
    if isinstance(t, (dict, list, tuple, Frame)) or any(
            hasattr(t, a) for a in ("columns", "to_frame", "collect_schema")):
        return rtftable(t)
    try:
        return rtfplot(t)
    except (ValueError, TypeError, OSError) as e:
        if item is None:  # one item, not a list: R names none
            raise
        raise type(e)(f"Item {item}: {e}") from e


def _is_figure(v) -> bool:
    from .figure import Figure

    # a str is a column value too, so only an image file's name is a figure
    return (isinstance(v, (Figure, os.PathLike)) or hasattr(v, "savefig")
            or isinstance(v, str) and v.lower().endswith((".png", ".jpg", ".jpeg")))


def _is_content(v) -> bool:
    """A page, or what one is made from, as a value of a named contents dict
    -- never a column of values (a dict of columns is one table, but a dict
    of such dicts is named pages, as R's list(A = df1, B = df2))."""
    from .pagination import Frame
    from .table import _is_frame_like

    if isinstance(v, (RtfTable, Frame)) or _is_frame_like(v) or _is_figure(v):
        return True
    return isinstance(v, (list, tuple)) and bool(v) and all(isinstance(p, RtfTable) for p in v)


def _is_named_contents(tables) -> bool:
    """R's named list of pages, ``list(A = t1, B = t2)``: a dict whose values
    are tables (or lists of pages, or data frames), not columns."""
    return isinstance(tables, dict) and bool(tables) and all(
        _is_content(v) for v in tables.values())


def _named_contents(tables: dict) -> list:
    """The pages of a named contents dict.  A value of one page is named by
    its key (``""``: no name); a value of several keeps its pages' own names
    (R ``.rtf_content.list()``)."""
    out = []
    for key, v in tables.items():
        pages = list(v) if isinstance(v, (list, tuple)) else [v]
        pages = [_as_content(p, len(out) + 1) for p in pages]
        if len(pages) == 1:
            p = pages[0].copy() if isinstance(pages[0], RtfTable) else copy.copy(pages[0])
            p.name = str(key) if key not in (None, "") else None
            pages = [p]
        out.extend(pages)
    return out


def _as_table_list(tables) -> list:
    """A single table input -> ``[table]``; a list/tuple of tables -> as-is."""
    if isinstance(tables, RtfTable):
        return [tables]
    if isinstance(tables, dict):
        return [tables]
    if isinstance(tables, (list, tuple)):
        # A list of row-dicts (dicts of scalars) is a single table; a list of
        # frames/tables -- a dict of columns is a frame -- is many.
        from .table import _is_frame_like

        if tables and isinstance(tables[0], dict) and not _is_frame_like(tables[0]):
            return [tables]
        return list(tables)
    return [tables]


# -- the {PAGE_HEADING} title row (R .title_check_marker() and friends) ------

#: The row of a title block that says where the page's heading goes: its
#: whole text is this.  Not a render-time token: the heading is put there
#: when the document is composed.
PAGE_HEADING_TOKEN = "{PAGE_HEADING}"


def _block_rows(block) -> list:
    if block is None:
        return []
    if isinstance(block, (str, dict)):
        return [block]
    return list(block)


def _title_row_text(r):
    if isinstance(r, dict):
        r = r.get("text")
    return r if isinstance(r, str) else None


def _title_check_marker(block, where: str = "rtf_titles()") -> list[int]:
    """The rows of a block that are the marker; an error for a marker that is
    not its row's whole text, and for two in one block (R's messages)."""
    rows = _block_rows(block)
    hit = []
    for k, r in enumerate(rows):
        txt = _title_row_text(r)
        if txt is None or PAGE_HEADING_TOKEN not in txt:
            continue
        if txt == PAGE_HEADING_TOKEN:
            hit.append(k)
        else:
            shown = txt.replace("\n", "\\n")
            raise ValueError(
                f"{where}: `{PAGE_HEADING_TOKEN}` is a title row of its own, the place of "
                "the page's heading: it cannot share a row with other text, nor sit in a "
                f'multi-line string (row {k + 1} is "{shown}").')
    if len(hit) > 1:
        raise ValueError(f"{where}: `{PAGE_HEADING_TOKEN}` is in {len(hit)} rows of one "
                         "title block: give it once, where the page's heading goes.")
    return hit


def _title_place_heading(block, row: dict, where: str = "rtf_titles()"):
    """``block`` with the page's heading ``row`` at its marker row (which
    keeps its own align, bold, ...), else as its last row."""
    k = _title_check_marker(block, where)
    rows = _block_rows(block)
    if not k:
        return rows + [row]
    mk = rows[k[0]]
    mk = dict(mk) if isinstance(mk, dict) else {"align": row.get("align")}
    if mk.get("align") is None:
        mk["align"] = row.get("align")
    mk["text"] = row["text"]
    mk["heading"] = True
    rows[k[0]] = mk
    return rows


def _title_drop_marker(block):
    """``block`` without its marker row: no heading took it, so it never prints."""
    k = _title_check_marker(block)
    if not k:
        return block
    rows = _block_rows(block)
    del rows[k[0]]
    return rows


def _broadcast_blocks(blocks, n: int, require_list: bool = False,
                      name: str = "titles", unit: str = "page"):
    """Normalise a ``titles`` / ``footnotes`` argument to length ``n`` or
    ``None`` (R ``.rtf_block_texts()``; ``require_list``: rtf_titles() /
    rtf_footnotes(), whose messages count the document's pages)."""
    if blocks is None and not require_list:
        return None
    if isinstance(blocks, str):
        # one line: one block common to every page (R's character vector, #594)
        return [blocks] * n
    if not isinstance(blocks, (list, tuple, dict)) or (require_list and isinstance(blocks, dict)):
        if require_list:
            raise TypeError(f"`{name}` must be a list (one block per page) or a string "
                            "(one block for every page).")
        raise TypeError(f"`{name}` must be a list (or None).")
    if isinstance(blocks, (list, tuple)):
        if len(blocks) == n:
            return list(blocks)
        if len(blocks) == 1:
            return list(blocks) * n
        if not require_list and all(isinstance(b, (str, dict)) for b in blocks):
            # A single block expressed as a list of rows, common to all pages.
            return [blocks] * n
        if require_list:
            raise ValueError(
                f"`{name}` has {len(blocks)} blocks but the document has {n} "
                f"page{'' if n == 1 else 's'}: give one block per page, or one block "
                "(a list of length 1) for every page.")
        one = "one block (a list of length 1)" if unit == "page" else "one block"
        raise ValueError(
            f"`{name}` has {len(blocks)} blocks but there {'is' if n == 1 else 'are'} "
            f"{n} {unit}{'' if n == 1 else 's'}: give one block per {unit}, or {one} "
            f"for every {unit}.")
    return [blocks] * n


# -- render driver ------------------------------------------------------------


def _resolve_sections(report: _Report) -> list[dict]:
    n_pages = len(report.pages)
    if n_pages == 0:
        return []
    sections = list(report.sections)
    if not sections:
        return [{"header": None, "footer": None, "from_page": 1, "to_page": n_pages}]
    # A section that names a watermark (None included) wins over the
    # document's; the others take the document's.

    # Order by from_page, then reassign contiguous ranges.
    order = sorted(range(len(sections)), key=lambda i: sections[i]["from_page"] or 1)
    sections = [sections[i] for i in order]
    # Two sections starting on one page: the one added later is the page's
    # (R keeps one section per page); the other would have no pages and only
    # add an empty section (R #548).
    sections = [sec for i, sec in enumerate(sections)
                if i + 1 >= len(sections)
                or (sections[i + 1]["from_page"] or 1) != (sec["from_page"] or 1)]
    from_pages = [s["from_page"] or 1 for s in sections]
    from_pages[0] = 1
    n_sec = len(sections)
    to_pages = [from_pages[i + 1] - 1 for i in range(n_sec - 1)] + [n_pages]
    return [
        {
            "header": sections[i]["header"],
            "footer": sections[i]["footer"],
            "from_page": from_pages[i],
            "to_page": to_pages[i],
            **({"watermark": sections[i]["watermark"]} if "watermark" in sections[i] else {}),
        }
        for i in range(n_sec)
    ]


def _generate(report: _Report) -> str:
    geo = report.page.geometry()
    from .page import check_page_writable
    check_page_writable(geo)
    fmt = report.doc_defaults
    # per-element widths (#291): the style's, else the option's; None keeps
    # each block's default, "content" (R)
    from .config import _opt as _get_opt
    from .element_style import check_block_width

    doc_title_width = check_block_width(
        fmt.title_width if fmt.title_width is not None else _get_opt("title_width"),
        "title_width")
    doc_footnote_width = check_block_width(
        fmt.footnote_width if fmt.footnote_width is not None else _get_opt("footnote_width"),
        "footnote_width")
    writable = geo["width_twips"] - geo["margin_left_twips"] - geo["margin_right_twips"]
    header_dist = geo["header_dist_twips"]
    footer_dist = geo["footer_dist_twips"]

    total_pages = len(report.pages)
    doc_colors = R.collect_report_colors(report)
    color_table_str = R.build_color_table_rtf(doc_colors)
    color_index_map = R.build_color_index_map(doc_colors)

    # Fonts (R #293, fonts per script slot): the declared table plus any an
    # element asked for, each entry a family under its slot's charset
    # (font_lang); the map carries the run words a default names.
    from . import _fonts as F
    from .config import _opt

    font_lang = _check_font_lang(
        report.font_lang if report.font_lang is not None else _opt("font_lang"))
    specs = list(report.font_table) if report.font_table else [report.doc_defaults.font]
    doc_fonts = F.collect_fonts(specs, _collect_fonts(report), font_lang)
    font_index_map = F.font_map(doc_fonts, specs[0], font_lang)
    # the document's font, the watermark's when it names none (R primary_font)
    primary_font = specs[0]
    if isinstance(primary_font, dict) and "name" in primary_font:
        primary_font = primary_font["name"]

    orientation_cmd = r"\landscape" if geo["orientation"] == "landscape" else ""
    lines: list[str] = [
        F.header_rtf(C.RTF_HEADER_OPEN, font_index_map),
        F.font_table_rtf(doc_fonts, font_index_map.charsets["east_asian"]),
        color_table_str,
        F.stylesheet_rtf(font_index_map, f"\\fs{int(fmt.font_size_half_points)}"),
        C.PAGE_SETTINGS_TEMPLATE.format(
            width_twips=geo["width_twips"],
            height_twips=geo["height_twips"],
            orientation_cmd=orientation_cmd,
            margin_left_twips=geo["margin_left_twips"],
            margin_right_twips=geo["margin_right_twips"],
            margin_top_twips=geo["margin_top_twips"],
            margin_bottom_twips=geo["margin_bottom_twips"],
            header_dist_twips=header_dist,
            footer_dist_twips=footer_dist,
            font_size_half_points=fmt.font_size_half_points,
        ),
    ]

    fhp = int(fmt.font_size_half_points)
    fs_cmd = f"\\fs{fhp}"
    doc_row_height = fmt.row_height_twips
    doc_pad_l = fmt.cell_padding_left_twips if fmt.cell_padding_left_twips is not None else C.DEFAULT_CELL_PADDING_LEFT_TWIPS
    doc_pad_r = fmt.cell_padding_right_twips if fmt.cell_padding_right_twips is not None else C.DEFAULT_CELL_PADDING_RIGHT_TWIPS
    # Top / bottom (R #125): the same chain; 0 writes nothing.
    doc_pad_t = fmt.cell_padding_top_twips if fmt.cell_padding_top_twips is not None else 0
    doc_pad_b = fmt.cell_padding_bottom_twips if fmt.cell_padding_bottom_twips is not None else 0
    doc_markup = resolve_markup(fmt.markup)
    title_format = _resolve_text_block_format(fmt.title_format, "text")
    footnote_format = _resolve_text_block_format(fmt.footnote_format, "text")

    resolved = _resolve_sections(report)
    prev_header = None
    prev_footer = None

    for rs_idx, rs in enumerate(resolved):
        pg_from = rs["from_page"]
        pg_to = rs["to_page"]

        cur_header = normalize_hf(rs["header"]) or prev_header
        prev_header = cur_header
        cur_footer = normalize_hf(rs["footer"]) or prev_footer
        prev_footer = cur_footer

        # The watermark rides in the header group, so it is resolved per
        # section: one the section names wins, else the document's.
        from .watermark import render_watermark_rtf

        watermark_rtf = render_watermark_rtf(
            rs["watermark"] if "watermark" in rs else report.watermark,
            geo["width_twips"], geo["height_twips"], default_font=primary_font)

        # A page's values for the {<column>} tokens its bands name: a band that
        # names one is written for each page, as a static {PAGE} is (R
        # `band_cols`, R/page_values.R).
        sec_cols = list(dict.fromkeys(
            nm for pg in report.pages[pg_from - 1:pg_to]
            for sg in pg["segments"] for nm in (_segment_values(sg) or {})))
        band_cols = list(dict.fromkeys(
            hf_column_tokens(cur_header, sec_cols) + hf_column_tokens(cur_footer, sec_cols)))

        def emit_preamble(pg_for_hf, cur_header=None, cur_footer=None,
                          watermark_rtf=watermark_rtf, band_cols=band_cols):
            lines.append(C.SECTION_DEFAULTS)
            lnd = r"\lndscpsxn" if geo["orientation"] == "landscape" else ""
            lines.append(
                r"\sbkpage" + lnd
                + r"\pgwsxn" + str(geo["width_twips"])
                + r"\pghsxn" + str(geo["height_twips"])
                + r"\marglsxn" + str(geo["margin_left_twips"])
                + r"\margrsxn" + str(geo["margin_right_twips"])
                + r"\margtsxn" + str(geo["margin_top_twips"])
                + r"\margbsxn" + str(geo["margin_bottom_twips"])
                + r"\headery" + str(header_dist)
                + r"\footery" + str(footer_dist)
            )
            vals = (_page_values_of(report.pages[pg_for_hf - 1]["segments"], band_cols,
                                    pg_for_hf) if band_cols else None)
            with page_values_context(vals):
                header_rtf = R.render_header_footer(
                    cur_header, writable, is_footer=False, current_page=pg_for_hf,
                    total_pages=total_pages, color_index_map=color_index_map,
                    font_half_points=fhp, doc_row_height=doc_row_height,
                    doc_pad_l=doc_pad_l, doc_pad_r=doc_pad_r, doc_markup=doc_markup,
                    font_index_map=font_index_map,
                    doc_pad_t=doc_pad_t, doc_pad_b=doc_pad_b)
                footer_rtf = R.render_header_footer(
                    cur_footer, writable, is_footer=True, current_page=pg_for_hf,
                    total_pages=total_pages, color_index_map=color_index_map,
                    font_half_points=fhp, doc_row_height=doc_row_height,
                    doc_pad_l=doc_pad_l, doc_pad_r=doc_pad_r, doc_markup=doc_markup,
                    font_index_map=font_index_map,
                    doc_pad_t=doc_pad_t, doc_pad_b=doc_pad_b)
            # The watermark goes in even when there is no header text; then the
            # header group carries the shape and nothing else.  The document's
            # font is said at the band's start: a reader may not carry \deff
            # into a header or footer (LibreOffice draws one in its own default
            # font); a band's own font still comes after, on its cells.
            band_f = getattr(font_index_map, "default_cmd", "") or "\\f0"
            if header_rtf or watermark_rtf:
                lines.append(C.HEADER_WRAPPER.format(
                    content=watermark_rtf + band_f + fs_cmd + "".join(header_rtf)))
            if footer_rtf:
                lines.append(C.FOOTER_WRAPPER.format(
                    content=band_f + fs_cmd + "".join(footer_rtf)))

        from ._escape import uses_static_page_token

        needs_per_page = (uses_static_page_token(cur_header)
                          or uses_static_page_token(cur_footer) or bool(band_cols))
        sec_pages = list(range(pg_from, pg_to + 1))
        if not needs_per_page:
            emit_preamble(pg_from, cur_header, cur_footer)

        for sp_idx, p_idx in enumerate(sec_pages):
            page = report.pages[p_idx - 1]
            if needs_per_page:
                emit_preamble(p_idx, cur_header, cur_footer)

            # A page is the segments on it, top to bottom (R .render_page_segments()):
            # each a content with its title, footnote and the empty lines before
            # it; a page of one is drawn as it always was.
            for seg_idx, seg in enumerate(page["segments"]):
                # A segment fills the {<column>} tokens of its title and footnote
                # from its own content's values (R/page_values.R), not another's.
                with page_values_context(_segment_values(seg)):
                    if seg_idx > 0:
                        lines.append(C.FLOW_GAP)
                        lines.extend([C.FLOW_BLANK_LINE] * int(seg.get("space_before") or 0))
                    ct = seg.get("content")
                    content_w = R.content_width_twips(ct, writable)
                    calign = R.content_align(ct)
                    tf_valign = r"\clvertalt" + R._cell_vpad_cmd(doc_pad_t, doc_pad_b)
                    # Per-element width (#291): "content" (the default -- follow the
                    # body), "page", a fraction of the writable width, or twips.
                    # a content's own block border wins over the document's
                    title_st = _segment_block_style(report.title_style, seg.get("title_border"))
                    footnote_st = _segment_block_style(report.footnote_style,
                                                       seg.get("footnote_border"))
                    title_w = resolve_block_width(doc_title_width, content_w, writable)
                    footnote_w = resolve_block_width(doc_footnote_width, content_w, writable)

                    # Title.
                    if title_format == "text":
                        lines.extend(R.render_text_block_text(
                            seg.get("title"), is_footer=False, color_index_map=color_index_map,
                            markup=doc_markup, pad_l=doc_pad_l, pad_r=doc_pad_r,
                            style=title_st, font_half_points=fhp,
                            current_page=p_idx, total_pages=total_pages,
                            font_index_map=font_index_map))
                    else:
                        lines.extend(R.render_text_block_table(
                            seg.get("title"), title_w, False, fhp, doc_pad_l, doc_pad_r,
                            tf_valign, calign, color_index_map, doc_row_height, doc_markup,
                            style=title_st, current_page=p_idx, total_pages=total_pages,
                            font_index_map=font_index_map))

                    # Content.
                    if isinstance(ct, RtfTable):
                        lines.extend(R.render_rtftable(
                            ct, writable, fhp, color_index_map,
                            doc_row_height=doc_row_height, doc_pad_l=doc_pad_l,
                            doc_pad_r=doc_pad_r, doc_markup=doc_markup,
                            font_index_map=font_index_map,
                            doc_pad_t=doc_pad_t, doc_pad_b=doc_pad_b))
                    elif isinstance(ct, Figure):
                        lines.append(R.render_rtfplot(ct, writable))

                    # Footnote: the page footer's mechanism, as a table of its own
                    # (#296).  footnote_format = "text" switches to plain paragraphs.
                    if footnote_format == "text":
                        lines.extend(R.render_text_block_text(
                            footnote_rows(seg.get("footnote"), footnote_st.get("align", "left"), "text"),
                            is_footer=True, color_index_map=color_index_map,
                            markup=doc_markup, pad_l=doc_pad_l, pad_r=doc_pad_r,
                            style=footnote_st, font_half_points=fhp,
                            current_page=p_idx, total_pages=total_pages,
                            font_index_map=font_index_map))
                    else:
                        fn_rtf = R.render_header_footer(
                            footnote_hf(seg.get("footnote"), footnote_st, footnote_w),
                            footnote_w, is_footer=True, current_page=p_idx,
                            total_pages=total_pages, color_index_map=color_index_map,
                            font_half_points=fhp, doc_row_height=doc_row_height,
                            doc_pad_l=doc_pad_l, doc_pad_r=doc_pad_r, doc_markup=doc_markup,
                            font_index_map=font_index_map,
                            doc_pad_t=doc_pad_t, doc_pad_b=doc_pad_b, table_align=calign)
                        # An INDEPENDENT table: RTF merges consecutive \trowd runs that
                        # no paragraph separates, so without this the footnote would
                        # still be the body table wearing different \cellx values --
                        # and could not carry a width of its own.  \fs2 keeps the
                        # separating paragraph from adding visible space.
                        if fn_rtf:
                            lines.append(C.FLOW_GAP)
                            lines.extend(fn_rtf)

            is_last_in_section = sp_idx == len(sec_pages) - 1
            is_last_section = rs_idx == len(resolved) - 1
            if not is_last_in_section:
                if needs_per_page:
                    lines.extend([C.TABLE_END, C.SECTION_BREAK])
                else:
                    lines.append(C.PAGE_BREAK)
            elif not is_last_section:
                lines.extend([C.TABLE_END, C.SECTION_BREAK])
            else:
                lines.append(C.TABLE_END)

    lines.append(C.DOCUMENT_CLOSE)
    return "\n".join(lines) + "\n"


def _esc(text: str) -> str:
    from ._escape import escape

    return escape(text)

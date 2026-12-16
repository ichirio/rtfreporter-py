"""Assemble several rendered RTF files into one deliverable with a TOC.

Ported from ``R/assemble_rtf.R`` and ``R/assemble_spec.R``.  Concatenates
RTF files produced by :func:`~rtfreporter.generate_rtfreport` into a single
document -- the font / colour tables and page setup come from the **first**
input -- optionally prefixed by a cover page and a clickable Table of Contents
with per-file bookmarks and ``PAGEREF`` page numbers.

The document header (fonts, colours, geometry) is taken from file 1; each input
becomes one or more ``\\sect`` sections of the output.

.. note::
   The ``toc="auto"`` title extraction parses the **rendered title format**
   (the first centred-bold paragraph of a page), so :func:`_extract_first_title`
   is kept in sync with how :mod:`rtfreporter.render` emits a title block
   (``\\pard\\qc\\li0\\ri0 \\b TITLE\\b0 \\par``).
"""

from __future__ import annotations

import csv
import inspect
import math
import numbers
import os
import re
from dataclasses import dataclass

from ._escape import rtf_unicode_decode, rtf_unicode_escape
from ._rtext import as_list, is_vector, match_arg
from .config import _UNSET, _resolve

# -- TOC entries (the internal list a table of contents becomes) -------------


@dataclass
class TocHeading:
    """A TOC section heading (no link, no page number)."""

    label: str
    level: int = 1


@dataclass
class TocEntry:
    """A clickable TOC entry pointing at one input file."""

    label: str
    file: object = None
    level: int = 2
    number: str | None = None


def _check_toc_level(level, max: int, what: str) -> int:
    """A TOC level: a whole number from 1 to `max` (a heading 2, an entry 3;
    R ``.check_toc_level()``)."""
    ok = (not isinstance(level, bool) and isinstance(level, numbers.Real)
          and level == level and level not in (float("inf"), float("-inf"))
          and level == round(level) and 1 <= level <= max)
    if not ok:
        raise ValueError(f"A TOC {what}'s `level` must be a whole number from 1 to {max}.")
    return int(level)


def _toc_heading(label: str, level: int = 1) -> TocHeading:
    return TocHeading(label=str(label), level=_check_toc_level(level, 2, "heading"))


def _toc_entry(label: str, file=None, level: int = 2, number=None) -> TocEntry:
    """``number``: the "Table N" the file's title reader found, for the
    hanging style's split of the label (R ``.toc_entry()``)."""
    if label is None or (isinstance(label, (list, tuple)) and len(label) != 1) or (
            isinstance(label, float) and label != label):
        raise ValueError("A TOC entry's `label` must be a single string, not NA.")
    if isinstance(label, (list, tuple)):
        label = label[0]
    level = _check_toc_level(level, 3, "entry")
    return TocEntry(label=str(label), file=file, level=level, number=number)


# -- RTF post-processing helpers ---------------------------------------------


def _rtf_drop_close(lines: list[str]) -> list[str]:
    """Strip the closing RTF ``}`` (and trailing blank lines) from ``lines``."""
    n = len(lines)
    while n > 0 and not lines[n - 1].strip():
        n -= 1
    if n > 0 and lines[n - 1].strip() == "}":
        return lines[: n - 1] + lines[n:]
    return lines


def _rtf_extract_section_content(lines: list[str]) -> list[str]:
    """Lines from the first ``\\sectd`` (inclusive) with the closing ``}`` removed."""
    for i, ln in enumerate(lines):
        if ln.strip() == "\\sectd":
            return _rtf_drop_close(lines[i:])
    raise ValueError(
        "No \\sectd found in RTF file. Only rtfreporter-generated files are supported."
    )


def _sanitize_bookmark(x: str) -> str:
    """Sanitise a string into a valid RTF bookmark name."""
    s = re.sub(r"\.rtf$", "", os.path.basename(str(x)), flags=re.IGNORECASE)
    s = re.sub(r"[^A-Za-z0-9_]", "_", s)
    s = re.sub(r"_+", "_", s)
    s = re.sub(r"^_|_$", "", s)
    s = s[:32]
    return s if re.match(r"^[A-Za-z]", s) else f"bk_{s}"


_PREAMBLE_RE = re.compile(
    r"^\\(sbkpage|pgwsxn|pghsxn|marglsxn|margrsxn|margtsxn|margbsxn|lndscpsxn|"
    r"pgnrestart|pgndec|pgnlcrm|headery|footery)"
)


def _insert_bookmark(content: list[str], bookmark_name: str,
                     outline_label: str | None = None, outline_level: int = 0) -> list[str]:
    """Inject a bookmark (and optional invisible outline label) into a section."""
    sectd_idx = next((i for i, ln in enumerate(content) if ln.strip() == "\\sectd"), None)
    if sectd_idx is None:
        return content
    insert_after = sectd_idx
    i = sectd_idx + 1
    while i < len(content):
        line = content[i].strip()
        is_preamble = (
            _PREAMBLE_RE.match(line)
            or line.startswith("{\\header")
            or line.startswith("{\\footer")
        )
        if not is_preamble:
            break
        insert_after = i
        i += 1

    inserts = [f"{{\\*\\bkmkstart {bookmark_name}}}{{\\*\\bkmkend {bookmark_name}}}"]
    if outline_label:
        inserts.append(
            f"{{\\pard\\plain\\cf2\\fs2\\sl1\\slmult0\\sa0\\sb0"
            f"\\outlinelevel{int(outline_level)} {_toc_escape(outline_label)}\\par}}"
        )
    return content[: insert_after + 1] + inserts + content[insert_after + 1 :]


_PAGE_BREAK_RE = re.compile(r"\\page(?![a-zA-Z])")


def _count_rtf_pages(lines: list[str]) -> int:
    """Count the rendered pages of an RTF file's lines.

    Two things start a new page, and a file mixes them: ``\\sbkpage`` (a
    section break; one per ``rtf_section``, NOT one per rendered page) and
    ``\\page`` (a plain break between the sub-pages inside one section).  So
    the count is one page for the first section, plus one per further section
    start, plus one per in-section break.  Counting ``\\sbkpage`` alone
    reported 1 for any single-section file however long (#401).

    ``\\page`` is matched only when the control word ends there, so
    ``\\pagebb`` and friends cannot be mistaken for a break.
    """
    txt = "\n".join(lines)
    sections = txt.count("\\sbkpage")
    breaks = len(_PAGE_BREAK_RE.findall(txt))
    if sections == 0 and breaks == 0:
        return 0
    return max(sections, 1) + breaks


_NUMPAGES_CACHE_RE = re.compile(r"(\{\\field\{\\\*\\fldinst NUMPAGES\}\{\\fldrslt )[^{}]*(\}\})")


def _retotal_numpages(lines: list[str], total_pages: int | None) -> list[str]:
    """Point every NUMPAGES cache at the assembled document's page count (#415).

    ``{AUTO_TOTAL_PAGES}`` bakes the count of the document being written, so
    each input arrives claiming its own old total while sitting in a book of a
    different length.  Word recalculates header/footer fields during layout
    and so shows the right number anyway; what this fixes is the file as
    written -- for readers that display the cached result, for anything that
    parses rather than renders, and for a body-placed total.  Only the cached
    RESULT is rewritten; the field instruction is untouched.
    """
    if total_pages is None:
        return lines
    repl = r"\g<1>" + str(int(total_pages)) + r"\g<2>"
    return [_NUMPAGES_CACHE_RE.sub(repl, ln) for ln in lines]


def _toc_escape(x) -> str:
    """RTF-escape plain text (no markup, no token replacement)."""
    if x is None:
        return ""
    out = []
    for ch in str(x):
        cp = ord(ch)
        if ch == "\\":
            out.append("\\\\")
        elif ch == "{":
            out.append("\\{")
        elif ch == "}":
            out.append("\\}")
        elif cp > 127:
            out.append(rtf_unicode_escape(cp))
        else:
            out.append(ch)
    return "".join(out)


_TITLE_RE = re.compile(r"\\qc\\li[0-9]+\\ri[0-9]+\s+\\b\s+(.+?)\\b0")


def _rtf_unescape(text: str) -> str:
    """Reverse the RTF escaping applied to a title cell."""
    # \uNNNN? -> the character (signed or not, a surrogate pair one
    # character); a no-break space reads as a space.  Then the literal brace
    # / backslash escapes.
    text = rtf_unicode_decode(text).replace("\u00a0", " ")
    text = text.replace("\\{", "{").replace("\\}", "}").replace("\\\\", "\\")
    return text.strip()


def _title_cells(lines: list[str]) -> list[str]:
    """Every centred-bold title cell before the first body table row / figure.

    The running header/footer bands are themselves rendered as ``{\\header ...}``
    / ``{\\footer ...}`` table lines, so they are skipped; scanning stops at the
    first body table row (a line beginning with ``\\trowd``) or a figure.
    """
    out: list[str] = []
    for ln in lines[:200]:
        s = ln.strip()
        if s.startswith("{\\header") or s.startswith("{\\footer"):
            continue
        if s.startswith("\\trowd") or "\\pict" in ln:
            break
        m = _TITLE_RE.search(ln)
        if m and m.group(1).strip():
            out.append(_rtf_unescape(m.group(1)))
    return out


def _extract_first_title(lines: list[str]) -> str | None:
    """The first centred-bold title of a rendered page (or ``None``)."""
    cells = _title_cells(lines)
    return cells[0] if cells else None


# -- TOC normalisation --------------------------------------------------------


def _read_lines(path: str) -> list[str]:
    """The file's lines as R's ``readLines()`` gives them: the newline that
    ends the last line does not start another, empty one."""
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    lines = text.split("\n")
    if text.endswith("\n"):
        lines.pop()
    return lines


def _normalize_toc(toc, input_files: list[str]) -> list[dict] | None:
    """Normalise ``toc`` into a uniform list of entry dicts."""
    if toc is None:
        return None

    # A table of contents as a table (file, label, heading, level)
    if _is_toc_table(toc):
        toc = _spec_to_toc(toc)

    if isinstance(toc, str) and toc == "auto":
        out = []
        for i, f in enumerate(input_files):
            info = _rtf_table_label(f)
            out.append({"label": info["label"], "level": 1, "file_idx": i,
                        "type": "entry", "number": _toc_number_of(info["table"])})
        return out

    # (one string other than "auto" is a list of one label, as R's character
    # vector of length 1)
    if isinstance(toc, str):
        toc = [toc]
    elif is_vector(toc):  # an array, a Series, an Index: R's vector
        toc = as_list(toc)
    if isinstance(toc, (list, tuple)) and all(t is None or isinstance(t, str) for t in toc):
        if len(toc) != len(input_files):
            raise ValueError(
                "`toc` must be a list of labels the same length as `input_files`.")
        if any(t is None for t in toc):
            raise ValueError("`toc` labels must not be None.")
        return [
            {"label": t, "level": 1, "file_idx": i, "type": "entry"}
            for i, t in enumerate(toc)
        ]

    if isinstance(toc, (list, tuple)):
        used: list[int] = []

        def next_free():
            for j in range(len(input_files)):
                if j not in used:
                    return j
            return None

        out = []
        for e in toc:
            if isinstance(e, TocHeading):
                out.append({"label": e.label, "level": e.level,
                            "file_idx": None, "type": "heading"})
            elif isinstance(e, TocEntry):
                if e.file is None:
                    fi = next_free()
                elif isinstance(e.file, int):
                    fi = e.file
                elif isinstance(e.file, str):
                    # (one file however it is spelled: relative / absolute, \ or /)
                    def norm(p):
                        return os.path.realpath(p).replace("\\", "/")

                    normed = [norm(p) for p in input_files]
                    if e.file in input_files:
                        fi = input_files.index(e.file)
                    elif norm(e.file) in normed:
                        fi = normed.index(norm(e.file))
                    else:
                        raise ValueError(
                            f"`toc`: file '{e.file}' is not in `input_files`."
                        )
                else:
                    raise TypeError("`toc`: `file` must be a path or integer index.")
                if fi is None or fi < 0 or fi >= len(input_files):
                    raise ValueError("`toc`: file index out of range.")
                used.append(fi)
                out.append({"label": e.label, "level": e.level,
                            "file_idx": fi, "type": "entry", "number": e.number})
            else:
                raise TypeError(
                    '`toc` must be "auto", a list of labels, a table (rows with the keys '
                    "file, label, heading, level) or the path of one (.xlsx / .csv)."
                )
        return out

    raise TypeError(
        '`toc` must be None, "auto", a list of labels, a table (rows with the keys '
        "file, label, heading, level) or the path of one (.xlsx / .csv)."
    )


# -- Cover / TOC rendering ----------------------------------------------------


# The cover and TOC sections' page: landscape letter with 0.75 in left and
# right margins (R #1112).  Its text width, 13680 twips, is where the TOC's
# page numbers end (R #967).
_TOC_PAGE_W = 15840
_TOC_PAGE_H = 12240
_TOC_MARGIN_LR = 1080
_TOC_TEXT_W = _TOC_PAGE_W - 2 * _TOC_MARGIN_LR
_TOC_PAGE_LINES = [
    f"\\pgwsxn{_TOC_PAGE_W}\\pghsxn{_TOC_PAGE_H}",
    f"\\marglsxn{_TOC_MARGIN_LR}\\margrsxn{_TOC_MARGIN_LR}\\margtsxn1296\\margbsxn1296",
]


_COVER_FIELDS = ("title", "subtitle", "date", "version", "meta")


def _check_cover(cover) -> None:
    """``cover``: ``None`` or a dict of the fields title, subtitle, date,
    version (each one string, or ``None``) and meta (strings) (R
    ``.check_assemble_args()``)."""
    if cover is None:
        return
    if not isinstance(cover, dict) or not all(k in _COVER_FIELDS for k in cover):
        raise ValueError("`cover` must be None or a dict with the keys title, subtitle, "
                         "date, version and meta.")
    for f in _COVER_FIELDS[:4]:
        v = cover.get(f)
        if v is not None and isinstance(v, (list, tuple, dict, set)):
            raise ValueError(f"`cover.{f}` must be a single string.")
    meta = cover.get("meta")
    if meta is not None and (isinstance(meta, dict) or (
            isinstance(meta, (list, tuple))
            and any(isinstance(m, (list, tuple, dict, set)) for m in meta))):
        raise ValueError("`cover.meta` must be a character vector (a list of strings).")


def _build_cover_section(cover: dict) -> list[str]:
    blocks = [
        "\\sectd\\sbkpage\\lndscpsxn",
        *_TOC_PAGE_LINES,
        "{\\pard\\fs18\\par}{\\pard\\fs18\\par}{\\pard\\fs18\\par}",
    ]
    if cover.get("title"):
        blocks += [f"{{\\pard\\qc\\b\\fs44 {_toc_escape(cover['title'])}\\par}}",
                   "{\\pard\\fs18\\par}"]
    if cover.get("subtitle"):
        blocks += [f"{{\\pard\\qc\\fs28 {_toc_escape(cover['subtitle'])}\\par}}",
                   "{\\pard\\fs18\\par}"]
    if cover.get("date"):
        blocks.append(f"{{\\pard\\qc\\fs22 {_toc_escape(cover['date'])}\\par}}")
    if cover.get("version"):
        blocks.append(f"{{\\pard\\qc\\fs22 {_toc_escape(cover['version'])}\\par}}")
    meta = cover.get("meta")
    if isinstance(meta, str):
        meta = [meta]
    if meta:
        blocks.append("{\\pard\\fs18\\par}")
        for line in meta:
            if line is None or (isinstance(line, float) and line != line):
                continue
            blocks.append(f"{{\\pard\\qc\\fs20 {_toc_escape(line)}\\par}}")
    return blocks


def _toc_indent_for_level(level: int, indent: int = 0) -> int:
    """A level's left indent: ``indent`` twips per level below 1; 0 by
    default, every level flush left (R #1068)."""
    return int(indent) * (max(1, int(level)) - 1)


# -- The TOC's text styles (assemble_rtf(toc_style=)) --------------------------

# Today's sizes: the title 14 pt bold, a heading 11 pt bold, an entry 10 pt,
# and the blank line below the title 9 pt (``gap``, a size only); ``indent``,
# the twips each level is indented more than the one above it, 0 (R #972, #1068).
_TOC_STYLE_DEFAULT = {
    "title": {"size": 14.0, "bold": True},
    "heading": {"size": 11.0, "bold": True},
    "entry": {"size": 10.0, "bold": False, "hanging": False},
    "gap": {"size": 9.0},
    "indent": 0,
}


def _toc_hp(item: dict) -> int:
    """A style item's size in half-points (the ``\\fs`` unit)."""
    return int(round(item["size"] * 2))


def _toc_hanging(item: dict) -> int:
    """An entry's hanging indent in twips: 0 when off, 720 for ``True``, else
    the number of twips given."""
    h = item.get("hanging")
    if h is True:
        return 720
    if isinstance(h, numbers.Real) and not isinstance(h, bool):
        return int(h)
    return 0


def _is_number(v) -> bool:
    return isinstance(v, numbers.Real) and not isinstance(v, bool)


def _toc_style(x=None, where: str = "toc_style") -> dict:
    """``toc_style`` (``None``, or a dict of ``{"size": , "bold": }`` by title /
    heading / entry / gap, and ``indent``: a whole number of twips >= 0) merged
    over the defaults, key by key; anything else an error."""
    out = {k: (dict(v) if isinstance(v, dict) else v) for k, v in _TOC_STYLE_DEFAULT.items()}
    if x is None:
        return out
    keys = list(out)
    if not isinstance(x, dict):
        raise ValueError(
            f"`{where}` must be None or a dict with the keys {', '.join(keys)}, "
            'e.g. {"title": {"size": 12}}.'
        )
    bad = [k for k in x if k not in keys]
    if bad:
        raise ValueError(
            f"`{where}` has unknown key(s) " + ", ".join(f"'{b}'" for b in bad)
            + f"; the keys are {', '.join(keys)}."
        )
    for k, v in x.items():
        w = f"`{where}.{k}`"
        if k == "indent":
            if (not _is_number(v) or v != v or v in (float("inf"), float("-inf"))
                    or v < 0 or v != round(v)):
                raise ValueError(
                    f"{w} must be a whole number of twips >= 0, the indent of each "
                    "level below level 1 (0, the default, puts every level flush "
                    "left; 600 indents each level 600 twips more)."
                )
            out["indent"] = int(v)
            continue
        fields = list(out[k])
        if not isinstance(v, dict):
            raise ValueError(
                f"{w} must be a dict with {' and '.join(fields)}, "
                'e.g. {"size": 12}.'
            )
        if v.get("hanging") is not None:
            hg = v["hanging"]
            ok = isinstance(hg, bool) or (
                _is_number(hg) and hg == hg and abs(hg) != float("inf")
                and hg > 0 and hg == round(hg))
            if not ok:
                raise ValueError(
                    f"`{where}.{k}.hanging` must be True, False or a positive "
                    "whole number of twips (720 is True)."
                )
            out[k]["hanging"] = hg if isinstance(hg, bool) else int(hg)
        badf = [f for f in v if f not in fields]
        if badf:
            raise ValueError(
                f"{w} has unknown key(s) " + ", ".join(f"'{b}'" for b in badf)
                + f"; it takes {', '.join(fields)}."
            )
        if v.get("size") is not None:
            sz = v["size"]
            if (not _is_number(sz) or sz != sz or abs(sz) == float("inf")
                    or sz <= 0 or sz * 2 != round(sz * 2)):
                raise ValueError(
                    f"`{where}.{k}.size` must be a positive number of points, "
                    "whole or half (10, 10.5)."
                )
            out[k]["size"] = float(sz)
        if v.get("bold") is not None:
            if not isinstance(v["bold"], bool):
                raise ValueError(f"`{where}.{k}.bold` must be True or False.")
            out[k]["bold"] = v["bold"]
    return out


def _toc_char_cmd(item: dict) -> str:
    """The control words of a styled paragraph: ``\\b`` (when bold) and ``\\fs<n>``."""
    return ("\\b" if item.get("bold") is True else "") + f"\\fs{_toc_hp(item)}"


# -- The TOC's title -----------------------------------------------------------


def _check_toc_title(toc_title) -> None:
    """``toc_title``: one string, or one string named l / c / r (a header
    cell's name) for its alignment."""
    if isinstance(toc_title, dict):
        if len(toc_title) != 1 or not all(isinstance(v, str) for v in toc_title.values()):
            raise ValueError("`toc_title` must be a single string.")
        bad = [k for k in toc_title if k not in ("l", "c", "r")]
        if bad:
            raise ValueError(
                "`assemble_rtf()` row 1: a cell may only be named l, c or r "
                "(left, centre, right); got " + ", ".join(f"'{b}'" for b in bad)
                + '.  e.g. {"l": "Protocol"}.'
            )
        return
    if not isinstance(toc_title, str):
        raise ValueError("`toc_title` must be a single string.")


def _toc_title_align(toc_title) -> str:
    """The title's alignment: named l / c / r as a header cell is; centred
    when unnamed."""
    name = next(iter(toc_title), "c") if isinstance(toc_title, dict) else "c"
    return {"l": "\\ql", "r": "\\qr"}.get(name, "\\qc")


def _toc_title_rtf(toc_title) -> str:
    """The TOC title as RTF text, filled as a page's title is: a newline
    becomes a line break, and the tokens are filled (the session's own, the
    run tokens, ``{AUTO_PAGE}`` ...).  The page tokens that need a page
    (``{PAGE}``, ``{TOTAL_PAGES}``) are not: the title is on no page of its
    own.  A heading's text is filled the same way."""
    from ._escape import escape, substitute_page_tokens
    from ._run_tokens import run_context

    if isinstance(toc_title, dict):
        toc_title = next(iter(toc_title.values()))
    with run_context():
        return substitute_page_tokens(escape(toc_title))


_TITLE_LINE_RE = re.compile(r"(?<!\\)(?:\\\\)*\\line(?![A-Za-z])")


def _toc_title_lines(title_rtf: str) -> int:
    """The lines a rendered TOC title takes: one, and one more per line break
    (a ``\\line`` that is not an escaped backslash followed by "line")."""
    return 1 + len(_TITLE_LINE_RE.findall(title_rtf))


# -- Where the TOC's entries fall on its pages ---------------------------------


def _toc_entry_ri(hp: int, digits: int = 4) -> int:
    """An entry's right indent in twips: room for the page number (at least
    4 digits) and 2 characters more, Courier New 0.6 em at ``hp`` half-points
    (R #1056)."""
    char = 0.6 * hp * 10
    return int(round((max(4, digits) + 2) * char))


_TOC_SPLIT_RE = re.compile(r"^((?:Table|Figure|Listing)\s+[0-9][0-9A-Za-z.-]*)\s+(\S.*)$")


def _toc_split_label(label, number=None) -> tuple[str, str] | None:
    """A label as a number and a title, for the hanging style, or ``None`` when
    it does not split.  ``number`` is what the file's title reader found: the
    label splits after it when it starts with it.  Else a label that starts
    with Table, Figure or Listing and a number splits after the number.  The
    title is what follows, without the spaces before it, and is not empty."""
    if label is None:
        return None
    if isinstance(number, str) and number and label.startswith(number):
        rest = label[len(number):]
        if re.match(r"^\s+\S", rest):
            return number, re.sub(r"^\s+", "", rest)
    m = _TOC_SPLIT_RE.match(label)
    if not m:
        return None
    return m.group(1), m.group(2)


def _toc_font_em(lines: list[str]) -> float:
    """The width of a character of the TOC's font in ems, for the hanging
    style's number column: 0.6 for Courier New (or Courier), exact; 0.75 for
    any other font, a generous estimate.  The font is the document's: that of
    the first input's ``\\deff``."""
    head = " ".join(lines[:20])
    m = re.search(r"\\deff([0-9]+)", head)
    f = m.group(1) if m else "0"
    m = re.search(r"\{\\f" + f + r"(?![0-9])[^ ;}]* ([^;}]*);", head)
    if m and m.group(1).strip(" \t\r\n").startswith("Courier"):
        return 0.6
    return 0.75


def _toc_hang(toc_entries, item: dict, em: float = 0.6) -> int:
    """The hanging indent of the TOC's entries in twips: 0 when off; a number
    of twips when given; for ``True`` the widest number of the entries that
    split at ``em`` ems a character, and a gap of 1 em, at the entry size; 720
    when no entry splits."""
    h = _toc_hanging(item)
    if item.get("hanging") is not True:
        return h
    nums = []
    for e in toc_entries:
        if e["type"] == "heading":
            continue
        sp = _toc_split_label(e["label"], e.get("number"))
        if sp is not None:
            nums.append(sp[0])
    if not nums:
        return 720
    pt = item["size"]
    return int(math.ceil(max(len(n) for n in nums) * em * pt * 20 + pt * 20))


def _toc_label_lines(label, level: int, hp: int, hang: int = 0, ri: int = 720,
                     indent: int = 0) -> int:
    """The lines a label takes at ``hp`` half-points: it wraps at Courier New's
    width beside its level's indent and the page-number column (``ri`` twips);
    the lines after the first have ``hang`` twips less width."""
    from .text_width import _char_width_in

    char = _char_width_in("courier_new", 10) * 1440  # a 10 pt character, twips
    width = _TOC_TEXT_W - _toc_indent_for_level(level, indent) - ri
    n_chars = len(label or "")
    n = max(1, math.ceil(n_chars * char * hp / 20 / width))
    if hang > 0 and n > 1:
        first = math.floor(width * 20 / (char * hp))
        rest = max(1, math.floor((width - hang) * 20 / (char * hp)))
        n = max(n, 1 + math.ceil(max(0, n_chars - first) / rest))
    return n


def _toc_entry_pages(toc_entries, title_lines: int = 1, style: dict | None = None,
                     em: float = 0.6) -> list[int]:
    """The TOC page each entry goes on (R #767).  The TOC section is landscape
    Letter with 0.9" top / bottom margins: 9648 twips to write in.  A line is
    taken as 1.15 x its font size, a label wraps at Courier New's width beside
    its indent and page number, and a page is filled to 90% only, so the page
    breaks are the TOC's own (``\\pagebb``) and its page count is known for the
    cached page numbers.  A heading last on a page goes over with what it
    heads."""
    if style is None:
        style = _toc_style(None)
    if not toc_entries:
        return []
    room = 0.9 * (12240 - 2 * 1296)

    def line(hp):
        return 1.15 * hp * 10  # half-points -> twips

    used = title_lines * line(_toc_hp(style["title"])) + line(_toc_hp(style["gap"]))
    page = 1
    out = [0] * len(toc_entries)
    hang_all = _toc_hang(toc_entries, style["entry"], em)
    for i, e in enumerate(toc_entries):
        is_head = e["type"] == "heading"
        hp = _toc_hp(style["heading"] if is_head else style["entry"])
        hang = 0 if is_head else hang_all
        ri = 720 if is_head else _toc_entry_ri(hp)
        sp = None
        if hang > 0 and style["entry"].get("hanging") is True:
            sp = _toc_split_label(e["label"], e.get("number"))
        if sp is not None:
            n = _toc_label_lines(sp[1], e["level"], hp, 0, ri + hang, style["indent"])
        else:
            n = _toc_label_lines(e["label"], e["level"], hp, hang, ri, style["indent"])
        h = n * line(hp)
        if used + h > room and used > 0:
            page += 1
            used = 0
        used += h
        out[i] = page
    for i in range(len(out) - 2, -1, -1):
        if toc_entries[i]["type"] == "heading" and out[i + 1] > out[i]:
            out[i] = out[i + 1]
    return out


def _build_toc_section(toc_entries, bookmarks, toc_title, toc_leader="dot",
                       entry_pages=None, title_rtf=None, toc_style=None,
                       em: float = 0.6) -> list[str]:
    """The TOC section.  It writes no page-number command: its pages carry on
    the document's one Arabic sequence (R #1049)."""
    if title_rtf is None:
        title_rtf = _toc_title_rtf(toc_title)
    style = _toc_style(toc_style)
    leader_cmd = "\\tldot" if toc_leader == "dot" else ""
    # The page numbers sit on a right tab at the right margin (R #967).
    tab_pos = _TOC_TEXT_W
    # A long label wraps before the page-number column; \keep: an entry is
    # never split across two pages (R #1056).
    digits = len(str(max(entry_pages))) if entry_pages else 1
    ri_cmd = f"\\ri{_toc_entry_ri(_toc_hp(style['entry']), digits)}\\keep"
    lines = [
        "\\sectd\\sbkpage\\lndscpsxn",
        *_TOC_PAGE_LINES,
        f"{{\\pard{_toc_title_align(toc_title)}{_toc_char_cmd(style['title'])} {title_rtf}\\par}}",
        f"{{\\pard{_toc_char_cmd(style['gap'])}\\par}}",
    ]
    on_page = _toc_entry_pages(toc_entries, _toc_title_lines(title_rtf), style, em)
    # The hanging style: one hang for every entry
    hang_all = _toc_hang(toc_entries, style["entry"], em)
    for k, e in enumerate(toc_entries):
        indent = _toc_indent_for_level(e["level"], style["indent"])
        indent_cmd = f"\\li{indent}" if indent > 0 else ""
        is_head = e["type"] == "heading"
        hang = 0 if is_head else hang_all
        if hang > 0:
            indent_cmd = f"\\li{indent + hang}\\fi-{hang}"
        sp = None
        if hang > 0 and style["entry"].get("hanging") is True:
            sp = _toc_split_label(e["label"], e.get("number"))
        # (the first entry of each later TOC page starts that page)
        if k > 0 and on_page[k] > on_page[k - 1]:
            indent_cmd = "\\pagebb" + indent_cmd
        if is_head:
            lines.append(
                f"{{\\pard{indent_cmd}{_toc_char_cmd(style['heading'])} "
                f"{_toc_title_rtf(e['label'])}\\par}}"
            )
            continue
        bm = bookmarks[e["file_idx"]]
        txt = _toc_escape(e["label"])
        tabs = ""
        if sp is not None:
            txt = f"{_toc_escape(sp[0])}\\tab {_toc_escape(sp[1])}"
            # one left stop, at the hang: where every wrapped line starts (R #1068)
            tabs = f"\\tx{indent + hang}"
        pg = 1
        if (entry_pages is not None and e["file_idx"] < len(entry_pages)
                and entry_pages[e["file_idx"]] is not None):
            pg = int(entry_pages[e["file_idx"]])
        lines.append(
            f"{{\\pard{indent_cmd}{ri_cmd}{_toc_char_cmd(style['entry'])}{tabs}"
            f"\\tqr{leader_cmd}\\tx{tab_pos} "
            f'{{\\field{{\\*\\fldinst HYPERLINK \\\\l "{bm}"}}'
            f"{{\\fldrslt {txt}}}}}"
            f"\\tab"
            f"{{\\field{{\\*\\fldinst PAGEREF {bm} \\\\h}}"
            f"{{\\fldrslt {pg}}}}}"
            f"\\par}}"
        )
    return lines


# -- assemble_rtf() -----------------------------------------------------------


def _fill_book_page_slots(lines, book_page, total_pages):
    """Fill every ``{BOOK_PAGE}`` slot with the compiled document's page number
    (R ``.fill_book_page_slots()``, #413)."""
    import re

    from . import _commands as C
    from ._escape import render_tokens

    book_page = str(book_page)
    if re.search(r"(?:^|[^A-Z_])\{(PAGE|TOTAL_PAGES)\}", book_page):
        raise ValueError(
            "`book_page` cannot use the static `{PAGE}` / `{TOTAL_PAGES}` tokens: "
            "the slot sits in one band shared by every page of a section, so a "
            "single substitution cannot give each page its own number.\n"
            "  Use `{AUTO_PAGE}` / `{AUTO_TOTAL_PAGES}`, which the reader "
            "resolves per page."
        )
    filled = render_tokens(book_page, current_page=None, total_pages=total_pages)
    return [line.replace(C.BOOK_PAGE_SLOT, filled) for line in lines]


def _check_assemble_args(output_file, overwrite, cover, toc_title, bookmark_prefix,
                         book_page) -> None:
    """The scalar arguments of assemble_rtf(): each one value of its kind
    (R ``.check_assemble_args()``)."""
    from ._rtext import check_flag

    # (not a path, None included -- an output_file left out: a TypeError)
    if not isinstance(output_file, (str, os.PathLike)):
        raise TypeError("`output_file` must be a single non-empty file path.")
    if not os.fspath(output_file):
        raise ValueError("`output_file` must be a single non-empty file path.")
    folder = os.path.dirname(os.fspath(output_file)) or "."
    if not os.path.isdir(folder):
        raise ValueError(f"The folder of `output_file` does not exist: {folder}")
    check_flag(overwrite, "overwrite")
    _check_toc_title(toc_title)
    if not isinstance(bookmark_prefix, str) or not re.fullmatch(r"[A-Za-z0-9_]*",
                                                                bookmark_prefix):
        raise ValueError("`bookmark_prefix` must be a single string of letters, digits "
                         "and `_`.")
    if book_page is not None and not isinstance(book_page, str):
        raise ValueError("`book_page` must be None or a single string.")
    _check_cover(cover)


def assemble_rtf(input_files=None, output_file=None, overwrite: bool = False,
                 cover: dict | None = None, toc=None,
                 toc_title: str | dict = "Table of Contents", toc_leader: str = "dot",
                 bookmark_prefix: str = "tfl_", book_page: str | None = None,
                 toc_style=_UNSET) -> str:
    """Assemble several rendered RTF files into one deliverable.

    Every page is numbered in one Arabic sequence from the assembled file's
    first page, and the total is the count of all its pages (R #1049): a
    cover is page 1, the table of contents comes next, then the inputs, with
    no restart.  The inputs' ``{AUTO_PAGE}`` / ``{AUTO_TOTAL_PAGES}``,
    ``book_page`` and the table of contents' page numbers follow it.

    Args:
        input_files: Paths to at least two RTF files (from
            :func:`~rtfreporter.generate_rtfreport`).  May be left out when
            ``toc`` is a table (or its path): the table's ``file`` column, in
            its order.
        output_file: Destination path for the assembled RTF (required).
        overwrite: When ``False`` (default), raise if ``output_file`` exists.
        cover: Optional cover-page dict (``title`` / ``subtitle`` / ``date`` /
            ``version`` / ``meta``).
        toc: ``None`` (no TOC), ``"auto"`` (extract each file's title), a list of
            one label per file, or -- for multi-level (chapter / table)
            layouts -- a **table**: one row per file, in order, as a list of
            dicts or a pandas / polars DataFrame, with ``file`` (the path),
            ``label`` (the entry text) and optionally ``heading`` (a heading
            printed above the row's entry whenever it changes; ``None`` =
            none), ``level`` (the entry's level, default 2; every level is printed
            flush left, R #1068) and ``order``.
            :func:`assemble_folder` makes one from a folder, ready to edit.
            The path of such a table (an ``.xlsx`` -- read with openpyxl,
            ``pip install rtfreporter[xlsx]`` -- or a ``.csv``, e.g. the one
            ``assemble_folder(spec_file=)`` wrote) works too.
        toc_title: The title of the TOC page, centred, in bold.  A newline in it
            is a line break, and the tokens are filled as in a page's title
            (the session's own, ``{DATETIME}``, ``{PROGRAM}``, ``{AUTO_PAGE}``
            ...; ``{PAGE}`` and ``{TOTAL_PAGES}`` are not, the title is on no
            page of its own).  A one-key dict named ``l`` / ``c`` / ``r``
            (``{"l": "Contents"}``) aligns it as a header cell is.
        toc_leader: ``"dot"`` (dotted leader) or ``"none"``.
        bookmark_prefix: Prefix for auto-generated bookmark names.
        toc_style: The size and boldness of the TOC's text and the indent of
            its levels: ``None`` (the built-in values; default the option
            ``toc_style``) or a dict with the keys ``title``, ``heading`` and
            ``entry``, each ``{"size": <points>, "bold": True/False}``, ``gap``
            (``{"size": }``: the blank line below the title) and ``indent``
            (twips per level below level 1; 0 puts every level flush left).
            It is merged over the built-in values key by key (title 14 pt
            bold, heading 11 pt bold, entry 10 pt, gap 9 pt).  ``entry`` also
            takes ``hanging``: ``False`` (default) writes an entry's wrapped
            lines at the indent of its first line; ``True`` lines them up
            where the title starts, after the number; a positive whole number
            of twips hangs them that far in.  Headings are not affected.  A
            TOC that does not fit one page goes on to the next, as many as it
            needs, and every page count follows it.
        book_page: Text for the compiled document's page number, put into every
            ``{BOOK_PAGE}`` slot the inputs reserved (R #413); ``None`` leaves
            the slots empty.  A deliverable bound into a book needs two page
            numbers, its own and the book's; it reserves the position with
            ``{BOOK_PAGE}`` in any band and renders it empty, and this fills it
            -- e.g. ``"Page {AUTO_PAGE} of {AUTO_TOTAL_PAGES}"``, where the
            total is the book's.  The static ``{PAGE}`` / ``{TOTAL_PAGES}``
            cannot be used: one band serves every page of a section.

    Returns:
        ``output_file``.
    """
    toc_leader = match_arg(toc_leader, ("dot", "none"), "toc_leader")
    _check_assemble_args(output_file, overwrite, cover, toc_title, bookmark_prefix,
                         book_page)
    output_file = os.fspath(output_file)
    toc_style = _toc_style(_resolve(toc_style, "toc_style"))

    # A table of contents given as a table, or as the path of one: its rows in
    # `order`, and its files when `input_files` is left out.
    # (any other file: _read_spec() says it must be .xlsx / .csv)
    if isinstance(toc, str) and toc != "auto" and (
            re.search(r"[.](xlsx|csv)$", toc, re.IGNORECASE) or os.path.exists(toc)
            or re.search(r"[.][A-Za-z]{2,5}$", toc)):
        if re.search(r"[.](xlsx|csv)$", toc, re.IGNORECASE) and not os.path.exists(toc):
            raise FileNotFoundError(f"`toc` file not found: {toc}")
        toc = _read_spec(toc)
    if _is_toc_table(toc):
        toc = _check_toc_table(toc)
        if input_files is None:
            input_files = [r["file"] for r in toc]
    if is_vector(input_files):
        input_files = as_list(input_files)
    if (not isinstance(input_files, list)
            or not all(f is None or isinstance(f, (str, os.PathLike)) for f in input_files)
            or len(input_files) < 2):
        raise ValueError("`input_files` must be a list of paths with at least 2 elements.")
    input_files = [f if f is None else os.fspath(f) for f in input_files]
    for f in input_files:
        if f is None or not os.path.exists(f):
            raise FileNotFoundError(f"Input file not found: {f}")
    if os.path.exists(output_file) and not overwrite:
        raise FileExistsError("`output_file` already exists. Set overwrite=True.")
    if os.path.realpath(output_file) in {os.path.realpath(f) for f in input_files}:
        raise ValueError("`output_file` is one of the `input_files`; writing it would "
                         "destroy that input.")

    toc_entries = _normalize_toc(toc, input_files)
    use_toc = toc_entries is not None
    use_cover = cover is not None

    bookmarks = [""] * len(input_files)
    file_outline_labels: list[str | None] = [None] * len(input_files)
    entry_pages = None
    title_rtf = None
    toc_em = 0.6
    toc_pages = 0
    if use_toc:
        bookmarks = [bookmark_prefix + _sanitize_bookmark(f) for f in input_files]
        # De-duplicate collisions by suffixing "_1", "_2", ...
        counts: dict[str, int] = {}
        for b in bookmarks:
            counts[b] = counts.get(b, 0) + 1
        for b, c in counts.items():
            if c > 1:
                idxs = [i for i, x in enumerate(bookmarks) if x == b]
                for k, i in enumerate(idxs, start=1):
                    bookmarks[i] = f"{b}_{k}"
        for e in toc_entries:
            if e["type"] == "entry" and e["file_idx"] is not None:
                if file_outline_labels[e["file_idx"]] is None:
                    file_outline_labels[e["file_idx"]] = e["label"]
        for i in range(len(file_outline_labels)):
            if file_outline_labels[i] is None:
                file_outline_labels[i] = re.sub(
                    r"\.rtf$", "", os.path.basename(input_files[i]), flags=re.IGNORECASE
                )

        # One page sequence from the first page, a cover and the TOC's own
        # pages included (R #815, #1049).  The TOC's pages are known from how
        # its entries wrap (R #767).
        title_rtf = _toc_title_rtf(toc_title)
        toc_em = _toc_font_em(_read_lines(input_files[0])[:20])
        toc_pages = max([1, *_toc_entry_pages(
            toc_entries, _toc_title_lines(title_rtf), toc_style, toc_em)])
        npages = [_count_rtf_pages(_read_lines(f)) for f in input_files]
        front = (1 if use_cover else 0) + toc_pages
        entry_pages = []
        cum = 0
        for k in range(len(input_files)):
            entry_pages.append(front + 1 + cum)
            cum += npages[k]

    # File 1: keep everything but the closing brace.
    body = _rtf_drop_close(_read_lines(input_files[0]))

    if use_toc or use_cover:
        sectd_idx = next((i for i, ln in enumerate(body) if ln.strip() == "\\sectd"), None)
        if sectd_idx is None:
            raise ValueError("File 1 has no \\sectd; cannot insert cover / TOC.")
        head_lines = body[:sectd_idx]
        tail_lines = body[sectd_idx:]

        front_matter: list[str] = []
        if use_cover:
            front_matter += _build_cover_section(cover)
        if use_toc:
            if front_matter:
                front_matter.append("\\sect")
            front_matter += _build_toc_section(
                toc_entries, bookmarks, toc_title, toc_leader=toc_leader,
                entry_pages=entry_pages, title_rtf=title_rtf, toc_style=toc_style,
                em=toc_em,
            )
        # No page-number command anywhere: the body runs on from the front
        # matter (R #1049).
        if use_toc:
            tail_lines = _insert_bookmark(tail_lines, bookmarks[0],
                                          outline_label=file_outline_labels[0])
        body = head_lines + front_matter + ["\\sect"] + tail_lines

    # Files 2..N.
    for i in range(1, len(input_files)):
        content = _rtf_extract_section_content(_read_lines(input_files[i]))
        if use_toc:
            content = _insert_bookmark(content, bookmarks[i],
                                       outline_label=file_outline_labels[i])
        body = body + ["\\sect"] + content

    # The assembled document's own page count, known only here.  Front matter
    # counts: a cover is one page, the TOC one more.  Then make every NUMPAGES
    # cache -- the inputs' own included -- agree with the book it now sits in.
    body_pages = sum(_count_rtf_pages(_read_lines(f)) for f in input_files)
    front_pages = (1 if use_cover else 0) + toc_pages
    book_pages = body_pages + front_pages
    if book_page is not None:
        body = _fill_book_page_slots(body, book_page, book_pages)
    body = _retotal_numpages(body, book_pages)

    body = body + ["}"]
    with open(output_file, "w", encoding="utf-8") as fh:
        # As R's writeLines(): every line, the last included, ends in a newline.
        fh.write("\n".join(body) + "\n")
    return output_file


# -- Spec / folder helpers ----------------------------------------------------


def _natural_order(strings: list[str]) -> list[int]:
    """Indices ordering ``strings`` so embedded numbers sort numerically."""
    def key(s):
        # R .natural_key(): a run of digits, without its leading zeros, after
        # its length (5 digits); compared as text, so a long run needs no int.
        parts = re.findall(r"[0-9]+|[^0-9]+", s)
        return "".join(
            f"{len(q):05d}{q}" if p.isdigit() and (q := re.sub(r"^0+(?=[0-9])", "", p)) else p
            for p in parts)

    return sorted(range(len(strings)), key=lambda i: key(strings[i]))


def _assemble_files(dir, pattern: str = r"\.rtf$", recursive: bool = False,
                    sort: bool = True) -> list[str]:
    if not os.path.isdir(dir):
        raise FileNotFoundError(f"Directory not found: {dir}")
    rx = re.compile(pattern, re.IGNORECASE)
    files = []
    if recursive:
        for root, _dirs, names in os.walk(dir):
            files += [os.path.join(root, n) for n in names if rx.search(n)]
    else:
        files = [os.path.join(dir, n) for n in sorted(os.listdir(dir)) if rx.search(n)]
    if sort and files:
        order = _natural_order([os.path.basename(f) for f in files])
        files = [files[i] for i in order]
    return files


_BRK = "\u0005"   # a line break inside a title row
_BSL = "\u0007"   # an escaped backslash, kept apart from the control words
_GONE = "\u0006"  # what a page token wrote in a label


def _rtf_label_text(x: str) -> str:
    """A title's RTF as the text of a label: what a page token wrote there is
    left out (a page number, a NUMPAGES field, the ``{BOOK_PAGE}`` slot), and
    a markup group keeps its text without its formatting (R
    ``.rtf_label_text()``)."""
    x = re.sub(r"(?<!\\)\{\\\*\\[A-Za-z]+\}", _GONE, x)
    x = re.sub(r"(?<!\\)\{\\field\{\\\*\\fldinst [^{}]*\}\{\\fldrslt [^{}]*\}\}", _GONE, x)
    x = re.sub(r"\\chpgn(?![A-Za-z]) ?", _GONE, x)
    group = re.compile(
        r"(?<!\\)\{\\[A-Za-z]+-?[0-9]* ?((?:[^{}\\]|\\[^{}A-Za-z]|\\u-?[0-9]+\?)*)(?<!\\)\}"
    )
    while True:
        y = group.sub(r"\1", x)
        if y == x:
            break
        x = y
    x = re.sub(" *" + _GONE + "[" + _GONE + " ]*", " ", x)
    return x.strip(" \t\r\n")


def _rtf_decode_text(x: str) -> str:
    """One title row or header cell as plain text: ``\\uN?`` escapes become
    their characters, a line break joins the text around it with two spaces,
    and other control words are left out (R ``.rtf_decode_text()``)."""
    x = _rtf_label_text(x)
    x = x.replace("\\\\", _BSL)
    x = re.sub(r"\\(?:line|par)(?![A-Za-z]) ?", _BRK, x)
    x = re.sub(r"\\tab(?![A-Za-z]) ?", " ", x)
    x = rtf_unicode_decode(x)
    x = re.sub(r"\\[A-Za-z]+-?[0-9]* ?", "", x)
    x = x.replace("\\~", " ").replace("\u00a0", " ")
    x = x.replace("\\{", "{").replace("\\}", "}").replace(_BSL, "\\")
    parts = [p.strip(" \t\r\n") for p in x.split(_BRK)]
    return "  ".join(p for p in parts if p)


_TITLE_ROW_RE = re.compile(r"\\qc\\li[0-9]+\\ri[0-9]+\s+\\b\s+(.+?)\\b0")
_BLANK_ROW_RE = re.compile(
    r"\\q[lcr]\\li[0-9]+\\ri[0-9]+(?:\\[a-z]+-?[0-9]*)*\s*\\(?:par|cell)")


def _rtf_title_text(lines: list[str]) -> str | None:
    """A file's title as the file shows it: the run of centred bold rows that
    begins at the first one, within the first 200 lines and before any
    picture (a blank row inside the run passed over), each decoded and joined
    with two spaces.  ``None`` when the file has no such row (R
    ``.rtf_title_text()``)."""
    rows: list[str] = []
    gap = False
    for line in lines[:200]:
        if "\\pict" in line:
            break
        m = _TITLE_ROW_RE.search(line)
        if m and m.group(1).strip(" \t\r\n"):
            rows.append(_rtf_decode_text(m.group(1)))
            gap = False
        elif rows and not gap and _BLANK_ROW_RE.search(line):
            gap = True
        elif rows:
            break
    rows = [r for r in rows if r]
    return "  ".join(rows) if rows else None


def _rtf_header_block(txt: str) -> str:
    """The ``{\\header ...}`` group of an RTF string (balanced braces)."""
    m = re.search(r"\\header(?![a-z])", txt)
    if not m:
        return ""
    opn = m.start()
    while opn > 0 and txt[opn] != "{":
        opn -= 1
    depth = 0
    i = opn
    n = len(txt)
    while i < n:
        ch = txt[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                break
        i += 1
    return txt[opn:min(i + 1, n)]


def _rtf_centered_cells(block: str) -> list[str]:
    """The centred cells of a header block, decoded."""
    if not block:
        return []
    hits = re.findall(r"\\qc\\li0\\ri0 .*?\\cell", block)
    return [_rtf_decode_text(h[len("\\qc\\li0\\ri0 "):-len("\\cell")]) for h in hits]


def _rtf_body_title_lines(lines: list[str]) -> list[str]:
    """The centred bold title lines of the body's title block: the run of
    consecutive ones that contains the first "Table N" line."""
    n_scan = min(len(lines), 200)
    texts: list[str | None] = [None] * n_scan
    for i in range(n_scan):
        if "\\pict" in lines[i]:
            n_scan = i
            break
        m = _TITLE_ROW_RE.search(lines[i])
        if m:
            texts[i] = _rtf_decode_text(m.group(1))
    texts = texts[:n_scan]
    is_tab = [t is not None and re.match(r"^Table\s+[0-9]", t) is not None for t in texts]
    if not any(is_tab):
        return []
    first = is_tab.index(True)
    lo = first
    while lo > 0 and texts[lo - 1] is not None:
        lo -= 1
    hi = first
    while hi < n_scan - 1 and texts[hi + 1] is not None:
        hi += 1
    return [t for t in texts[lo:hi + 1] if t is not None]


def _rtf_cells_table_title(cells: list[str]) -> dict:
    """Table number and title from a set of centred cells (R
    ``.rtf_cells_table_title()``, #1046)."""
    tabnum = None
    title_inline = ""
    for c in cells:
        m = re.match(r"^Table\s+([0-9][0-9.A-Za-z-]*)\b\s*(.*)$", c)
        if m and m.group(1):
            tabnum = m.group(1)
            title_inline = m.group(2).strip(" \t\r\n")
            break
    if tabnum is not None and title_inline:
        return {"table": tabnum, "title": title_inline}
    cand = [c for c in cells
            if not re.match(r"^Table\s", c) and not re.match(r"^<.*>$", c) and len(c) > 0]
    title = max(cand, key=len) if cand else None
    return {"table": tabnum, "title": title}


def _rtf_table_label(file: str) -> dict:
    """Read one file's table number, title and TOC label (R
    ``.rtf_table_label()``): the number and title from the running header,
    else the body's title block; the label is the title rows joined, else the
    header's "Table N" line, else the file's name."""
    lines = _read_lines(file)
    cells = _rtf_centered_cells(_rtf_header_block(" ".join(lines)))
    tt = _rtf_cells_table_title(cells)
    if tt["table"] is None:
        body = _rtf_cells_table_title(_rtf_body_title_lines(lines))
        if body["table"] is not None:
            tt = body
    tabnum, title = tt["table"], tt["title"]
    base = re.sub(r"\.rtf$", "", os.path.basename(file), flags=re.IGNORECASE)
    label = _rtf_title_text(lines)
    if not label:
        if tabnum is not None:
            tail = f"  {title}" if title is not None else ""
            label = ("Table " + tabnum + tail).strip(" \t\r\n")
        else:
            label = base
    return {"file": file, "table": tabnum, "title": title, "label": label}


def _toc_number_of(table) -> str | None:
    """The number a contents entry's label starts with: "Table " and the
    table number the title reader found; ``None`` when it found none."""
    if table is None or not str(table):
        return None
    return "Table " + str(table)


def _assemble_spec(dir=None, files=None, recursive: bool = False) -> list[dict]:
    if files is None:
        if dir is None:
            raise ValueError("Supply `dir` or `files`.")
        files = _assemble_files(dir, recursive=recursive)
    files = list(files)
    if len(files) == 0:
        raise ValueError("No RTF files found.")
    info = [_rtf_table_label(f) for f in files]
    tabs = [x["table"] for x in info]
    sort_keys = [t if t is not None else "~" + os.path.basename(f)
                 for t, f in zip(tabs, files, strict=True)]
    order = _natural_order(sort_keys)
    info = [info[i] for i in order]
    files = [files[i] for i in order]
    spec = []
    for k, (f, inf) in enumerate(zip(files, info, strict=True)):
        spec.append({
            "order": k + 1,
            "file": f,
            "table": inf["table"],
            "heading": None,
            "label": inf["label"],
            "level": 2,
            "pages": _count_rtf_pages(_read_lines(f)),
        })
    return spec


def _na(v) -> bool:
    """A missing cell: ``None``, a float NaN (pandas) or an empty string (csv)."""
    return v is None or (isinstance(v, float) and v != v) or v == ""


def _is_toc_table(toc) -> bool:
    """A table of contents given as a table: a list of row dicts, or a
    pandas / polars DataFrame."""
    if hasattr(toc, "columns") and not isinstance(toc, (list, tuple, dict, str)):
        return True
    return isinstance(toc, (list, tuple)) and bool(toc) and all(isinstance(r, dict) for r in toc)


def _check_toc_table(spec) -> list[dict]:
    """A table of contents given as a table: rows as dicts, the keys it needs,
    its rows in ``order`` when it has one, and its files present."""
    has_file = True
    if not isinstance(spec, (list, tuple)):  # a data frame (a list of dicts is rows)
        from .pagination import as_frame

        frame = as_frame(spec)
        # (a frame of no rows is a table all the same: its columns say)
        has_file = "file" in frame.column_names
        spec = [dict(zip(frame.column_names, r, strict=True)) for r in frame.rows]
    rows = [dict(r) for r in spec]
    if not has_file or not all("file" in r for r in rows):
        raise ValueError(
            "A table of contents needs the column `file` (and optionally "
            "`label`, `heading`, `level`, `order`; see assemble_folder())."
        )
    if all(not _na(r.get("order")) for r in rows):
        rows = sorted(rows, key=lambda r: r["order"])
    for r in rows:
        r["file"] = str(r["file"])
        # (no label, or an empty one: the file's own title, read in _spec_to_toc())
        r["label"] = None if _na(r.get("label")) else str(r["label"])
        r["heading"] = None if _na(r.get("heading")) else str(r["heading"])
    missing = [r["file"] for r in rows if not os.path.exists(r["file"])]
    if missing:
        raise FileNotFoundError(
            "The table of contents names missing file(s): " + ", ".join(missing)
        )
    return rows


def _spec_to_toc(spec) -> list:
    """Convert an assembly spec (a table of contents) into a ``toc=`` list.
    A new heading is emitted whenever the ``heading`` value changes."""
    toc: list = []
    last_heading = None
    for row in _check_toc_table(spec):
        h = row.get("heading")
        if h and h.strip() and h != last_heading:
            toc.append(_toc_heading(h.strip(), level=1))
            last_heading = h
        # (not int(): a level of 2.5 is refused by _toc_entry(), not cut to 2)
        lvl = 2 if _na(row.get("level")) else row["level"]
        # The number the title reader found (assemble_folder()'s `table`, or
        # the file's when the label is read here), for the hanging style.
        label = row["label"]
        num = None if _na(row.get("table")) else str(row["table"])
        if label is None:
            info = _rtf_table_label(row["file"])
            label, num = info["label"], info["table"]
        toc.append(_toc_entry(label, file=row["file"], level=lvl,
                              number=_toc_number_of(num)))
    return toc


_SPEC_FIELDS = ("order", "file", "table", "heading", "label", "level", "pages")


def _spec_ext(path: str, arg: str) -> str:
    ext = os.path.splitext(str(path))[1].lower()
    if ext not in (".xlsx", ".csv"):
        raise ValueError(f"{arg} must end in .xlsx or .csv.")
    return ext


def _openpyxl(what: str):
    try:
        import openpyxl
    except ImportError:
        raise ImportError(f"{what} an .xlsx spec needs the 'openpyxl' package; install it "
                          "(pip install rtfreporter[xlsx]) or use a .csv path.") from None
    return openpyxl


def _write_spec(spec: list[dict], path: str) -> str:
    if _spec_ext(path, "`spec_file`") == ".xlsx":
        wb = _openpyxl("Writing").Workbook()
        ws = wb.active
        ws.append(list(_SPEC_FIELDS))
        for row in spec:
            ws.append([row.get(k) for k in _SPEC_FIELDS])
        wb.save(path)
        return path
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(_SPEC_FIELDS))
        w.writeheader()
        for row in spec:
            w.writerow({k: ("" if row.get(k) is None else row.get(k)) for k in _SPEC_FIELDS})
    return path


def _read_xlsx(path: str) -> list[dict]:
    """The first sheet, its first row the column names (R ``readxl::read_xlsx()``);
    an empty cell is ``None``."""
    wb = _openpyxl("Reading").load_workbook(path, read_only=True, data_only=True)
    try:
        it = wb.worksheets[0].iter_rows(values_only=True)
        head = next(it, None)
        if head is None:
            return []
        names = [str(h) for h in head]
        return [dict(zip(names, r, strict=False)) for r in it
                if any(v is not None for v in r)]
    finally:
        wb.close()


def _read_spec(path: str) -> list[dict]:
    if _spec_ext(path, "Spec file") == ".xlsx":
        rows = _read_xlsx(path)
    else:
        with open(path, newline="", encoding="utf-8") as fh:
            # an "NA" cell is missing, as R's read.csv() reads it
            rows = [{k: None if v == "NA" else v for k, v in r.items()}
                    for r in csv.DictReader(fh)]
    out = []
    for r in rows:
        row = dict(r)
        for k in ("order", "level", "pages"):
            if row.get(k) not in (None, ""):
                v = float(row[k])
                # (a level of 2.5 stays 2.5, refused as R's read.csv() leaves it)
                row[k] = int(v) if v.is_integer() else v
        for k in ("table", "heading"):
            if row.get(k) == "":
                row[k] = None
        if isinstance(row.get("table"), float) and row["table"].is_integer():
            row["table"] = int(row["table"])
        out.append(row)
    return out


def _assemble_from_spec(spec, output_file, toc_title: str = "Table of Contents",
                        toc_leader: str = "dot", overwrite: bool = False, **kwargs) -> str:
    if isinstance(spec, str):
        spec = _read_spec(spec)
    if not isinstance(spec, list) or not all(
        isinstance(r, dict) and "file" in r for r in spec
    ):
        raise TypeError("`spec` must be an assembly-spec list (see assemble_folder()) or a path.")
    if spec and spec[0].get("order") is not None:
        spec = sorted(spec, key=lambda r: r["order"])
    missing = [r["file"] for r in spec if not os.path.exists(r["file"])]
    if missing:
        raise FileNotFoundError("Spec references missing file(s): " + ", ".join(missing))
    toc = _spec_to_toc(spec)
    return assemble_rtf(
        [r["file"] for r in spec], output_file, overwrite=overwrite, toc=toc,
        toc_title=toc_title, toc_leader=toc_leader, **kwargs,
    )


def _check_folder_kwargs(kwargs: dict) -> None:
    """Refuse a keyword :func:`assemble_rtf` does not take up front, as the
    call itself would (R ``.check_folder_dots()``, #1049).  ``input_files``
    and ``toc`` are :func:`assemble_folder`'s to give, so they are refused
    too."""
    ok = set(inspect.signature(assemble_rtf).parameters) - {"input_files", "toc"}
    bad = [k for k in kwargs if k not in ok]
    if bad:
        raise TypeError("assemble_folder() got unexpected keyword argument(s): "
                        + ", ".join(repr(k) for k in bad))


def _check_folder_args(dir, spec_file, recursive) -> None:
    """The scalar arguments of assemble_folder(), before any file is read
    (R ``.check_folder_args()``, #862)."""
    from ._rtext import check_flag

    if not isinstance(dir, (str, os.PathLike)) or not os.fspath(dir):
        raise ValueError("`dir` must be a single folder path.")
    check_flag(recursive, "recursive")
    if spec_file is None:
        return
    if is_vector(spec_file):
        raise ValueError("`spec_file` must be None or a single path ending in .xlsx or .csv.")
    _spec_ext(spec_file, "`spec_file`")
    folder = os.path.dirname(os.fspath(spec_file)) or "."
    if not os.path.isdir(folder):
        raise ValueError(f"The folder of `spec_file` does not exist: {folder}")


def assemble_folder(dir, output_file=None, spec_file=None, recursive: bool = False,
                    toc_title: str = "Table of Contents", toc_leader: str = "dot",
                    overwrite: bool = False, **kwargs):
    """A folder's table of contents, and the assembled deliverable when asked.

    Scans ``dir`` for ``.rtf`` files (natural-sorted, so ``t2`` comes before
    ``t10``) and reads each file's table number and title from its title
    block into a **table of contents**: a list of row dicts, one per file.
    With an ``output_file`` it assembles the deliverable with that table of
    contents (:func:`assemble_rtf`); without one it only returns the table, to
    edit (rename labels, fill ``heading`` to group entries, change ``level``,
    reorder or drop rows) and hand to ``assemble_rtf(toc=)``.

    Each row has the keys ``order`` (the assembly order), ``file``, ``table``
    (the table number read from the title, or ``None``), ``heading`` (a
    heading printed above the entry whenever it changes; ``None`` = none),
    ``label`` (the entry text, ``"Table N  <title>"``), ``level`` (the
    entry's level, default 2; every level is printed flush left) and
    ``pages`` (informational).

    Args:
        dir: The folder to scan.
        output_file: Path of the assembled ``.rtf`` to write, or ``None``
            (default): return the table of contents only.
        spec_file: Also write the table of contents to this ``.xlsx`` (with
            openpyxl, ``pip install rtfreporter[xlsx]``) or ``.csv``.
        recursive: Scan sub-folders too.
        toc_title, toc_leader, overwrite, **kwargs: Passed to
            :func:`assemble_rtf` (``cover``, ``book_page`` ... go in
            ``**kwargs``).  A keyword :func:`assemble_rtf` does not take is a
            ``TypeError``, with or without an ``output_file``, before any
            file is read or written (R #1049).  The pages are numbered as
            :func:`assemble_rtf` numbers them: one sequence from the first
            page, a cover and the table of contents included, and the total
            is all pages.

    Returns:
        Without ``output_file``, the table of contents.  With one, a dict with
        ``output`` (the assembled file) and ``spec`` (the table of contents
        used).
    """
    _check_folder_kwargs(kwargs)
    _check_folder_args(dir, spec_file, recursive)
    spec = _assemble_spec(dir=dir, recursive=recursive)
    # one file is a table of contents, not a book (R #862): stop before the
    # spec file is written
    if output_file is not None and len(spec) < 2:
        raise ValueError(f"`dir` holds one .rtf file ({os.path.basename(spec[0]['file'])}); "
                         "assembling needs two or more.")
    if spec_file is not None:
        _write_spec(spec, spec_file)
    if output_file is None:
        return spec
    _assemble_from_spec(spec, output_file, toc_title=toc_title, toc_leader=toc_leader,
                        overwrite=overwrite, **kwargs)
    return {"output": output_file, "spec": spec}

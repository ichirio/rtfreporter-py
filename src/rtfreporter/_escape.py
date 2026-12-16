"""RTF text escaping, cell-text markup, and page-token substitution.

Ported from ``generate_rtfreport.R`` (``.rtf_escape_unicode_raw``,
``.process_markup``, ``.format_cell_text``, ``.render_tokens``).

The output is always ASCII-safe: any code point above 127 is emitted as an
``\\uNNNN?`` escape with a single ``?`` fallback char (matching the document
header's ``\\uc1``).
"""

from __future__ import annotations

import re

from . import _commands as C
from ._rtext import check_token_vector, r_as_character

# Markup token vocabulary.
_MARKUP_TOKENS = frozenset({"script", "relational"})


def resolve_markup(markup: str | list[str] | set[str] | None) -> frozenset[str]:
    """Normalise a markup selector to a frozenset of enabled tokens.

    Accepts ``"script"`` (default), ``"relational"``, ``"all"``, ``"none"``, or
    an iterable of those individual tokens.
    """
    if markup is None:
        return frozenset({"script"})
    if isinstance(markup, (set, frozenset)):
        markup = sorted(markup)
    allowed = 'c("script", "relational") (or "all" / "none" / None)'
    items = check_token_vector(markup, "markup", allowed)
    out: set[str] = set()
    bad = []
    for raw in items:
        item = raw.strip().lower()
        if item == "all":
            out |= set(_MARKUP_TOKENS)
        elif item == "none":
            pass
        elif item in _MARKUP_TOKENS:
            out.add(item)
        else:
            bad.append(raw)
    if bad:
        raise ValueError(f"`markup` must be a subset of {allowed}; got: {', '.join(bad)}")
    return frozenset(out)


def escape_unicode_raw(text: str) -> str:
    """Character-level RTF escape + Unicode conversion.

    Escapes ``\\``, ``{``, ``}``, turns newlines into ``\\line ``, and converts
    any non-ASCII code point to ``\\uNNNN?``.
    """
    if not text:
        return text
    out: list[str] = []
    for ch in text:
        cp = ord(ch)
        if ch == "\\":
            out.append("\\\\")
        elif ch == "{":
            out.append("\\{")
        elif ch == "}":
            out.append("\\}")
        elif ch == "\n":
            out.append("\\line ")
        elif cp > 127:
            out.append(rtf_unicode_escape(cp))
        else:
            out.append(ch)
    return "".join(out)


def rtf_unicode_escape(cp: int) -> str:
    """One code point -> its RTF ``\\uN?`` escape (R ``.rtf_unicode_escape()``).

    RTF reads N as a signed 16-bit number, so a UTF-16 unit above 32767 is
    written as unit - 65536, and a code point above U+FFFF as its surrogate
    pair: U+8868 -> ``\\u-30616?``, U+00E9 -> ``\\u233?``, U+1F600 ->
    ``\\u-10179?\\u-8704?``.
    """
    if cp > 0xFFFF:
        v = cp - 0x10000
        units = [0xD800 + v // 1024, 0xDC00 + v % 1024]
    else:
        units = [cp]
    return "".join(f"\\u{u - 65536 if u > 32767 else u}?" for u in units)


_U_RUN = re.compile(r"(?:\\u-?[0-9]+\?)+")


def rtf_unicode_decode(x: str) -> str:
    """The reverse: every run of ``\\uN?`` escapes in ``x`` back to characters.

    N may be signed or unsigned; a surrogate pair becomes one character, and a
    lone surrogate becomes U+FFFD."""
    def run(m):
        n = [int(t) % 65536 for t in re.findall(r"-?[0-9]+", m.group(0))]
        out = []
        i = 0
        while i < len(n):
            u = n[i]
            if 0xD800 <= u <= 0xDBFF and i + 1 < len(n) and 0xDC00 <= n[i + 1] <= 0xDFFF:
                out.append(chr(0x10000 + (u - 0xD800) * 1024 + (n[i + 1] - 0xDC00)))
                i += 2
                continue
            if 0xD800 <= u <= 0xDFFF:
                u = 0xFFFD
            out.append(chr(u))
            i += 1
        return "".join(out)

    return _U_RUN.sub(run, x)


def _process_markup(text: str) -> str:
    """Recursively parse ``^{...}`` / ``_{...}`` markup, escaping plain parts."""
    if not text:
        return text

    # Find the earliest ^{ or _{ marker.
    pos = None
    kind = ""
    i_super = text.find("^{")
    i_sub = text.find("_{")
    if i_super != -1:
        pos, kind = i_super, "super"
    if i_sub != -1 and (pos is None or i_sub < pos):
        pos, kind = i_sub, "sub"

    if kind == "":
        return escape_unicode_raw(text)

    before = text[:pos]
    rest = text[pos + 2 :]

    # Find the matching closing brace.
    depth = 1
    end = -1
    for idx, ch in enumerate(rest):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                end = idx
                break
    if end == -1:
        # Unmatched brace: treat the whole thing as literal text.
        return escape_unicode_raw(text)

    inner = rest[:end]
    after = rest[end + 1 :]
    cmd = r"\super " if kind == "super" else r"\sub "
    return (
        _process_markup(before)
        + "{"
        + cmd
        + _process_markup(inner)
        + "}"
        + _process_markup(after)
    )


def format_cell_text(value: object, markup: frozenset[str] | str | None = "script") -> str:
    """Full cell-text pipeline: markup + RTF escape + Unicode + newlines.

    ``markup`` may be a resolved frozenset or a raw selector string.
    """
    if value is None:
        return ""
    tokens = markup if isinstance(markup, frozenset) else resolve_markup(markup)
    text = r_as_character(value)
    relational = "relational" in tokens
    script = "script" in tokens

    if relational:
        text = text.replace(">=", "\x01GE\x01").replace("<=", "\x01LE\x01")

    result = _process_markup(text) if script else escape_unicode_raw(text)

    if relational:
        # U+2265 (>=) and U+2264 (<=) emitted as literal RTF unicode escapes.
        result = result.replace("\x01GE\x01", "\\u8805?").replace("\x01LE\x01", "\\u8804?")
    return result


def escape(value: object) -> str:
    """RTF-safe escape for header/footer text (no markup, supports tokens)."""
    if value is None:
        return ""
    return escape_unicode_raw(str(value))


def render_tokens(
    value: object,
    current_page: int | None = None,
    total_pages: int | None = None,
    markup=None,
) -> str:
    """Escape ``value`` (through the markup rules when ``markup`` is given, as a
    band that asks for markup needs), then replace the page tokens.

    Recognised tokens: ``{AUTO_PAGE}``, ``{AUTO_TOTAL_PAGES}`` (dynamic viewer
    fields), ``{PAGE}`` / ``{TOTAL_PAGES}`` (static, baked in at render
    time), ``{BOOK_PAGE}`` (a slot :func:`~rtfreporter.assemble_rtf` fills) and
    the run tokens ``{PROGRAM}`` / ``{PROGRAM_NAME}`` / ``{PROGRAM_DIR}`` /
    ``{DATETIME}`` / ``{DATETIME:<format>}``.  ``{SECTION_PAGES}`` was
    removed (#410) and is an error.
    """
    if value is None:
        return ""
    out = format_cell_text(value, markup) if markup else escape(value)
    return substitute_page_tokens(out, current_page, total_pages)


def substitute_page_tokens(
    out: str, current_page: int | None = None, total_pages: int | None = None
) -> str:
    """The substitution half of :func:`render_tokens`, on text that is ALREADY
    escaped (``{`` -> ``\\{``), so a token reads ``\\{PAGE\\}``.

    Split out so the title and footnote blocks, which escape through
    :func:`format_cell_text` themselves, resolve the same tokens with the same
    semantics instead of printing them literally (#398).
    """
    from ._run_tokens import substitute_run_tokens

    # `{{` / `}}` are literal braces in a band, as in a column header (R
    # #876): escaped they read `\{\{` / `\}\}`; parked on a control character
    # while the tokens are filled, then put back as one escaped brace.  A
    # markup's own braces (`{\super ...}`) are not escaped, so never match.
    out = out.replace("\\{\\{", _BAND_BRACE_OPEN).replace("\\}\\}", _BAND_BRACE_CLOSE)
    out = substitute_run_tokens(out)
    if r"\{SECTION_PAGES\}" in out:
        raise ValueError(
            "`{SECTION_PAGES}` was removed: the RTF SECTIONPAGES field it wrote "
            "equals `{AUTO_TOTAL_PAGES}` in a standalone file, and after "
            "assemble_rtf() it keeps counting one table while the page number "
            'counts the whole document ("Page 4 of 2").\n'
            "  per-table total  -> `{TOTAL_PAGES}` (static, survives assembly)\n"
            "  document total   -> `{AUTO_TOTAL_PAGES}`"
        )
    # The reserved slot for the compiled document's page number (R #413): an
    # empty ignorable destination unless assemble_rtf(book_page=) fills it.
    out = out.replace(r"\{BOOK_PAGE\}", C.BOOK_PAGE_SLOT)
    out = out.replace(r"\{AUTO_PAGE\}", C.AUTO_PAGE)
    fallback = str(total_pages) if total_pages is not None else "?"
    out = out.replace(r"\{AUTO_TOTAL_PAGES\}", C.AUTO_TOTAL_PAGES.format(total_pages=fallback))
    if current_page is not None:
        out = out.replace(r"\{PAGE\}", str(current_page))
    if total_pages is not None:
        out = out.replace(r"\{TOTAL_PAGES\}", str(total_pages))
    from ._run_tokens import _drop_value_marks

    out = _drop_value_marks(out)
    return out.replace(_BAND_BRACE_OPEN, "\\{").replace(_BAND_BRACE_CLOSE, "\\}")


_BAND_BRACE_OPEN = "\x06"
_BAND_BRACE_CLOSE = "\x07"


def uses_static_page_token(header_footer) -> bool:
    """Does any cell of a header/footer contain the static ``{PAGE}`` token?

    Matches ``{PAGE}`` but not ``{AUTO_PAGE}``.
    """
    import re

    if header_footer is None:
        return False
    rows = getattr(header_footer, "rows", None)
    if not rows:
        return False
    pattern = re.compile(r"(?:^|[^A-Z_])\{PAGE\}")
    from .header_footer import row_cells

    for row in rows:
        for cell in row_cells(row).values():
            if cell is None:
                continue
            if pattern.search(str(cell)):
                return True
    return False


def hf_column_tokens(header_footer, cols) -> list[str]:
    """The columns of ``cols`` a header / footer band names as ``{<column>}``
    (R ``.hf_column_tokens()``)."""
    from ._run_tokens import RENDER_TOKENS

    cols = [c for c in cols if c not in RENDER_TOKENS]
    rows = getattr(header_footer, "rows", None)
    if not rows or not cols:
        return []
    from .header_footer import row_cells

    txt = [str(cell) for row in rows for cell in row_cells(row).values() if cell is not None]
    return [c for c in cols if any("{" + c + "}" in t for t in txt)]

"""Fonts per script slot, the font table and the run words that select fonts.

Ported from ``R/font_table.R``.  A font is one family name, or a dict of
families per script slot (R's named vector)::

    {"latin": "Times New Roman", "east_asian": "MS Mincho"}

RTF selects a font per run of characters by character class, so one family
per class is what a run can carry:

* ``latin`` -- ASCII and high-ANSI (Latin, Greek, Cyrillic): ``\\loch`` / ``\\hich``
* ``hansi`` -- high-ANSI only, overriding ``latin`` there: ``\\hich``
* ``east_asian`` -- CJK (double-byte): ``\\dbch``
* ``complex`` -- right-to-left / complex scripts: ``\\rtlch``

A font table entry is a family AND a charset (its slot's ``font_lang``): the
key of an ANSI entry is the bare family, so an untagged document of single
families writes what it always has.
"""

from __future__ import annotations

from ._escape import escape as _esc

#: The script slots a font may name, in R's order.
FONT_SLOTS = ("latin", "hansi", "east_asian", "complex")

#: The languages a font slot can be tagged with: the font table charset its
#: fonts are declared with, and the Windows LCID of the language words.
FONT_LANGS = {
    "ja": (128, 1041),
    "zh-Hans": (134, 2052),
    "zh-Hant": (136, 1028),
    "ko": (129, 1042),
    "ar": (178, 1025),
    "he": (177, 1037),
    "en": (0, 1033),
}

_EXAMPLE = '{"latin": "Times New Roman", "east_asian": "MS Mincho"}'


def check_font(x, arg: str):
    """One family name, or a dict of them per slot (R ``.check_font()``).
    A dict naming ``latin`` alone is that one family, so it is returned as
    the string; a dict comes back in slot order."""
    if x is None:
        return None
    if isinstance(x, str):
        if not x:
            raise ValueError(f"`{arg}` must be a single font family name, or a dict of them "
                             f"per script slot, e.g. {_EXAMPLE}.")
        return x
    if not isinstance(x, dict) or not x or not all(
            isinstance(v, str) and v for v in x.values()):
        raise ValueError(f"`{arg}` must be a single font family name, or a dict of them "
                         f"per script slot, e.g. {_EXAMPLE}.")
    if not all(isinstance(k, str) and k for k in x):
        raise ValueError(f"`{arg}`: every font family must be named by its slot "
                         f"({', '.join(FONT_SLOTS)}).")
    bad = [k for k in x if k not in FONT_SLOTS]
    if bad:
        raise ValueError(f"`{arg}`: unknown font slot(s) "
                         + ", ".join(f'"{b}"' for b in bad)
                         + f"; use {', '.join(FONT_SLOTS)}.")
    if "latin" not in x:
        raise ValueError(f"`{arg}` must name a `latin` font: it is the family for ASCII "
                         "text and the one every other slot falls back to.")
    out = {s: x[s] for s in FONT_SLOTS if s in x}
    return out["latin"] if len(out) == 1 else out


def is_slotted(font) -> bool:
    return isinstance(font, dict) and len(font) > 1


def latin(font):
    """The family a font is measured and printed by: its ``latin`` one."""
    return font["latin"] if isinstance(font, dict) else font


def font_label(font) -> str:
    """A font for print(): the family, or ``"latin = A, east_asian = B"``."""
    if not is_slotted(font):
        return str(latin(font))
    return ", ".join(f"{k} = {v}" for k, v in font.items())


def slot_lang_info(font_lang, what: str) -> dict:
    """Slot -> charset (0 when the slot has no language), or slot -> LCID
    (``None``); ``hansi`` takes the ``latin`` language."""
    src = {"latin": "latin", "hansi": "latin", "east_asian": "east_asian",
           "complex": "complex"}
    i = 0 if what == "charset" else 1
    out = {}
    for slot, s in src.items():
        lang = (font_lang or {}).get(s)
        out[slot] = FONT_LANGS[lang][i] if lang is not None else (0 if i == 0 else None)
    return out


def font_entry_key(name: str, charset: int = 0) -> str:
    return name if charset == 0 else f"{name};{charset}"


def split_font_key(key: str) -> tuple[str, int]:
    head, sep, tail = key.rpartition(";")
    if sep and tail.isdigit():
        return head, int(tail)
    return key, 0


def resolve_slots(font, default=None) -> dict:
    """The family each slot of an element's font resolves to.  A slot the
    element leaves out falls back to the document default's slot when the
    default names one, else to the element's own ``latin``; ``hansi`` falls
    back to ``latin``.  A single family in a slotted document is that
    document's slots with ``latin`` replaced."""
    dflt = default if is_slotted(default) else None
    if not is_slotted(font):
        fam = latin(font)
        font = {"latin": fam}
        if dflt is not None:
            font.update({k: v for k, v in dflt.items() if k not in ("latin", "hansi")})
    out = dict.fromkeys(FONT_SLOTS, font["latin"])
    for s in ("east_asian", "complex"):
        if dflt is not None and s in dflt:
            out[s] = dflt[s]
    out.update(font)
    if "hansi" not in font:
        out["hansi"] = font["latin"]
    return out


def font_spec_keys(font, charsets: dict, default=None) -> list[str]:
    """The table entry keys a font needs: one per slot it uses."""
    if not is_slotted(font) and not is_slotted(default):
        return [font_entry_key(latin(font), charsets["latin"])]
    r = resolve_slots(font, default)
    return [font_entry_key(r[s], charsets[s]) for s in FONT_SLOTS]


def collect_fonts(specs: list, requested: list, font_lang=None) -> list[str]:
    """Every entry the document needs: the declared table first (its first
    entry is the default), then any font an element asked for."""
    charsets = slot_lang_info(font_lang, "charset")
    default = specs[0]
    keys = list(font_spec_keys(default, charsets))
    for f in [*specs[1:], *[r for r in requested if r]]:
        keys.extend(font_spec_keys(f, charsets, default))
    return list(dict.fromkeys(keys))


# -- family names in the font table (R .font_name_rtf()) ---------------------

_CJK_CODEPAGES = {128: "cp932", 134: "gbk", 136: "cp950", 129: "cp949"}

#: Common East Asian families: the native name, its charset and the Latin
#: name Word writes after it as ``{\*\falt ...}``.
_CJK_KNOWN = {
    "游明朝": (128, "Yu Mincho"),
    "游ゴシック": (128, "Yu Gothic"),
    "ＭＳ 明朝": (128, "MS Mincho"),
    "ＭＳ ゴシック": (128, "MS Gothic"),
    "ＭＳ Ｐ明朝": (128, "MS PMincho"),
    "ＭＳ Ｐゴシック": (128, "MS PGothic"),
    "メイリオ": (128, "Meiryo"),
    "宋体": (134, "SimSun"),
    "黑体": (134, "SimHei"),
    "新細明體": (136, "PMingLiU"),
    "微軟正黑體": (136, "Microsoft JhengHei"),
    "맑은 고딕": (129, "Malgun Gothic"),
    "바탕": (129, "Batang"),
}


def _fits(name: str, cs: int) -> bool:
    cp = _CJK_CODEPAGES.get(cs)
    if cp is None:
        return False
    try:
        name.encode(cp)
    except UnicodeEncodeError:
        return False
    return True


def _name_charset(name: str, charset: int = 0, east_asian: int = 0) -> int:
    if charset != 0:
        return charset if _fits(name, charset) else 0
    if name in _CJK_KNOWN:
        return _CJK_KNOWN[name][0]
    cps = [ord(c) for c in name]
    kana = any(0x3040 <= c <= 0x30FF or 0x31F0 <= c <= 0x31FF or 0xFF66 <= c <= 0xFF9F
               for c in cps)
    hangul = any(0xAC00 <= c <= 0xD7AF or 0x1100 <= c <= 0x11FF or 0x3130 <= c <= 0x318F
                 for c in cps)
    if kana:
        order = [128]
    elif hangul:
        order = [129]
    else:
        order = list(dict.fromkeys([*([east_asian] if east_asian else []), 128, 134, 136, 129]))
    for cs in order:
        if _fits(name, cs):
            return cs
    return 0


def _has_east_asian(name: str) -> bool:
    return any(0x1100 <= c <= 0x11FF or 0x2E80 <= c <= 0x9FFF or 0xAC00 <= c <= 0xD7AF
               or 0xF900 <= c <= 0xFAFF or 0xFF00 <= c <= 0xFFEF or c >= 0x20000
               for c in map(ord, name))


def font_name_rtf(name: str, charset: int = 0, east_asian: int = 0) -> tuple[int, str]:
    """A family name as the font table writes it: ``(charset, text)``.  A name
    an East Asian code page writes is written in that code page's bytes (each
    non-ASCII character as ``\\'xx``) under the matching ``\\fcharset``, with
    ``{\\*\\falt <Latin name>}`` after a known family: the form Word writes."""
    plain = (charset, _esc(name))
    if not name or not _has_east_asian(name):
        return plain
    cs = _name_charset(name, charset, east_asian)
    if cs == 0:
        return plain
    cp = _CJK_CODEPAGES[cs]
    parts = []
    for ch in name:
        if ord(ch) <= 127:
            parts.append(_esc(ch))
        else:
            parts.append("".join(f"\\'{b:02x}" for b in ch.encode(cp)))
    text = "".join(parts)
    if name in _CJK_KNOWN:
        text += "{\\*\\falt " + _CJK_KNOWN[name][1] + "}"
    return cs, text


def font_table_rtf(keys: list[str], east_asian: int = 0) -> str:
    """The ``{\\fonttbl ...}`` group for the collected entries."""
    out = []
    for i, key in enumerate(keys):
        name, cs = split_font_key(key)
        cs, text = font_name_rtf(name, cs, east_asian)
        out.append(f"{{\\f{i}\\fnil\\fcharset{cs} {text};}}")
    return "{\\fonttbl" + "".join(out) + "}"


# -- what the renderer needs (R .font_render_ctx()) ---------------------------


class FontMap(dict):
    """Entry key -> ``\\fN`` index, carrying what a renderer needs beside it
    (R keeps these as the map's attributes): the slot charsets and LCIDs, the
    document default and the run words an element that names no font writes
    (``""`` for a single-family default: ``\\deff0`` already selects it)."""

    charsets: dict
    lcids: dict
    default: object
    default_cmd: str


def font_map(keys: list[str], default, font_lang=None) -> FontMap:
    m = FontMap((k, i) for i, k in enumerate(keys))
    m.charsets = slot_lang_info(font_lang, "charset")
    m.lcids = slot_lang_info(font_lang, "lcid")
    m.default = default
    m.default_cmd = slot_cmd(resolve_slots(default), m) if is_slotted(default) else ""
    return m


def slot_cmd(slots: dict, m: FontMap) -> str:
    """The run words for a font resolved per slot, the form Word writes:
    ``\\rtlch\\af<C>\\ltrch\\hich\\af<H>\\dbch\\af<E>\\loch\\f<L>``, with the
    language words of a slot ``font_lang`` names."""
    cs, lcid = m.charsets, m.lcids

    def idx(s):
        return m.get(font_entry_key(slots[s], cs[s]), 0)

    def lw(words, s):
        return "" if lcid[s] is None else "".join(f"{w}{lcid[s]}" for w in words)

    c, h, e, la = idx("complex"), idx("hansi"), idx("east_asian"), idx("latin")
    return ("\\rtlch\\af" + str(c) + lw(_ALANG, "complex")
            + "\\ltrch\\hich\\af" + str(h)
            + "\\dbch\\af" + str(e) + lw(_LANGFE, "east_asian")
            + "\\loch\\f" + str(la) + lw(_LANG, "latin"))


_ALANG = ("\\alang",)
_LANGFE = ("\\langfe",)
_LANG = ("\\lang", "\\langnp")


def header_rtf(header_open: str, m: FontMap) -> str:
    """The RTF header with the default font's document words and the document
    languages.  The five font words (``\\adeff`` and the style-sheet defaults
    per class, ``\\stshfdbch`` / ``\\stshfloch`` / ``\\stshfhich`` /
    ``\\stshfbi``) are written for every document, each the index of the font
    the default gives that class: for a default of one family that is its own
    index (0) in all five.  Without them Word takes its own East Asian default
    for text that names no font, such as the final paragraph mark."""
    # one key for a default of one family (every class), else one per slot
    keys = font_spec_keys(m.default, m.charsets)

    def i(s):
        return m[keys[FONT_SLOTS.index(s) % len(keys)]]

    extra = (f"\\adeff{i('complex')}\\stshfdbch{i('east_asian')}\\stshfloch{i('latin')}"
             f"\\stshfhich{i('hansi')}\\stshfbi{i('complex')}")
    if m.lcids["latin"] is not None:
        header_open = header_open.replace("\\deflang1033", f"\\deflang{m.lcids['latin']}", 1)
    if m.lcids["east_asian"] is not None:
        extra += f"\\deflangfe{m.lcids['east_asian']}"
    if m.lcids["complex"] is not None:
        extra += f"\\adeflang{m.lcids['complex']}"
    return header_open.replace("\\uc1", extra + "\\uc1", 1)


def _default_index(m: FontMap) -> dict:
    """The font-table index of the family the document default gives each
    slot: for a default of one family, its own index in all four."""
    keys = font_spec_keys(m.default, m.charsets)
    return {s: m[keys[k % len(keys)]] for k, s in enumerate(FONT_SLOTS)}


_EA_LCID = {128: 1041, 134: 2052, 136: 1028, 129: 1042}


def _ea_lcid(key, charsets: dict):
    """The LCID of the East Asian language a font-table entry is written for:
    the charset its name is written in, else that of a known East Asian
    family given by its Latin name (MS Mincho); None for any other."""
    if key is None:
        return None
    name, charset = split_font_key(key)
    cs = font_name_rtf(name, charset, charsets.get("east_asian", 0) or 0)[0]
    if cs not in _EA_LCID:
        cs = next((v[0] for v in _CJK_KNOWN.values() if v[1] == name), 0)
    return _EA_LCID.get(cs)


def stylesheet_rtf(m: FontMap, fs_cmd: str) -> str:
    """The RTF style sheet: one Normal style naming the document default's
    fonts in Word's run form (complex, size, languages, then high-ANSI, East
    Asian and last the latin font) and the document's size, so a paragraph
    mark that names no font (the last one) takes them instead of Word's own
    Normal.  ``\\langfe`` only when the East Asian font has a language."""
    i = _default_index(m)
    lang = m.lcids["latin"] if m.lcids["latin"] is not None else 1033
    fe = m.lcids["east_asian"]
    if fe is None:
        key = next((k for k, v in m.items() if v == i["east_asian"]), None)
        fe = _ea_lcid(key, m.charsets)
    langfe = "" if fe is None else f"\\langfe{fe}"
    return (f"{{\\stylesheet{{\\ql\\li0\\ri0\\af{i['complex']}{fs_cmd}\\lang{lang}{langfe}"
            f"\\hich\\af{i['hansi']}\\dbch\\af{i['east_asian']}\\loch\\f{i['latin']} Normal;}}}}")


def f_cmd_for(font, m) -> str:
    """The font words an element needs: ``""`` for the document default in a
    document of single families (index 0), so an element that asks for
    nothing emits nothing (R ``.f_cmd_for()``)."""
    if not m:
        return ""
    if not isinstance(m, FontMap):
        # a plain name -> index map (a renderer called directly)
        idx = m.get(latin(font)) if font else None
        return f"\\f{int(idx)}" if idx else ""
    if not font:
        return m.default_cmd
    if is_slotted(font) or is_slotted(m.default):
        return slot_cmd(resolve_slots(font, m.default), m)
    idx = m.get(font_entry_key(latin(font), m.charsets["latin"]))
    return f"\\f{int(idx)}" if idx else ""


# -- East Asian width (R .ea_wide_count()) -----------------------------------

_EA_WIDE = (
    (0x1100, 0x115F), (0x2E80, 0x303E), (0x3041, 0x33FF), (0x3400, 0x4DBF),
    (0x4E00, 0x9FFF), (0xA000, 0xA4CF), (0xA960, 0xA97F), (0xAC00, 0xD7A3),
    (0xF900, 0xFAFF), (0xFE10, 0xFE19), (0xFE30, 0xFE6F), (0xFF00, 0xFF60),
    (0xFFE0, 0xFFE6), (0x1F300, 0x1F64F), (0x20000, 0x3FFFD),
)


def ea_wide_count(text: str) -> int:
    """How many East Asian wide / fullwidth characters ``text`` has."""
    return sum(1 for c in map(ord, text or "") if c >= 0x1100 and any(
        lo <= c <= hi for lo, hi in _EA_WIDE))


def watermark_family(font, text: str) -> str:
    """A watermark is one shape in one family: for a slotted font, the East
    Asian family when the text needs it, else the Latin one."""
    if not is_slotted(font):
        return latin(font)
    if "east_asian" in font and ea_wide_count(text) > 0:
        return font["east_asian"]
    return font["latin"]

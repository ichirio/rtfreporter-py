"""Port of R tests/testthat/test-font-slots.R: fonts per script slot
(latin / east_asian / complex / hansi, a dict for R's named vector) and
font_lang.  Every document is compared byte for byte with R's
(data-raw/xcheck/p5_r.R).  R's checks of a named vector's names (unnamed
elements, a slot named twice) cannot arise with a dict.  The LibreOffice
rendering check of R is not ported (it tests LibreOffice, not the RTF)."""

import pytest

import rtfreporter as rr
from helpers import p5_golden, p5_json, p5_out

N = "font_slots"
JA = {"latin": "Times New Roman", "east_asian": "MS Mincho"}
JA_DF = {"a": ["Age", "年齢"], "b": ["1", "2"]}


def _base(font=None, tfont=None, hfont=None, wm=None, tf="table"):
    df = {"a": ["x", "日本語"], "b": ["1", "café"]}
    doc = (rr.rtf_document(watermark=wm, style=rr.rtf_style(title_format=tf))
           .rtf_section(page=1,
                        header=rr.rtf_header([{"l": "HDR 日", "r": "Page {PAGE}"}],
                                             font=hfont),
                        footer=rr.rtf_footer([{"l": "FTR"}], font=hfont))
           .rtf_tables(rr.rtftable(df, border="tfl", font=font, col_rel_width=[1, 1])))
    doc = rr.rtf_titles(doc, ["Title 表"], font=tfont)
    return rr.rtf_footnotes(doc, ["Foot"], font=tfont)


@pytest.fixture
def options():
    saved = rr.rtfreporter_options()
    yield rr.rtfreporter_options
    rr.rtfreporter_options(**saved)


def test_single_string_fonts_write_the_pre_slot_rtf():
    assert p5_out(_base()) == p5_golden(N, "default")
    assert p5_out(_base(font="Arial", tfont="Calibri", hfont="Times New Roman",
                        wm=rr.rtf_watermark("DRAFT", font="Arial"), tf="text")) == \
        p5_golden(N, "single_strings")


def test_font_option_arial(options):
    options(font="Arial")
    assert p5_out(_base(font="Times New Roman")) == p5_golden(N, "option_arial")


def test_latin_alone_is_that_single_string():
    from rtfreporter._fonts import check_font

    assert check_font({"latin": "Arial"}, "font") == "Arial"


def test_bad_slot_dicts_are_errors():
    with pytest.raises(ValueError, match='unknown font slot.*"asian"'):
        rr.rtftable(JA_DF, font={"latin": "A", "asian": "B"})
    with pytest.raises(ValueError, match="must name a `latin` font"):
        rr.rtftable(JA_DF, font={"east_asian": "MS Mincho"})
    with pytest.raises(ValueError, match="font family"):
        rr.rtftable(JA_DF, font={"latin": "A", "east_asian": ""})
    with pytest.raises(ValueError, match="`latin`"):
        rr.rtf_header([{"l": "x"}], font={"complex": "Arial"})
    with pytest.raises(ValueError, match="unknown font slot"):
        rr.rtf_titles(rr.rtf_document().rtf_tables(rr.rtftable(JA_DF)), ["T"],
                      font={"foo": "x"})
    with pytest.raises(ValueError, match="unknown font slot"):
        rr.rtf_watermark("X", font={"latin": "A", "bad": "B"})
    with pytest.raises(ValueError, match="`latin`"):
        rr.rtf_document(font_table=[{"name": {"hansi": "A"}}])


def test_font_option_without_latin_is_an_error(options):
    options(font={"east_asian": "MS Mincho"})
    with pytest.raises(ValueError, match=r"rtfreporter_options\(font\)` must name a `latin`"):
        rr.rtf_document()


def test_bad_font_lang_is_an_error():
    with pytest.raises(ValueError, match="dict of languages"):
        rr.rtf_document(font_lang="ja")
    with pytest.raises(ValueError, match='unknown language.*"jp"'):
        rr.rtf_document(font_lang={"east_asian": "jp"})
    with pytest.raises(ValueError, match="distinct slots"):
        rr.rtf_document(font_lang={"hansi": "ja"})


@pytest.mark.parametrize("id,doc", [
    ("named_ja", lambda: rr.rtf_document(font_lang={"east_asian": "ja"})
     .rtf_tables(rr.rtftable(JA_DF, border="tfl", font=JA))),
    ("named_ansi", lambda: rr.rtf_document().rtf_tables(rr.rtftable(JA_DF, border="tfl", font=JA))),
    ("lang_ja", lambda: rr.rtf_document(font_lang={"east_asian": "ja"})
     .rtf_tables(rr.rtftable(JA_DF, font=JA))),
    ("lang_zh-Hans", lambda: rr.rtf_document(font_lang={"east_asian": "zh-Hans"})
     .rtf_tables(rr.rtftable(JA_DF, font=JA))),
    ("lang_zh-Hant", lambda: rr.rtf_document(font_lang={"east_asian": "zh-Hant"})
     .rtf_tables(rr.rtftable(JA_DF, font=JA))),
    ("lang_ko", lambda: rr.rtf_document(font_lang={"east_asian": "ko"})
     .rtf_tables(rr.rtftable(JA_DF, font=JA))),
    ("lang_he", lambda: rr.rtf_document(font_lang={"complex": "he"})
     .rtf_tables(rr.rtftable(JA_DF, font={"latin": "Arial", "complex": "David"}))),
    ("two_charsets", lambda: rr.rtf_document(font_lang={"east_asian": "ja"})
     .rtf_tables(rr.rtftable(JA_DF, font={"latin": "MS Gothic", "east_asian": "MS Gothic"}))),
    ("title_text", lambda: rr.rtf_titles(
        rr.rtf_document(font_lang={"east_asian": "ja"}, style=rr.rtf_style(title_format="text"))
        .rtf_tables(rr.rtftable(JA_DF, border="tfl")), ["表 14.1"], font=JA)),
    ("title_table", lambda: rr.rtf_titles(
        rr.rtf_document(font_lang={"east_asian": "ja"}, style=rr.rtf_style(title_format="table"))
        .rtf_tables(rr.rtftable(JA_DF, border="tfl")), ["表 14.1"], font=JA)),
    ("footnote", lambda: rr.rtf_footnotes(
        rr.rtf_document(font_lang={"east_asian": "ja"})
        .rtf_tables(rr.rtftable(JA_DF, border="tfl")), ["注 note"], font=JA)),
    ("bands", lambda: rr.rtf_document(font_lang={"east_asian": "ja"}).rtf_section(
        page=1, header=rr.rtf_header([{"l": "ヘッダ"}], font=JA),
        footer=rr.rtf_footer([{"l": "フッタ"}], font=JA))
     .rtf_tables(rr.rtftable(JA_DF, border="tfl"))),
    ("missing_slot", lambda: rr.rtf_document(
        font_table=[{"name": {"latin": "Courier New", "east_asian": "MS Gothic"}}])
     .rtf_tables(rr.rtftable(JA_DF, border="tfl", font="Arial"))),
    ("hansi", lambda: rr.rtf_document().rtf_tables(
        rr.rtftable(JA_DF, font={"latin": "Arial", "hansi": "Tahoma"}))),
    ("all_langs", lambda: rr.rtf_document(
        font_lang={"latin": "en", "east_asian": "ja", "complex": "ar"})
     .rtf_tables(rr.rtftable(JA_DF, font={"latin": "Arial", "east_asian": "MS Gothic",
                                          "complex": "Arial Unicode"}))),
    ("slotted_default", lambda: rr.rtf_document(font_table=[{"name": JA}],
                                                font_lang={"east_asian": "ja"})
     .rtf_section(page=1, header=rr.rtf_header([{"l": "ヘッダ"}]))
     .rtf_tables(rr.rtftable(JA_DF, border="tfl"))),
    ("config_ko", lambda: rr.rtf_config(
        rr.rtf_document().rtf_tables(rr.rtftable(JA_DF, font=JA)),
        font_lang={"east_asian": "ko"})),
    ("watermark", lambda: rr.rtf_document(
        watermark=rr.rtf_watermark("社外秘", font=JA))
     .rtf_tables(rr.rtftable(JA_DF))),
])
def test_document_as_r(id, doc):
    assert p5_out(doc()) == p5_golden(N, id)


def _head(doc):
    out = p5_out(doc)
    return out.split("\n", 1)[0], out[out.index("{\\fonttbl"):].split("\n", 1)[0]


def test_one_family_default_writes_the_document_font_words(options):
    """FT-DC6806 [FR-DC390]: a document font without slots writes \\adeff and
    the four \\stshf words with its own index; a slotted document's header is
    unchanged (#1110)."""
    head0 = ("{\\rtf1\\ansi\\ansicpg1252\\deff0\\deflang1033"
             "\\adeff0\\stshfdbch0\\stshfloch0\\stshfhich0\\stshfbi0")
    one = rr.rtf_document(font_table=[{"name": "Courier New"}]).rtf_tables(rr.rtftable(JA_DF))
    first, tbl = _head(one)
    assert tbl.startswith("{\\fonttbl{\\f0\\fnil\\fcharset0 Courier New;}}")
    assert first == head0 + "\\uc1"
    # a default from the font option is the same
    options(font="Arial")
    first, tbl = _head(rr.rtf_document().rtf_tables(rr.rtftable(JA_DF)))
    assert tbl.startswith("{\\fonttbl{\\f0\\fnil\\fcharset0 Arial;}}")
    assert first == head0 + "\\uc1"
    options(font="Courier New")
    # a second family an element asks for does not move the default's index
    first, tbl = _head(rr.rtf_titles(one, ["T"], font="Arial"))
    assert tbl.startswith("{\\fonttbl{\\f0\\fnil\\fcharset0 Courier New;}"
                          "{\\f1\\fnil\\fcharset0 Arial;}}")
    assert first == head0 + "\\uc1"
    # the language words follow the font words, as in a slotted document
    first, _ = _head(rr.rtf_config(one, font_lang={"east_asian": "ja", "complex": "ar"}))
    assert first == head0 + "\\deflangfe1041\\adeflang1025\\uc1"
    # a slotted default: the header it wrote before, byte for byte
    four = {"latin": "Arial", "east_asian": "MS Gothic", "complex": "Arial", "hansi": "Calibri"}
    first, _ = _head(rr.rtf_document(font_table=[{"name": four}]).rtf_tables(rr.rtftable(JA_DF)))
    assert first == ("{\\rtf1\\ansi\\ansicpg1252\\deff0\\deflang1033\\adeff0\\stshfdbch2"
                     "\\stshfloch0\\stshfhich1\\stshfbi0\\uc1")
    first, _ = _head(rr.rtf_document(font_table=[{"name": JA}], font_lang={"east_asian": "ja"})
                     .rtf_tables(rr.rtftable(JA_DF)))
    assert first == ("{\\rtf1\\ansi\\ansicpg1252\\deff0\\deflang1033\\adeff0\\stshfdbch1"
                     "\\stshfloch0\\stshfhich0\\stshfbi0\\deflangfe1041\\uc1")


def test_normal_style_names_the_default_fonts():
    """FT-DC6809 [FR-DC393]: the style sheet's Normal style names the
    document default's fonts, ending in the latin font (R #1224)."""
    def lines(doc):
        return p5_out(doc).split("\n")

    def ss(ls):
        return [x for x in ls if x.startswith("{\\stylesheet")][0]

    pre = "{\\stylesheet{\\ql\\li0\\ri0"
    # one latin font: its index in every slot, no \\langfe; right after the
    # colour table
    ls = lines(rr.rtf_document(font_table=[{"name": "Courier New"}]).rtf_tables(rr.rtftable(JA_DF)))
    assert ss(ls) == pre + "\\af0\\fs18\\lang1033\\hich\\af0\\dbch\\af0\\loch\\f0 Normal;}}"
    k = [n for n, x in enumerate(ls) if x.startswith("{\\colortbl")][0]
    assert ls[k + 1].startswith("{\\stylesheet")
    # the document's size
    ls = lines(rr.rtf_document(font_table=[{"name": "Courier New"}],
                               style=rr.rtf_style(font_size_half_points=20))
               .rtf_tables(rr.rtftable(JA_DF)))
    assert "\\af0\\fs20\\lang1033" in ss(ls)
    # a latin and an East Asian font, tagged ja
    ls = lines(rr.rtf_document(font_table=[{"name": JA}], font_lang={"east_asian": "ja"})
               .rtf_tables(rr.rtftable(JA_DF)))
    assert ss(ls) == (pre + "\\af0\\fs18\\lang1033\\langfe1041\\hich\\af0\\dbch\\af1"
                      "\\loch\\f0 Normal;}}")
    # without font_lang the family's own language (a known Japanese family)
    ls = lines(rr.rtf_document(font_table=[{"name": JA}]).rtf_tables(rr.rtftable(JA_DF)))
    assert "\\lang1033\\langfe1041\\hich\\af0\\dbch\\af1\\loch\\f0" in ss(ls)
    # four slots
    four = {"latin": "Arial", "east_asian": "MS Gothic", "complex": "Arial Unicode",
            "hansi": "Calibri"}
    ls = lines(rr.rtf_document(font_table=[{"name": four}]).rtf_tables(rr.rtftable(JA_DF)))
    assert ss(ls) == (pre + "\\af3\\fs18\\lang1033\\langfe1041\\hich\\af1\\dbch\\af2"
                      "\\loch\\f0 Normal;}}")
    # a single Japanese font: that font in every slot, with \\langfe1041
    ls = lines(rr.rtf_document(font_table=[{"name": "ＭＳ 明朝"}]).rtf_tables(rr.rtftable(JA_DF)))
    assert ss(ls) == (pre + "\\af0\\fs18\\lang1033\\langfe1041\\hich\\af0\\dbch\\af0"
                      "\\loch\\f0 Normal;}}")


def test_options_set_the_slotted_default(options):
    options(font=JA, font_lang={"east_asian": "ja"})
    assert p5_out(rr.rtf_document().rtf_tables(rr.rtftable(JA_DF))) == p5_golden(N, "options")


def test_rtf_config_clears_font_lang():
    d = rr.rtf_document().rtf_tables(rr.rtftable(JA_DF, font=JA))
    d2 = rr.rtf_config(rr.rtf_config(d, font_lang={"east_asian": "ko"}), font_lang=None)
    assert d2.font_lang is None
    with pytest.raises(ValueError, match="unknown language"):
        rr.rtf_config(d, font_lang={"east_asian": "xx"})


def test_watermark_family():
    from rtfreporter._fonts import watermark_family

    assert watermark_family(JA, "DRAFT") == "Times New Roman"
    assert watermark_family(JA, "社外秘") == "MS Mincho"
    assert watermark_family("Arial", "社外秘") == "Arial"


def test_east_asian_font_counts_wide_characters_as_two():
    from rtfreporter._fonts import ea_wide_count

    r = p5_json(N, "widths")
    mixed = "日本語abcＡ"
    assert rr.text_width_in("0", font="Courier") == [pytest.approx(r["one"])]
    assert rr.text_width_in(mixed, font="Courier") == [pytest.approx(r["mixed"])]
    assert rr.text_width_in(mixed, font={"latin": "Courier", "east_asian": "MS Gothic"}) == \
        [pytest.approx(r["mixed_ea"])]
    assert rr.text_width_in(mixed, font={"latin": "Courier", "complex": "Arial"}) == \
        [pytest.approx(r["mixed_cx"])]
    assert [ea_wide_count(t) for t in ["abc", "あア가", "é", None]] == r["wide"]


def test_option_east_asian_slot_reaches_text_width(options):
    options(font={"latin": "Courier", "east_asian": "MS Gothic"})
    one = rr.text_width_in("0")[0]
    assert rr.text_width_in("日本ab") == [pytest.approx(6 * one)]

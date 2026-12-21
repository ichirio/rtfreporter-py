"""Port of R tests/testthat/test-font-names-cjk.R (#1047): a font family name
that is not ASCII is written as Word writes it -- the bytes of its East Asian
code page as \\'xx, the matching \\fcharset, and {\\*\\falt <Latin name>} for
a common family.

FT-TB8007..8009 rebuild the files a person checked in Word and compare them
byte for byte with R's fixtures (tests/testthat/fixtures/fonts/, copied to
tests/xcheck_golden/p5/font_names_cjk/).  Not ported: FT-TB8010 / FT-TB8011,
which convert those same fixtures with LibreOffice -- the Python files are
those bytes, so what LibreOffice reads from them is R's test.

R's helpers pass ``list(df)``; a list holding one dict of columns reads as
row records in Python's rtf_tables(), so the dict is passed as it is (one
table either way)."""

import pytest

import rtfreporter as rr
from helpers import p5_dir

N = "font_names_cjk"


def _df():
    return {"a": ["x", "y"], "b": ["1", "2"]}


def _ftbl(doc):
    rtf = doc.rtf_tables(rr.rtftable(_df())).generate_rtfreport()
    return next(ln for ln in rtf.replace("\r\n", "\n").split("\n") if "fonttbl" in ln)


def _doc(name, **kw):
    return rr.rtf_document(font_table=[{"name": name}], **kw)


# FT-TB8001 [FR-DC385]
def test_yu_mincho_in_japanese():
    assert _ftbl(_doc("游明朝")) == (
        "{\\fonttbl{\\f0\\fnil\\fcharset128 \\'9f\\'e0\\'96\\'be\\'92\\'a9"
        "{\\*\\falt Yu Mincho};}}")


# FT-TB8002 [FR-DC385]
def test_ms_mincho_fullwidth_letters():
    assert _ftbl(_doc("ＭＳ 明朝")) == (
        "{\\fonttbl{\\f0\\fnil\\fcharset128 \\'82\\'6c\\'82\\'72 \\'96\\'be\\'92\\'a9"
        "{\\*\\falt MS Mincho};}}")


# FT-TB8003 [FR-DC385]
def test_simplified_chinese_and_korean():
    assert _ftbl(_doc("宋体")) == (
        "{\\fonttbl{\\f0\\fnil\\fcharset134 \\'cb\\'ce\\'cc\\'e5{\\*\\falt SimSun};}}")
    assert _ftbl(_doc("맑은 고딕")) == (
        "{\\fonttbl{\\f0\\fnil\\fcharset129 \\'b8\\'bc\\'c0\\'ba \\'b0\\'ed\\'b5\\'f1"
        "{\\*\\falt Malgun Gothic};}}")
    assert _ftbl(_doc("华文楷体")) == (
        "{\\fonttbl{\\f0\\fnil\\fcharset134 \\'bb\\'aa\\'ce\\'c4\\'bf\\'ac\\'cc\\'e5;}}")


# FT-TB8004 [FR-DC385]
def test_unknown_japanese_family():
    assert _ftbl(_doc("ヒラギノ明朝")) == (
        "{\\fonttbl{\\f0\\fnil\\fcharset128 "
        "\\'83\\'71\\'83\\'89\\'83\\'4d\\'83\\'6d\\'96\\'be\\'92\\'a9;}}")
    assert _ftbl(_doc("明朝")) == "{\\fonttbl{\\f0\\fnil\\fcharset128 \\'96\\'be\\'92\\'a9;}}"
    assert _ftbl(_doc("明朝", font_lang={"east_asian": "zh-Hant"})) == \
        "{\\fonttbl{\\f0\\fnil\\fcharset136 \\'a9\\'fa\\'b4\\'c2;}}"


# FT-TB8005 [FR-DC385]
def test_ascii_and_unwritable_names_as_before():
    assert _ftbl(_doc("Arial")) == "{\\fonttbl{\\f0\\fnil\\fcharset0 Arial;}}"
    assert _ftbl(_doc("Café Sans")) == "{\\fonttbl{\\f0\\fnil\\fcharset0 Caf\\u233? Sans;}}"


# FT-TB8006 [FR-DC385]
def test_slot_tagged_japanese():
    doc = rr.rtf_document(font_table=[{"name": {"latin": "Times New Roman",
                                                 "east_asian": "游明朝"}}],
                          font_lang={"east_asian": "ja"})
    txt = doc.rtf_tables(rr.rtftable(_df())).generate_rtfreport()
    assert ("{\\fonttbl{\\f0\\fnil\\fcharset0 Times New Roman;}"
            "{\\f1\\fnil\\fcharset128 \\'9f\\'e0\\'96\\'be\\'92\\'a9{\\*\\falt Yu Mincho};}}") in txt
    assert "\\dbch\\af1\\langfe1041" in txt


# -- the files checked in Word, rebuilt byte for byte (R helper-word-checked.R) --

def _font_data():
    return {"Item": ["日本語の文字", "ASCII text 0123", "治験薬 10 mg"],
            "Value": ["あいうえお", "ABCDE", "≤ 5 µg/mL"]}


def _font_doc(font):
    return rr.rtf_document(font_table=[{"name": font}]).rtf_tables(
        _font_data(), titles=[[f"Font check: {font}", "フォントの確認"]])


def _slot_doc():
    df = {"Item": ["Latin text 0123", "日本語の行"], "Value": ["ABCDE", "あいうえお"]}
    return rr.rtf_document(font_table=[{"name": {"latin": "Courier New",
                                                 "east_asian": "MS Gothic"}}],
                           font_lang={"east_asian": "ja"}).rtf_tables(
        df, titles=[["Slot check: Courier New / MS Gothic", "フォントの確認"]])


def _fixture(name):
    return (p5_dir(N) / name).read_bytes().replace(b"\r", b"")


def _bytes(doc):
    return doc.generate_rtfreport().replace("\r", "").encode("ascii")


@pytest.mark.parametrize("ftid,font,fixture", [
    ("FT-TB8007", "游明朝", "font-ja-yumincho-jpname.rtf"),
    ("FT-TB8008", "ＭＳ 明朝", "font-ja-msmincho-jpname.rtf"),
])
def test_word_checked_font_file(ftid, font, fixture):  # [FR-DC385]
    assert _bytes(_font_doc(font)) == _fixture(fixture)


# FT-TB8009 [FR-DC103 FR-DC121]
def test_word_checked_slot_file():
    fx = _fixture("font-slots-ja-latin.rtf")
    assert _bytes(_slot_doc()) == fx
    lines = fx.decode("ascii").split("\n")
    assert lines[1] == ("{\\fonttbl{\\f0\\fnil\\fcharset0 Courier New;}"
                        "{\\f1\\fnil\\fcharset128 MS Gothic;}}")
    run = "\\rtlch\\af0\\ltrch\\hich\\af0\\dbch\\af1\\langfe1041\\loch\\f0 "
    assert run + "Latin text 0123\\cell" in next(ln for ln in lines if "Latin text 0123" in ln)
    assert (run + "\\u26085?\\u26412?\\u-30050?\\u12398?\\u-30644?\\cell"
            in next(ln for ln in lines if "\\u26085?" in ln))

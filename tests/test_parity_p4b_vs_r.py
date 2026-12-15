"""P4b of the parity plan, byte for byte with R
(``data-raw/xcheck/parity_p4b_r.R`` writes ``tests/xcheck_golden/parity_p4b/``):
fonts per script slot -- a dict of families, R's named vector -- on the font
table, a table, the titles and footnotes, a header band, rtf_style() and a
watermark, and an East Asian family name in the font table."""

from pathlib import Path

import pytest

import rtfreporter as rr

GOLDEN = Path(__file__).parent / "xcheck_golden" / "parity_p4b"


def _golden(name):
    return (GOLDEN / f"{name}.rtf").read_text(encoding="ascii").replace("\r\n", "\n")


def _out(doc):
    return doc.generate_rtfreport().replace("\r\n", "\n")


df = {"Item": ["Age", "年齢"], "Value": ["54.2", "五十"]}
slot = {"latin": "Times New Roman", "east_asian": "MS Mincho"}
gothic = {"latin": "Arial", "east_asian": "MS Gothic"}
jp_name = "ＭＳ 明朝"


def test_font_table_slotted():
    doc = rr.rtf_document(font_table=[{"name": slot}]).rtf_tables(rr.rtftable(df))
    assert _out(doc) == _golden("font_table_slotted")


def test_font_table_slotted_with_languages():
    doc = (rr.rtf_document(font_table=[{"name": slot}], font_lang={"east_asian": "ja"})
           .rtf_tables(rr.rtftable(df)))
    assert _out(doc) == _golden("font_table_slotted_lang")


def test_table_font_slotted():
    doc = rr.rtf_document().rtf_tables(rr.rtftable(df, font=gothic))
    assert _out(doc) == _golden("table_font_slotted")


def test_blocks_and_band_font_slotted():
    doc = (rr.rtf_document()
           .rtf_section(header=rr.rtf_header([{"l": "試験 XYZ"}], font=gothic))
           .rtf_tables(rr.rtftable(df), titles=[["表 14.1.1"]], footnotes=[["注"]]))
    doc = rr.rtf_titles(doc, [["表 14.1.1"]], font=slot)
    doc = rr.rtf_footnotes(doc, [["注"]],
                           font={"latin": "Arial", "complex": "Arial Unicode MS"})
    assert _out(doc) == _golden("blocks_font_slotted")


def test_style_font_slotted():
    doc = rr.rtf_document(style=rr.rtf_style(font=slot)).rtf_tables(rr.rtftable(df))
    assert _out(doc) == _golden("style_font_slotted")


def test_watermark_font_slotted():
    doc = (rr.rtf_document(watermark=rr.rtf_watermark("社外秘", font=slot))
           .rtf_tables(rr.rtftable(df)))
    assert _out(doc) == _golden("watermark_slotted")


def test_font_table_east_asian_name():
    doc = (rr.rtf_document(font_table=[{"name": {"latin": "Courier New", "east_asian": jp_name}}],
                           font_lang={"east_asian": "ja"})
           .rtf_tables(rr.rtftable(df)))
    assert _out(doc) == _golden("font_table_cjk_name")


@pytest.mark.parametrize("font,msg", [
    ({"east_asian": "MS Mincho"}, "must name a `latin` font"),
    ({"latin": "Arial", "greek": "X"}, 'unknown font slot(s) "greek"'),
    ({"latin": ""}, "a single font family name, or a dict"),
])
def test_font_slot_checks(font, msg):
    with pytest.raises(ValueError, match=msg.replace("(", r"\(").replace(")", r"\)")):
        rr.rtftable(df, font=font)


# -- styled band rows and footnote rows ---------------------------------------


def test_band_rows_styled():
    doc = (rr.rtf_document()
           .rtf_section(
               header=rr.rtf_header([
                   {"columns": {"l": "Protocol XYZ-001", "r": "Page {AUTO_PAGE}"},
                    "bold": True, "color": "#C00000"},
                   {"columns": {"c": "Fictional data"}, "italic": True, "underline": True,
                    "row_height_twips": 400,
                    "border": rr.rtf_border(bottom=rr.rtf_border_line(color="#1F4E79"))},
                   {"l": "plain row"}]),
               footer=rr.rtf_footer([
                   {"columns": {"r": "Program: t_dm.R"}, "border": rr.rtf_border(top=True)},
                   {"l": "Final"}], color="#7F7F7F"))
           .rtf_tables(rr.rtftable(df)))
    assert _out(doc) == _golden("band_rows_styled")


def test_footnote_rows_styled():
    doc = rr.rtf_document().rtf_tables(rr.rtftable(df), footnotes=[[
        {"columns": {"l": "Note: fictional data."}, "border": rr.rtf_border(top=True),
         "bold": True},
        {"columns": {"l": "Source: listing 16.2.1", "r": "Page {AUTO_PAGE}"},
         "row_height_twips": 300, "italic": True,
         "border": rr.rtf_border(bottom=rr.rtf_border_line(style="double", color="#00B050"))},
        "plain"]])
    assert _out(doc) == _golden("footnote_rows_styled")


@pytest.mark.parametrize("row,msg", [
    ({"columns": {"l": "x"}, "bold": "yes"}, "`rtf_header()` row 1's `bold` must be True or False."),
    ({"columns": {"l": "x"}, "border": "top"},
     "`rtf_header()` row 1's `border` must be None or an rtf_border() object."),
    ({"columns": {"l": "x"}, "color": "red"}, "`rtf_header()` row 1's `color` must be None"),
])
def test_band_row_checks(row, msg):
    with pytest.raises(ValueError, match=msg.replace("(", r"\(").replace(")", r"\)")):
        rr.rtf_header([row])


def test_footnote_row_keys_checked():
    with pytest.raises(ValueError, match="`rtf_footnotes\\(\\)` row 1: a row given as a dict"):
        (rr.rtf_document().rtf_tables(rr.rtftable(df), footnotes=[[
            {"columns": {"l": "x"}, "color": "#FF0000"}]]).generate_rtfreport())


# -- print() of a table --------------------------------------------------------

dm = {
    "Characteristic": ["Age (years)", "  Mean (SD)", "  Median", "Sex", "  Female, n (%)",
                       "  Male, n (%)"],
    "Drug A": ["", "54.2 (11.3)", "55.0", "", "31 (51.7%)", "29 (48.3%)"],
    "Drug B": ["", "56.8 (10.1)", "57.5", "", "27 (46.6%)", "31 (53.4%)"],
}


def _tables():
    return {
        "plain": rr.rtftable(dm),
        "tfl": rr.rtftable(dm, border="tfl", col_rel_width=[2, 1, 1],
                           col_spec=[{"col": 1, "align": "center"},
                                     {"col": 2, "align": "right"}]),
        "span": rr.rtftable(dm, border="tfl", col_header=rr.rtf_col_header(
            [rr.col_cell(0, ""), rr.col_cell((1, 2), "Treatment arm")],
            ["Characteristic", "Drug A\nN = 60", "Drug B\nN = 58"])),
        "wide": rr.rtftable(df),
    }


def _r_print(key):
    import json

    txt = json.loads((GOLDEN / "print.json").read_text(encoding="utf-8"))[key]
    # the one documented difference: positions are 0-based (R: "col 1")
    return txt.replace("  Row title:  col 1", "  Row title:  col 0")


@pytest.fixture
def utf8_console(monkeypatch):
    import io
    import sys

    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(io.BytesIO(), encoding="utf-8"))


@pytest.mark.parametrize("name", ["plain", "tfl", "span", "wide"])
def test_print_table_as_r(name, utf8_console):
    tbl = _tables()[name]
    assert str(tbl) + "\n" == _r_print(name)
    assert "\n".join(tbl.format(3)) == _r_print(name + "_n3").split("\n\n<rtftable>")[0]


@pytest.mark.parametrize("name", ["plain", "tfl", "span", "wide"])
def test_print_table_ascii_as_r(name):
    old = rr.rtfreporter_options(print_ascii=True)
    try:
        assert str(_tables()[name]) + "\n" == _r_print(name + "_ascii")
    finally:
        rr.rtfreporter_options(**old)


def test_summary_table_as_r():
    assert _tables()["tfl"].summary() + "\n" == _r_print("summary_tfl")


def test_plot_table():
    mpl = pytest.importorskip("matplotlib")
    mpl.use("Agg")
    ax = _tables()["span"].plot()
    assert ax.get_title() == "<rtftable> 3 col x 6 data rows"

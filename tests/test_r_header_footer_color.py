"""Port of R tests/testthat/test-header-footer-color.R: the text colour of a
header or footer band, and of one of its rows (R #42), and of a title row
(R #986).  The documents are compared byte for byte with R's
(data-raw/xcheck/p5b_assemble_r.R writes tests/xcheck_golden/p5b_assemble/)."""

import re
from pathlib import Path

import pytest

import rtfreporter as rr

D = Path(__file__).parent / "xcheck_golden" / "p5b_assemble" / "header_footer_color"


def _golden(id):
    return (D / f"{id}.rtf").read_bytes().decode("ascii").replace("\r\n", "\n")


def _out(doc):
    return doc.generate_rtfreport().replace("\r\n", "\n")


def _doc(header=None, footer=None):
    return (rr.rtf_document().rtf_section(header=header, footer=footer)
            .rtf_tables({"A": [1]}))


def _colortbl(txt):
    tbl = re.search(r"\{\\colortbl[^}]*\}", txt)[0]
    return tbl, re.sub(r"^\{\\colortbl;", "", tbl).split(";")


# R: FT-DC224 [FR-DC295 FR-DC296] "a band's colour, and a row's over it, are
# written and in the colour table"
def test_band_colour_and_row_colour_in_the_colour_table():
    txt = _out(_doc(
        header=rr.rtf_header([{"l": "Protocol XYZ", "r": "Page {PAGE}"},
                              {"columns": {"l": "DRAFT"}, "color": "#c00000"}],
                             color="#7F7F7F"),
        footer=rr.rtf_footer([{"l": "Confidential"}], color="#7F7F7F")))
    assert txt == _golden("band_color")
    assert "\\red127\\green127\\blue127;" in txt
    assert "\\red192\\green0\\blue0;" in txt
    _, entries = _colortbl(txt)
    grey = entries.index("\\red127\\green127\\blue127") + 1
    red = entries.index("\\red192\\green0\\blue0") + 1
    assert f"\\cf{grey} Protocol XYZ\\cf1 " in txt
    assert f"\\cf{grey} Page 1\\cf1 " in txt
    assert f"\\cf{red} DRAFT\\cf1 " in txt
    assert f"\\cf{grey} Confidential\\cf1 " in txt
    plain = _out(_doc(header=rr.rtf_header([{"l": "Protocol XYZ"}])))
    assert plain == _golden("band_plain")
    assert not re.search(r"\\cf[0-9]+ Protocol", plain)


# R: FT-DC225 [FR-DC297] "a colour that is not one 6-digit hex string is
# refused" (R's NA_character_ has no Python value: None is R's NULL)
def test_band_colour_must_be_a_hex_string():
    msg = "must be None or a 6-digit hex colour"
    for bad in ["red", "#FFF", ["#000000", "#FFFFFF"], 1]:
        with pytest.raises(ValueError, match=msg):
            rr.rtf_header([{"l": "x"}], color=bad)
        with pytest.raises(ValueError, match=msg):
            rr.rtf_footer([{"l": "x"}], color=bad)
    with pytest.raises(ValueError, match=re.escape("`rtf_header()` row 2's `color` must be None")):
        rr.rtf_header([{"l": "x"}, {"columns": {"l": "y"}, "color": "red"}])


# R: FT-DC5107 [FR-DC384] "a title row's colour that is not one 6-digit hex
# string is refused (#986)"
def test_title_row_colour_must_be_a_hex_string():
    def write_with(titles):
        doc = rr.rtf_document().rtf_tables({"A": [1]})
        return _out(rr.rtf_titles(doc, titles))

    msg = '`color` must be None or a 6-digit hex colour such as "#7F7F7F".'
    for bad in ["red", "#FFF", ["#000000", "#FFFFFF"], 1]:
        with pytest.raises(ValueError, match=re.escape(msg)):
            write_with([[{"text": "T", "color": bad}]])
    out = write_with([[{"text": "T", "color": "#c00000"}, {"text": "S", "color": "#7f7f7f"}]])
    assert out == _golden("title_colors")
    tbl, _ = _colortbl(out)
    assert "NA" not in tbl
    assert "\\red192\\green0\\blue0;" in tbl
    assert "\\red127\\green127\\blue127;" in tbl

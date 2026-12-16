"""Port of R tests/testthat/test-band-row-emphasis.R: a page header / footer
band row given as a dict takes ``bold`` / ``italic`` / ``underline``, each
applied to every cell of that row only (R GAPS G14); footnote rows of the
form ``{"columns": ...}`` share the code.  The documents are compared byte for
byte with R's (data-raw/xcheck/p5b_assemble_r.R)."""

import re
from pathlib import Path

import pytest

import rtfreporter as rr

D = Path(__file__).parent / "xcheck_golden" / "p5b_assemble" / "band_row_emphasis"
DF = {"A": ["1", "2"], "B": ["x", "y"]}


def _golden(id):
    return (D / f"{id}.rtf").read_bytes().decode("ascii").replace("\r\n", "\n")


def _render(doc):
    return doc.generate_rtfreport().replace("\r\n", "\n")


def _doc(header=None, footer=None, footnotes=None):
    doc = rr.rtf_document().rtf_section(page=1, header=header, footer=footer).rtf_tables(DF)
    if footnotes is not None:
        doc = rr.rtf_footnotes(doc, [footnotes])
    return doc


def _band(txt, which="header"):
    g = re.search(rf"\{{\\{which} [^\n]*", txt)[0]
    return [r for r in g.split("\\row") if "\\trowd" in r]


def _has(row, word):
    return f"\\{word} " in row


# R: "bold / italic / underline are written in that row's cells only"
def test_emphasis_in_that_rows_cells_only():
    txt = _render(_doc(rr.rtf_header([
        {"l": "Example Pharma", "r": "Page {PAGE}"},
        {"columns": {"l": "Protocol: EXP-001", "c": "ITT", "r": "Draft"},
         "bold": True, "italic": True, "underline": True},
        {"c": "Table 14.1.1"}])))
    assert txt == _golden("header_row")
    b = _band(txt)
    assert len(b) == 3
    for w in ("b", "i", "ul"):
        assert not _has(b[0], w)
        assert _has(b[1], w)
        assert not _has(b[2], w)
    cells = [c for c in b[1].split("\\cell") if re.search("Protocol|ITT|Draft", c)]
    assert len(cells) == 3
    assert all("\\b \\i \\ul " in c for c in cells)
    assert all("\\ulnone \\i0 \\b0 " in c for c in cells)


# R: "each field stands alone, and a footer row takes them too"
def test_each_field_alone_and_in_a_footer():
    txt = _render(_doc(footer=rr.rtf_footer([
        {"columns": {"l": "Confidential"}, "italic": True},
        {"columns": {"r": "Example Pharma"}, "underline": True}])))
    assert txt == _golden("footer_rows")
    b = _band(txt, "footer")
    assert len(b) == 2
    assert _has(b[0], "i")
    assert not (_has(b[0], "b") or _has(b[0], "ul"))
    assert _has(b[1], "ul")
    assert not (_has(b[1], "b") or _has(b[1], "i"))


# R: "the fields work with the row's border, colour and tokens and markup"
def test_fields_with_border_colour_tokens_and_markup():
    txt = _render(_doc(rr.rtf_header([
        {"columns": {"l": "Study ^{a} {AUTO_PAGE}", "r": "Page {PAGE} of {TOTAL_PAGES}"},
         "bold": True, "color": "#C00000", "border": rr.rtf_border(bottom=True)},
        {"l": "Example Pharma"}])))
    assert txt == _golden("with_border_color_tokens")
    b = _band(txt)
    assert len(b) == 2
    r = b[0]
    assert _has(r, "b")
    assert "\\clbrdrb" in r
    assert re.search(r"\\cf[0-9]+ \\b ", r)
    assert "\\super" in r
    assert "^{" not in r
    assert "\\chpgn" in r
    assert "{AUTO_PAGE}" not in r
    assert "Page 1 of 1" in r
    assert re.search(r"\\b .*\\super.*\\chpgn.*\\b0 ", r)
    assert not _has(b[1], "b")


# R: "bold = FALSE and the fields left out write the same RTF"
def test_false_and_left_out_are_the_same():
    plain = [{"columns": {"l": "Example Pharma", "r": "Page {PAGE}"}}, {"c": "Draft"}]
    false = [{"columns": {"l": "Example Pharma", "r": "Page {PAGE}"},
              "bold": False, "italic": False, "underline": False}, {"c": "Draft"}]
    a = _render(_doc(rr.rtf_header(plain)))
    assert a == _render(_doc(rr.rtf_header(false)))
    assert a == _golden("plain_rows")


# R: "a bad bold / italic / underline stops, naming the row" (R's
# italic = NA has no Python value: None leaves the field out)
def test_a_bad_field_stops_naming_the_row():
    with pytest.raises(ValueError, match=re.escape(
            "`rtf_header()` row 2's `bold` must be True or False.")):
        rr.rtf_header([{"l": "a"}, {"columns": {"l": "b"}, "bold": "yes"}])
    with pytest.raises(ValueError, match=re.escape(
            "`rtf_header()` row 1's `underline` must be True or False.")):
        rr.rtf_header([{"columns": {"l": "b"}, "underline": [True, False]}])
    with pytest.raises(ValueError, match=re.escape("row 1's `bold` must be True or False")):
        rr.rtf_header([{"columns": {"l": "b"}, "bold": 1}])
    with pytest.raises(ValueError, match=re.escape(
            "`rtf_footnotes()` row 2's `bold` must be True or False.")):
        _render(_doc(footnotes=["a", {"columns": {"l": "b"}, "bold": "x"}]))


# R: "a footnote row list(columns = ) takes the fields, in both forms"
def test_footnote_row_takes_the_fields_in_both_forms():
    txt = _render(_doc(footnotes=[
        "Note 1",
        {"columns": {"l": "Source: ADSL", "r": "Example Pharma"},
         "bold": True, "underline": True}]))
    assert txt == _golden("footnote_row")
    rows = txt.split("\\row")
    r1 = next(r for r in rows if "Note 1" in r)
    r2 = next(r for r in rows if "Source: ADSL" in r)
    assert not _has(r1, "b")
    assert _has(r2, "b") and _has(r2, "ul")
    assert not _has(r2, "i")
    assert "\\b \\ul Example Pharma" in r2

    doc = (rr.rtf_document(style=rr.rtf_style(footnote_format="text"))
           .rtf_tables(DF)
           .rtf_footnotes([["Note 1", {"columns": "Source: ADSL", "italic": True}]]))
    txt = _render(doc)
    assert txt == _golden("footnote_text")
    assert "\\i Source: ADSL\\i0 " in txt
    assert "\\i Note 1" not in txt

    # (R "columns =": the message names the keys as a Python dict has them)
    with pytest.raises(ValueError, match=re.escape(
            "takes columns=, row_height_twips=, border=, bold=, italic= and underline=")):
        _render(_doc(footnotes=[{"columns": {"l": "b"}, "bolder": True}]))

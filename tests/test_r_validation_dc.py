"""R tests/testthat/test-validation-dc.R, ported (P5d batch d).

Each test names its R block.  R's c(l = "x") band rows are dicts here, a
list of them a list of dicts; R's options(rtfreporter.x = ) is
rtfreporter_options(x=).
"""

import re

import pytest

import rtfreporter as rr


def _rs(doc):
    """The document rendered to text (R's .render_to_string())."""
    return rr.generate_rtfreport(doc).replace("\r\n", "\n")


def _vg_doc(header=None, footer=None, doc=None):
    """A one-table document with the given header and footer (R's .vg_doc())."""
    doc = rr.rtf_section(doc if doc is not None else rr.rtf_document(), page=1,
                         header=header, footer=footer)
    return rr.rtf_tables(doc, [rr.rtftable({"A": ["a1", "a2"], "B": ["b1", "b2"]})])


def _vg_band(doc, band="header"):
    s = _rs(doc)
    m = re.search(r"\{\\" + band + r" [^\n]*", s)
    return m.group(0) if m else ""


def _vg_rows(s, text):
    """The table rows of `s` that carry `text` (R's .vg_rows())."""
    return [r for r in re.findall(r"\\trowd.*?\\row", s, flags=re.S) if text in r]


def _vg_titled():
    doc = rr.rtf_section(rr.rtf_document(), page=1, header=rr.rtf_header({"l": "HDR"}),
                         footer=None)
    return rr.rtf_tables(doc, [rr.rtftable({"A": ["a1 >= 1", "a2"], "B": ["b1", "b2"]})],
                         titles=["TTL"], footnotes=["FNT"])


@pytest.fixture
def opts():
    """Set rtfreporter options for one test, restored after it."""
    saved = []

    def set_(**kw):
        saved.append(rr.rtfreporter_options(**kw))
    yield set_
    for old in reversed(saved):
        rr.rtfreporter_options(**old)


# R: FT-DC219 [FR-DC136 FR-DC137]
def test_rtf_config_refuses_a_bad_watermark_and_font_lang():
    doc = rr.rtf_document()
    with pytest.raises((TypeError, ValueError)) as e:
        rr.rtf_config(doc, watermark=[1, 2])
    # Python has no NA: None is "none" (R: "or NULL / NA for none.")
    assert ("`watermark` must be an rtf_watermark object, a single string, or None for none."
            in str(e.value))
    with pytest.raises((TypeError, ValueError)) as e:
        rr.rtf_config(doc, font_lang="ja")
    # R: "a named character vector of languages per font slot"
    assert "`font_lang` must be a dict of languages per font slot" in str(e.value)
    # the valid forms pass through
    assert isinstance(rr.rtf_config(doc, watermark="DRAFT"), rr.RtfDocument)
    assert isinstance(rr.rtf_config(doc, font_lang={"east_asian": "ja"}), rr.RtfDocument)


# R: FT-DC220 [FR-DC166 FR-DC167]
def test_a_section_keeps_the_previous_band_and_an_empty_header_is_a_blank_band():
    t1, t2, t3 = rr.rtftable({"a": [1]}), rr.rtftable({"b": [2]}), rr.rtftable({"c": [3]})
    doc = rr.rtf_document()
    doc = rr.rtf_section(doc, page=1, header=rr.rtf_header("HDRONE"),
                         footer=rr.rtf_footer("FTRONE"))
    doc = rr.rtf_section(doc, page=2)
    doc = rr.rtf_section(doc, page=3, header=rr.rtf_header(""))
    s = _rs(rr.rtf_tables(doc, [t1, t2, t3]))
    # the header is written for the first and second section (inherited), the
    # third has a band with nothing in it; the footer reaches all three
    assert s.count("HDRONE") == 2
    assert s.count("FTRONE") == 3
    assert len(re.findall(r"\\header\b", s)) == 3
    # the first section's None leaves its pages without a header
    doc0 = rr.rtf_tables(rr.rtf_section(rr.rtf_document(), page=1), [t1])
    assert len(re.findall(r"\\header\b", _rs(doc0))) == 0


# R: FT-DC222 [FR-DC255 FR-DC256 FR-DC257 FR-DC259]
def test_rtf_replace_text_encoding_literal_match_and_guards(tmp_path):
    p = tmp_path / "p.rtf"
    p.write_bytes("café DRAFT".encode("latin-1"))
    rr.rtf_replace_text(str(p), "DRAFT", "FINAL", encoding="latin1", backup=False)
    assert p.read_bytes().decode("latin-1") == "café FINAL"
    # literal matching: text split by a control word is not matched
    q = tmp_path / "q.rtf"
    q.write_bytes(b"DR\\b0 AFT and DRAFT")
    rr.rtf_replace_text(str(q), "DRAFT", "FINAL", backup=False)
    assert q.read_bytes() == b"DR\\b0 AFT and FINAL"
    # the guards
    for bad in (["a", "b"], 1):
        with pytest.raises((TypeError, ValueError)) as e:
            rr.rtf_replace_text(bad, "x", "y")
        assert str(e.value) == "`input_file` must be a single file path."
    for args in ((str(q),), (str(q), "x")):
        with pytest.raises((TypeError, ValueError)) as e:
            rr.rtf_replace_text(*args)
        assert str(e.value) == "Both `target` and `replacement` must be supplied."


# R: FT-DC241 [FR-DC325 FR-DC326] (completes
# tests/test_xcheck_vs_r.py::test_matches_r_byte_for_byte[header_and_footer_bands])
def test_band_cells_by_name_and_the_band_rule():
    h = _vg_band(_vg_doc(rr.rtf_header({"l": "HL", "r": "HR"})))
    assert "\\cellx6840\\cellx13680\\ql\\li0\\ri0 HL\\cell\\qr\\li0\\ri0 HR\\cell\\row" in h
    h = _vg_band(_vg_doc(rr.rtf_header([{"l": "R1"}, {"c": "R2"}])))
    assert len(re.findall(r"\\row", h)) == 2
    assert "\\qc\\li0\\ri0 R2\\cell" in h
    f = _vg_band(_vg_doc(footer=rr.rtf_footer({"l": "FL", "c": "FC", "r": "FR"})), "footer")
    assert "\\ql\\li0\\ri0 FL\\cell\\qc\\li0\\ri0 FC\\cell\\qr\\li0\\ri0 FR\\cell" in f
    with pytest.raises((TypeError, ValueError)) as e:
        rr.rtf_header({"left": "x"})
    # the row counted from 1, as the band's other row messages count it
    assert str(e.value) == ("`rtf_header()` row 1: a cell may only be named l, c or r "
                            "(left, centre, right); got 'left'.  e.g. "
                            '{"l": "Protocol", "r": "Page {AUTO_PAGE}"}.')
    with pytest.raises((TypeError, ValueError)) as e:
        rr.rtf_footer(1)
    # R: "a named character vector or list of named vectors"
    assert str(e.value) == "`rows` must be a dict of named cells or a list of them."
    # border: none on the header, a top rule on the footer by default
    assert "clbrdr" not in _vg_band(_vg_doc(rr.rtf_header({"l": "H"})))
    h = _vg_band(_vg_doc(rr.rtf_header({"l": "H"}, border=rr.rtf_border(bottom=True))))
    assert "\\clbrdrb\\brdrs\\brdrw15\\cellx13680" in h
    with pytest.raises((TypeError, ValueError)) as e:
        rr.rtf_footer("x", border="top")
    assert str(e.value) == "`border` must be None or an rtf_border object."


# R: FT-DC242 [FR-DC327 FR-DC328 FR-DC330]
def test_band_width_font_size_and_padding():
    h = _vg_band(_vg_doc(rr.rtf_header({"l": "HL", "r": "HR"}, width=0.5)))
    assert "\\cellx3420\\cellx6840\\ql" in h
    f = _vg_band(_vg_doc(footer=rr.rtf_footer({"l": "F"}, width=6000)), "footer")
    assert "\\cellx6000\\ql" in f
    f = _vg_band(_vg_doc(footer=rr.rtf_footer({"l": "F"}, width_twips=4000, width="page")),
                 "footer")
    assert "\\cellx4000\\ql" in f
    h = _vg_band(_vg_doc(rr.rtf_header({"l": "H"}, width_twips=5000)))
    assert "\\cellx5000\\ql" in h
    # font size: on the cells, the row height following it
    h = _vg_band(_vg_doc(rr.rtf_header({"l": "H"}, font_size_half_points=24)))
    assert "\\trrh290" in h and "\\fs24 H\\cell" in h
    f = _vg_band(_vg_doc(footer=rr.rtf_footer({"l": "F"}, font_size_half_points=16)), "footer")
    assert "\\trrh210" in f and "\\fs16 F\\cell" in f
    # left / right padding
    h = _vg_band(_vg_doc(rr.rtf_header({"l": "H"}, cell_padding_left_twips=77,
                                       cell_padding_right_twips=88)))
    assert "\\ql\\li77\\ri88 H\\cell" in h
    f = _vg_band(_vg_doc(footer=rr.rtf_footer({"l": "F"}, cell_padding_left_twips=5,
                                              cell_padding_right_twips=6)), "footer")
    assert "\\ql\\li5\\ri6 F\\cell" in f


# R: FT-DC243 [FR-DC329]
def test_a_bands_markup_is_its_own_none_inheriting_the_documents():
    h = _vg_band(_vg_doc(rr.rtf_header({"l": "H >= 1"}, markup="relational")))
    assert "H \\u8805? 1\\cell" in h
    assert "H >= 1\\cell" in _vg_band(_vg_doc(rr.rtf_header({"l": "H >= 1"})))
    f = _vg_band(_vg_doc(footer=rr.rtf_footer({"l": "x^{2}"})), "footer")
    assert "x{\\super 2}\\cell" in f
    f = _vg_band(_vg_doc(footer=rr.rtf_footer({"l": "x^{2}"}, markup="none")), "footer")
    assert "x^\\{2\\}\\cell" in f


# R: FT-DC244 [FR-DC331] (completes
# tests/test_user_tokens.py::test_drop_empty_rows_leaves_out_a_row_whose_own_tokens_are_empty)
def test_drop_empty_rows_in_header_and_footer():
    def doc(drop):
        return _vg_doc(rr.rtf_header([{"l": "PROT"}, {"l": "<{POP}>"}, {"c": "MID"}],
                                     drop_empty_rows=drop),
                       rr.rtf_footer([{"r": "FOOT"}, {"l": "({POP})"}], drop_empty_rows=drop),
                       doc=rr.rtf_document(tokens={"POP": ""}))

    def nrow(x):
        return len(re.findall(r"\\row", x))
    kept = doc(False)
    assert nrow(_vg_band(kept)) == 3
    assert "<>\\cell" in _vg_band(kept)
    assert nrow(_vg_band(kept, "footer")) == 2
    dropped = doc(True)
    assert nrow(_vg_band(dropped)) == 2
    assert "PROT\\cell" in _vg_band(dropped) and "MID\\cell" in _vg_band(dropped)
    assert nrow(_vg_band(dropped, "footer")) == 1
    with pytest.raises((TypeError, ValueError)) as e:
        rr.rtf_header({"l": "x"}, drop_empty_rows=float("nan"))
    assert str(e.value) == "`drop_empty_rows` must be True or False."


# R: FT-DC245 [FR-DC311]
def test_title_and_footnote_format_and_width_options_reach_the_document(opts):
    s = _rs(_vg_titled())
    assert _vg_rows(s, "TTL") == []                       # text by default
    assert "\\cellx13680\\ql\\li0\\ri0 FNT\\cell" in _vg_rows(s, "FNT")[0]
    opts(title_format="table", title_width=0.5, footnote_width=0.25)
    s = _rs(_vg_titled())
    assert "\\cellx6840" in _vg_rows(s, "TTL")[0]
    assert "\\cellx3420" in _vg_rows(s, "FNT")[0]
    opts(footnote_format="text")
    s = _rs(_vg_titled())
    assert _vg_rows(s, "FNT") == []
    assert "FNT" in s


# R: FT-DC246 [FR-DC315]
def test_font_size_row_height_padding_and_markup_options_reach_the_document(opts):
    s = _rs(_vg_titled())
    assert "\\widowctrl\\fs18" in s
    body = _vg_rows(s, "a1")[0]
    assert "\\trrh230" in body
    assert "\\ql\\li0\\ri0 a1 >= 1\\cell" in body
    opts(font_size_half_points=20, row_height_twips=300, cell_padding_left_twips=33,
         cell_padding_right_twips=44, markup="relational")
    s = _rs(_vg_titled())
    assert "\\widowctrl\\fs20" in s
    body = _vg_rows(s, "a1")[0]
    assert "\\trrh300" in body
    assert "\\ql\\li33\\ri44 a1 \\u8805? 1\\cell" in body
    # the header band takes the row height and padding too
    assert "\\trrh300\\cellx13680\\ql\\li33\\ri44 HDR" in _vg_rows(s, "HDR")[0]


# R: FT-DC247 [FR-DC333]
@pytest.mark.parametrize("bad", [[], {"a": [1]}])
def test_rtf_layout_refuses_what_is_not_a_document(bad):
    with pytest.raises((TypeError, ValueError), match="`doc` must be an rtf_document object"):
        rr.rtf_layout(bad)

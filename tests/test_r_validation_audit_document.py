"""R tests/testthat/test-validation-audit-document.R, ported (P5d batch d).

Each test names its R block.  The R block's expected values are literal in
the R test, so they are written here as R writes them (in Python's terms:
``None`` for ``NULL``, ``True`` / ``False`` for ``TRUE`` / ``FALSE``).
"""

import re

import pytest

import rtfreporter as rr
from rtfreporter import _run_tokens


def _rs(doc, tmp_path=None, **kw):
    """The document rendered to text (R's .au_rs())."""
    return rr.generate_rtfreport(doc, **kw).replace("\r\n", "\n")


def _one(doc=None, header=None, footer=None):
    """A one-table document (R's .au_one())."""
    doc = rr.rtf_tables(doc if doc is not None else rr.rtf_document(),
                        [rr.rtftable({"A": ["a1", "a2"]})])
    if header is None and footer is None:
        return doc
    return rr.rtf_section(doc, page=1, header=header, footer=footer)


def _band(s, band="header"):
    m = re.search(r"\{\\" + band + r" [^\n]*", s)
    return m.group(0) if m else ""


def _n(s, pat):
    return s.count(pat)


# R: FT-DC257 [FR-DC104]
def test_font_table_needs_a_latin_font_and_known_slots():
    with pytest.raises(ValueError, match="`font_table` must name a `latin` font"):
        rr.rtf_document(font_table=[{"name": {"hansi": "A"}}])
    with pytest.raises(ValueError, match=re.escape("`font_table`: unknown font slot(s)")):
        rr.rtf_document(font_table=[{"name": {"latin": "A", "bad": "B"}}])


# R: FT-DC258 [FR-DC107 FR-DC135]
def test_a_page_that_is_not_an_rtf_page_or_a_named_list_is_refused():
    # R's message, with Python's dict and call syntax for R's named list
    msg = ("`page` must be an rtf_page() object or a dict of its settings "
           "(e.g. {\"paper_size\": \"A4\"}), not the string \"a4\".  For a "
           "paper size write page=rtf_page(paper_size=\"a4\").")
    for call in (lambda: rr.rtf_document(page="a4"),
                 lambda: rr.rtf_config(rr.rtf_document(), page="a4")):
        with pytest.raises((TypeError, ValueError)) as e:
            call()
        assert str(e.value) == msg
    with pytest.raises((TypeError, ValueError), match="not an unnamed list"):
        rr.rtf_document(page=[1, 2])
    with pytest.raises((TypeError, ValueError), match="not a numeric"):
        rr.rtf_document(page=3)


# R: FT-DC259 [FR-IX300] (completes tests/test_watermark.py)
def test_a_sections_watermark_overrides_the_documents_na_switches_it_off():
    t2 = [rr.rtftable({"A": [1]}), rr.rtftable({"B": [2]})]
    doc = rr.rtf_section(rr.rtf_tables(rr.rtf_document(watermark="DOCWM"), t2),
                         page=1, header=rr.rtf_header({"l": "H"}))
    # the watermark is written once per section: two sections, both the document's
    s = _rs(rr.rtf_section(doc, page=2, header=rr.rtf_header({"l": "H2"})))
    assert (_n(s, "\\sectd"), _n(s, "DOCWM")) == (2, 2)
    # a section that gives only a watermark is a section: None (R's NA)
    # switches the document's off for it, a string replaces it
    s = _rs(rr.rtf_section(doc, page=2, watermark=None))
    assert (_n(s, "\\sectd"), _n(s, "DOCWM")) == (2, 1)
    s = _rs(rr.rtf_section(doc, page=2, watermark="SECWM"))
    assert (_n(s, "DOCWM"), _n(s, "SECWM")) == (1, 1)


# R: FT-DC260 [FR-DC111 FR-DC112] (completes tests/test_run_tokens.py)
def test_document_program_names_the_program_for_the_run_tokens(capsys):
    doc = _one(rr.rtf_document(program="programs/t_dm.R"),
               footer=rr.rtf_footer({"l": "N={PROGRAM_NAME} D={PROGRAM_DIR}"}))
    s = _rs(doc)
    assert capsys.readouterr().err == ""
    assert "N=t_dm.R D=programs" in s
    msg = "`program` must be a single string: the program's path."
    for bad in (1, ["a.R", "b.R"], float("nan")):
        with pytest.raises((TypeError, ValueError)) as e:
            rr.rtf_document(program=bad)
        assert str(e.value) == msg


# R: FT-DC261 [FR-DC113 FR-DC277] (completes tests/test_run_tokens.py)
def test_program_fallback_is_the_last_resort_said_in_a_message(monkeypatch, capsys, tmp_path):
    old = rr.rtfreporter_options(program=None)
    try:
        monkeypatch.setattr(_run_tokens, "_find_program", lambda: None)
        doc = _one(rr.rtf_document(program_fallback="work/t_fb.R"),
                   footer=rr.rtf_footer({"l": "P={PROGRAM}"}))
        s = _rs(doc)
        assert "program_fallback" in capsys.readouterr().err
        assert "P=work/t_fb.R" in s
        # generate_rtfreport(program_fallback=) overrides the document's
        f = tmp_path / "f.rtf"
        rr.generate_rtfreport(doc, str(f), program_fallback="call.R")
        assert "P=call.R" in f.read_text()
    finally:
        rr.rtfreporter_options(**old)


# R: FT-DC262 [FR-DC115 FR-DC283] (completes tests/test_user_tokens.py)
def test_own_tokens_fill_headers_footers_titles_and_footnotes():
    doc = rr.rtf_document(tokens={"STUDY": "XYZ-9", "N": 12})
    doc = rr.rtf_tables(doc, [rr.rtftable({"A": [1]})])
    doc = rr.rtf_titles(doc, "T={STUDY}")
    doc = rr.rtf_footnotes(doc, "F={STUDY} n={N}")
    doc = rr.rtf_section(doc, page=1, header=rr.rtf_header({"l": "H={STUDY} U={UNSET}"}),
                         footer=rr.rtf_footer({"l": "B={STUDY}"}))
    s = _rs(doc)
    for x in ("T=XYZ-9", "F=XYZ-9 n=12", "H=XYZ-9", "B=XYZ-9"):
        assert x in s, x
    # a token not set is left as written
    assert "UNSET" in s
    assert "{STUDY}" not in s


# R: FT-DC263 [FR-DC117 FR-DC118 FR-DC119 FR-DC120] (completes tests/test_user_tokens.py)
@pytest.mark.parametrize("tokens, msg", [
    ({"study": "x"}, "`tokens`: a token's name is upper case -- a letter, then letters, "
                     "digits or _ (STUDY, DATA_CUTOFF): not `study`."),
    ({"1A": "x"}, "not `1A`"),
    ({"PAGE": "x"}, "`tokens`: {PAGE} is rtfreporter's own token; give yours another name."),
    ({"PROGRAM_FULL": "x"}, "{PROGRAM_FULL}"),
    ({"STUDY": ["a", "b"]}, "`tokens`: `STUDY` is one value (a string or a number)."),
    ({"STUDY": None}, "`tokens`: `STUDY` is one value (a string or a number)."),
])
def test_a_tokens_name_and_value_are_checked(tokens, msg):
    # (R's unnamed list(x) and list(STUDY =, STUDY =) have no dict form)
    with pytest.raises((TypeError, ValueError)) as e:
        rr.rtf_document(tokens=tokens)
    assert msg in str(e.value)


# R: FT-DC264 [FR-DC123 FR-DC271 FR-IX302 FR-DC272 FR-DC275] (completes
# tests/test_r_formals_gaps_49.py)
def test_the_documents_file_the_file_path_that_wins_and_overwrite_false(tmp_path):
    f, g = tmp_path / "f.rtf", tmp_path / "g.rtf"
    doc = _one(rr.rtf_document(file=str(f)))
    # no file_path: the document's own
    assert rr.generate_rtfreport(doc) == str(f)
    assert f.exists()
    # a file_path given wins
    f.unlink()
    rr.generate_rtfreport(doc, str(g))
    assert g.exists() and not f.exists()
    # overwrite = False stops on the document's file that is there
    rr.generate_rtfreport(doc)
    with pytest.raises(FileExistsError,
                       match=re.escape("`file_path` already exists and `overwrite = False`.")):
        rr.generate_rtfreport(doc, overwrite=False)


# R: FT-DC265 [FR-DC124 FR-DC273]
def test_a_file_that_is_not_one_string_is_refused():
    msg = "`file` must be a single string: the RTF file's path."
    for bad in (["a.rtf", "b.rtf"], "", float("nan"), 1):
        with pytest.raises((TypeError, ValueError)) as e:
            rr.rtf_document(file=bad)
        assert str(e.value) == msg
    with pytest.raises((TypeError, ValueError)) as e:
        rr.generate_rtfreport(_one(), file_path=1)
    assert str(e.value) == "`file_path` must be a single string: the RTF file's path."


# R: FT-DC266 [FR-DC339] (completes tests/test_r_font_slots.py)
def test_a_slot_an_element_leaves_out_takes_the_document_defaults_family():
    ft = [{"name": {"latin": "Times New Roman", "east_asian": "MS Mincho"}}]
    s = _rs(rr.rtf_titles(_one(rr.rtf_document(font_table=ft)), "TTL", font="Arial"))
    # Times New Roman f0, MS Mincho f1, Arial f2
    assert "\\rtlch\\af2\\ltrch\\hich\\af2\\dbch\\af1\\loch\\f2 \\b TTL" in s
    assert "\\adeff0\\stshfdbch1\\stshfloch0\\stshfhich0\\stshfbi0" in s
    # a document font with no slots writes them too, each its own index (#1110)
    assert "\\adeff0\\stshfdbch0\\stshfloch0\\stshfhich0\\stshfbi0" in _rs(_one())


# R: FT-DC267 [FR-DC127 FR-DC128 FR-DC129 FR-DC130 FR-IX305]
def test_rtf_config_changes_what_is_passed_merging_page_and_style():
    base = rr.rtf_document(font_table=[{"name": "Arial"}, {"name": "Symbol"}],
                           color_table=["#000000", "#FF0000"],
                           page=rr.rtf_page(paper_size="A4", margin_left_in=1),
                           style=rr.rtf_style(font_size_half_points=20))
    # nothing passed: nothing changes
    same = rr.rtf_config(base)
    assert (same.font_table, same.color_table, same.page, same.style) == \
        (base.font_table, base.color_table, base.page, base.style)
    # font_table and color_table replaced whole
    d = rr.rtf_config(base, font_table=[{"name": "Courier New"}], color_table=["#00FF00"])
    assert [f["name"] if isinstance(f, dict) else f for f in d.font_table] == ["Courier New"]
    assert d.color_table == ["#00FF00"]
    # page merged per key: the paper and the margins stay
    p = rr.rtf_config(base, page={"width_in": 8.27, "height_in": 11.69}).page
    assert (p.width_in, p.height_in, p.margin_left_in) == (8.27, 11.69, 1)
    assert p.paper_size == "A4"
    assert p.orientation == "landscape"
    # style merged key by key
    st = rr.rtf_config(base, style=rr.rtf_style(markup="none")).style
    assert st.shared["font_size_half_points"] == 20
    assert st.shared["markup"] == rr.rtf_style(markup="none").shared["markup"]


# R: FT-DC268 [FR-DC151 FR-DC340]
def test_rtf_page_defaults_given_dimensions_leave_paper_and_orientation_unset(recwarn):
    p = rr.rtf_page()
    assert p.paper_size == "letter"
    assert p.orientation == "landscape"
    assert (p.margin_top_in, p.margin_bottom_in, p.margin_left_in, p.margin_right_in) == \
        (0.75,) * 4
    assert p.width_in is None and p.height_in is None
    assert p.header_dist_in is None and p.footer_dist_in is None
    q = rr.rtf_page(width_in=8.27, height_in=11.69)
    assert q.paper_size is None
    assert q.orientation is None
    # the dimensions decide, with nothing to warn about
    s = _rs(_one(rr.rtf_document(page=q)))
    assert not [w for w in recwarn if "paper_size" in str(w.message)]
    assert "\\paperw11909\\paperh16834" in s
    # a paper_size passed with them is warned about
    with pytest.warns(UserWarning,
                      match=re.escape("Both `paper_size` and `width_in`/`height_in` were supplied")):
        _rs(_one(rr.rtf_document(page=rr.rtf_page(width_in=8.27, height_in=11.69,
                                                  paper_size="letter"))))


# R: FT-DC269 [FR-DC158 FR-DC160] (completes tests/test_arg_checks_vs_r.py)
@pytest.mark.parametrize("kw, msg", [
    ({"width_in": "wide"}, "`width_in` must be a single positive number of inches, or None."),
    ({"height_in": 0}, "`height_in` must be a single positive"),
    ({"margin_top_in": -1}, "`margin_top_in` must be a single positive number of inches, or None."),
    ({"margin_right_in": float("nan")}, "`margin_right_in` must be"),
    ({"header_dist_in": [1, 2]}, "`header_dist_in` must be"),
    ({"footer_dist_in": 0}, "`footer_dist_in` must be"),
])
def test_page_sizes_and_margins_are_single_positive_numbers(kw, msg):
    with pytest.raises((TypeError, ValueError)) as e:
        rr.rtf_page(**kw)
    assert msg in str(e.value).replace("NULL", "None")


def _titles_of(doc):
    return [p.get("title") for p in doc._pages]


def _footnotes_of(doc):
    return [p.get("footnote") for p in doc._pages]


# R: FT-DC270 [FR-DC185 FR-DC186 FR-DC187 FR-DC188]
def test_rtf_titles_sets_one_block_per_content_or_one_for_all():
    d = rr.rtf_tables(rr.rtf_document(), [rr.rtftable({"A": [1]}), rr.rtftable({"B": [2]})])
    before = _titles_of(d)
    d2 = rr.rtf_titles(d, ["T1", None])
    assert _titles_of(d2) == ["T1", None]
    assert _titles_of(d) == before  # the original is unchanged
    assert _titles_of(rr.rtf_titles(d, [["C"]])) == [["C"], ["C"]]
    assert _titles_of(rr.rtf_titles(d, [["L1", "L2"]])) == [["L1", "L2"], ["L1", "L2"]]
    assert _n(_rs(d2), "T1") == 1


def _trrh_before(s, text):
    m = re.search(r"\\trrh[0-9]+(?=[^\n]*" + text + ")", s)
    return m.group(0) if m else None


# R: FT-DC271 [FR-DC192 FR-DC193]
def test_a_titles_size_and_height_resolve_together_over_the_documents_style():
    def doc(**kw):
        return rr.rtf_document(style=rr.rtf_style(title_format="table", **kw))

    # the size, over the style's section and shared level
    s = _rs(rr.rtf_titles(_one(doc(titles={"font_size_half_points": 16})), "TTL",
                          font_size_half_points=24))
    assert "\\fs24" in s
    # a size alone takes the height of that size, not the style's height
    own = _trrh_before(_rs(rr.rtf_titles(_one(doc()), "TTL", font_size_half_points=24)), "TTL")
    styled = _trrh_before(_rs(rr.rtf_titles(_one(doc(row_height_twips=500)), "TTL",
                                            font_size_half_points=24)), "TTL")
    assert styled == own
    assert styled != "\\trrh500"
    # an explicit height always wins
    s = _rs(rr.rtf_titles(_one(doc(row_height_twips=500)), "TTL",
                          font_size_half_points=24, row_height_twips=600))
    assert _trrh_before(s, "TTL") == "\\trrh600"


def _raises(call, msg):
    with pytest.raises((TypeError, ValueError)) as e:
        call()
    got = str(e.value)
    assert msg in {got, got.replace("None", "NULL")} or msg in got, got


# R: FT-DC272 [FR-DC197 FR-DC198 FR-DC199 FR-DC200 FR-DC201]
def test_rtf_titles_checks_its_document_its_blocks_and_its_style():
    _raises(lambda: rr.rtf_titles([], ["T"]), "`doc` must be an RtfDocument.")
    _raises(lambda: rr.rtf_titles(rr.rtf_document(), ["T"]),
            "Cannot set titles before any content has been added.  Call rtf_titles() "
            "after rtf_tables() / rtf_figures()")
    d = rr.rtf_tables(rr.rtf_document(), [rr.rtftable({"A": [1]}), rr.rtftable({"B": [2]})])
    _raises(lambda: rr.rtf_titles(d, 1),
            "`titles` must be a list (one block per page) or a string "
            "(one block for every page).")
    _raises(lambda: rr.rtf_titles(d, ["a", "b", "c"]),
            "`titles` has 3 blocks but the document has 2 pages: give one block per "
            "page, or one block (a list of length 1) for every page.")
    _raises(lambda: rr.rtf_titles(d, "T", font_size_half_points=-1),
            "`rtf_titles(font_size_half_points)` must be a single positive integer "
            "(half-points).")
    _raises(lambda: rr.rtf_titles(d, "T", row_height_twips=-1),
            "`rtf_titles(row_height_twips)` must be a single non-negative integer "
            "(twips) or NULL.")
    _raises(lambda: rr.rtf_titles(d, "T", align="middle"),
            "`rtf_titles(align)` must be \"left\", \"center\" or \"right\".")
    _raises(lambda: rr.rtf_titles(d, "T", font=1), "`rtf_titles(font)` must be")


# R: FT-DC273 [FR-DC202 FR-DC203 FR-DC204 FR-DC205 FR-DC209]
def test_rtf_footnotes_sets_one_block_per_content_or_one_for_all():
    d = rr.rtf_tables(rr.rtf_document(), [rr.rtftable({"A": [1]}), rr.rtftable({"B": [2]})])
    before = _footnotes_of(d)
    d2 = rr.rtf_footnotes(d, ["FNONE", None])
    assert _footnotes_of(d2) == ["FNONE", None]
    assert _footnotes_of(d) == before
    assert _n(_rs(d2), "FNONE") == 1
    assert _footnotes_of(rr.rtf_footnotes(d, [["C"]])) == [["C"], ["C"]]
    assert _footnotes_of(rr.rtf_footnotes(d, "Source: ADSL")) == ["Source: ADSL"] * 2
    # an explicit row height wins over the one the size implies
    s = _rs(rr.rtf_footnotes(_one(), "FNX", font_size_half_points=24, row_height_twips=600))
    assert re.search(r"\\trrh600[^\n]*FNX", s)


# R: FT-DC274 [FR-DC213 FR-DC214 FR-DC215 FR-DC216 FR-DC219]
def test_rtf_footnotes_checks_its_document_its_blocks_and_its_style():
    _raises(lambda: rr.rtf_footnotes([], ["F"]), "`doc` must be an RtfDocument.")
    _raises(lambda: rr.rtf_footnotes(rr.rtf_document(), ["F"]),
            "Cannot set footnotes before any content has been added.  Call "
            "rtf_footnotes() after rtf_tables() / rtf_figures()")
    d = rr.rtf_tables(rr.rtf_document(), [rr.rtftable({"A": [1]}), rr.rtftable({"B": [2]})])
    _raises(lambda: rr.rtf_footnotes(d, 1),
            "`footnotes` must be a list (one block per page) or a string "
            "(one block for every page).")
    _raises(lambda: rr.rtf_footnotes(d, ["a", "b", "c"]),
            "`footnotes` has 3 blocks but the document has 2 pages: give one block per "
            "page, or one block (a list of length 1) for every page.")
    _raises(lambda: rr.rtf_footnotes(d, "F", align="middle"),
            "`rtf_footnotes(align)` must be \"left\", \"center\" or \"right\".")
    _raises(lambda: rr.rtf_footnotes(d, "F", font_size_half_points=0),
            "`rtf_footnotes(font_size_half_points)` must be a single positive integer "
            "(half-points).")
    _raises(lambda: rr.rtf_footnotes(d, "F", row_height_twips="x"),
            "`rtf_footnotes(row_height_twips)` must be a single non-negative integer "
            "(twips) or NULL.")


# R: FT-DC275 [FR-DC341] (completes tests/test_r_font_slots.py)
def test_a_bands_font_is_added_to_the_font_table():
    s = _rs(_one(header=rr.rtf_header({"l": "HDR"}, font="Arial")))
    assert "{\\f1\\fnil\\fcharset0 Arial;}" in s
    assert "\\f1" in _band(s)
    s = _rs(_one(footer=rr.rtf_footer({"l": "FTR"},
                                      font={"latin": "Arial", "east_asian": "MS Gothic"})))
    assert "Arial;}" in s and "MS Gothic;}" in s
    # None: the document font, nothing added
    assert "\\f1" not in _rs(_one(header=rr.rtf_header({"l": "HDR"})))


# R: FT-DC276 [FR-DC342]
def test_a_bands_row_height_inherits_the_documents_else_its_font_size():
    def hh(doc):
        m = re.search(r"\\trrh[0-9]+", _band(_rs(doc)))
        return m.group(0) if m else None

    h = rr.rtf_header({"l": "H"})
    base = hh(_one(header=h))
    assert hh(_one(rr.rtf_document(style=rr.rtf_style(row_height_twips=400)),
                   header=h)) == "\\trrh400"
    assert hh(_one(rr.rtf_document(style=rr.rtf_style(header={"row_height_twips": 450})),
                   header=h)) == "\\trrh450"
    old = rr.rtfreporter_options(row_height_twips=350)
    try:
        assert hh(_one(header=h)) == "\\trrh350"
    finally:
        rr.rtfreporter_options(**old)
    # the band's own wins; a size alone recomputes the height
    assert hh(_one(header=rr.rtf_header({"l": "H"}, row_height_twips=500))) == "\\trrh500"
    assert hh(_one(header=rr.rtf_header({"l": "H"}, font_size_half_points=28))) != base


# R: FT-DC277 [FR-DC343] (completes tests/test_arg_checks_vs_r.py: a string,
# not only a negative number, is refused)
@pytest.mark.parametrize("fn", [rr.rtf_header, rr.rtf_footer])
def test_a_bands_twips_arguments_are_single_non_negative_integers(fn):
    for kw, msg in [
        ({"row_height_twips": "a"},
         "`row_height_twips` must be a single non-negative integer (twips) or NULL."),
        ({"width_twips": "x"},
         "`width_twips` must be a single non-negative integer (twips) or NULL."),
        ({"cell_padding_left_twips": -5},
         "`cell_padding_left_twips` must be a single non-negative integer (twips) or NULL."),
        ({"cell_padding_right_twips": [1, 2]}, "`cell_padding_right_twips` must be"),
    ]:
        _raises(lambda kw=kw: fn({"l": "H"}, **kw), msg)
    s = _band(_rs(_one(header=rr.rtf_header({"l": "H"}, width_twips=9000,
                                            cell_padding_left_twips=50))))
    assert "\\cellx9000\\ql\\li50" in s


# R: FT-DC278 [FR-DC344] (completes tests/test_header_footer.py)
def test_rtf_header_and_rtf_footer_return_the_bands_settings():
    h = rr.rtf_header({"l": "A", "r": "B"}, row_height_twips=300)
    for k in ("rows", "border", "width_twips", "width", "row_height_twips"):
        assert hasattr(h, k), k
    assert [dict(r) for r in h.rows] == [{"l": "A", "r": "B"}]
    assert h.row_height_twips == 300
    f = rr.rtf_footer([{"l": "F1"}, {"l": "F2"}])
    assert len(f.rows) == 2
    assert isinstance(f.border, rr.borders.Border)
    assert isinstance(rr.rtf_section(_one(), page=1, header=h, footer=f), rr.RtfDocument)


# R: FT-DC279 [FR-DC345]
def test_a_table_is_cut_into_pages_before_the_styles_row_height_reaches_it():
    big = {"A": [f"row {i:03d}" for i in range(1, 91)]}
    pages = rr.as_rtftables(big, split="group_force", max_rows=30)
    plain = rr.rtf_tables(rr.rtf_document(), pages)
    styled = rr.rtf_tables(
        rr.rtf_document(style=rr.rtf_style(table={"row_height_twips": 1500})), pages)
    assert len(rr.rtf_layout(styled).pages) == len(rr.rtf_layout(plain).pages) == 3
    # the style reaches the table rows all the same
    assert "\\trrh1500" in _rs(styled)


# R: FT-DC280 [FR-DC346] (completes tests/test_r_formals_gaps_49.py)
def test_generate_rtfreport_overwrite_is_true_or_false(tmp_path):
    f = tmp_path / "f.rtf"
    for bad in ("yes", None, [True, False], 1):
        with pytest.raises((TypeError, ValueError)) as e:
            rr.generate_rtfreport(_one(), str(f), overwrite=bad)
        assert str(e.value) in {"`overwrite` must be TRUE or FALSE.",
                                "`overwrite` must be True or False."}
    assert not f.exists()

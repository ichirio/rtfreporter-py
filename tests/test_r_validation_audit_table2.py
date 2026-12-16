"""R tests/testthat/test-validation-audit-table2.R, ported (P5d batch d).

Each test names its R block.  Positions are 0-based here; R's ``rows = ~ Item
== "Age"`` is a function of the row here.
"""


import pytest

import rtfreporter as rr

NB = "    "


def _rows(tbl):
    """The table rows of a one-table document (R's .a3_rows())."""
    s = rr.rtf_tables(rr.rtf_document(), [tbl]).generate_rtfreport().replace("\r\n", "\n")
    return [line for line in s.split("\n") if "\\trowd" in line]


def _has(rows, pat):
    return any(pat in r for r in rows)


def _ae():
    return {"soc": ["Organ class A", "Organ class A", "Organ class B"],
            "pt": ["Term 1", "Term 2", "Term 3"],
            "n": ["3 (2.1%)", "1 (0.7%)", "5 (3.5%)"]}


def _raises(call, msg, exc=(TypeError, ValueError)):
    with pytest.raises(exc) as e:
        call()
    assert msg in str(e.value), str(e.value)


# R: FT-TB755 [FR-TB101]
def test_as_rtftable_is_as_rtftables_split_none_first_page():
    gt = pytest.importorskip("great_tables")
    pd = pytest.importorskip("pandas")
    d = pd.DataFrame({"mpg": ["21.0", "22.8"], "cyl": ["6", "4"], "gear": ["4", "4"]})
    g = gt.GT(d).cols_label(mpg="MPG", cyl="Cyl").cols_align("right", columns=["mpg", "cyl"])
    tbl = rr.as_rtftable(g)
    assert isinstance(tbl, rr.RtfTable)
    assert _rows(tbl) == _rows(rr.as_rtftables(g, split="none")[0])
    assert tbl.col_header[0].labels == ["MPG", "Cyl", "gear"]
    assert [c.align for c in tbl.col_spec[:2]] == ["right", "right"]


# R: FT-TB756 [FR-TB584]
def test_gt_fills_fonts_and_markdown_are_not_carried():
    gt = pytest.importorskip("great_tables")
    pd = pytest.importorskip("pandas")
    from great_tables import loc, style

    d = pd.DataFrame({"lab": ["x1", "x2"], "val": ["1", "2"]})
    g = gt.GT(d).cols_label(lab=gt.md("**Lab**"))
    g = g.tab_style(style.fill("red"), loc.body(columns="val"))
    g = g.tab_style(style.text(font="Arial", size="20px"), loc.body(columns="lab"))
    tbl = rr.as_rtftable(g)
    assert tbl.col_header[0].labels == ["Lab", "val"]
    r = _rows(tbl)
    assert not _has(r, "\\clcbpat")
    assert not _has(r, "\\b ")
    assert not _has(r, "\\fs40")


# R: FT-TB758 [FR-TB587] (completes tests/test_arg_checks_vs_r.py)
def test_rtf_table_style_checks_align_header_align_and_twips():
    _raises(lambda: rr.rtf_table_style(align="middle"),
            '`align` must be "left", "center" or "right".')
    _raises(lambda: rr.rtf_table_style(header_align=3),
            '`header_align` must be "left", "center" or "right".')
    for a in ("row_height_twips", "cell_padding_left_twips", "cell_padding_right_twips"):
        msg = f"`{a}` must be a single non-negative integer (twips) or None."
        for bad in ("a", -5):
            _raises(lambda a=a, bad=bad: rr.rtf_table_style(**{a: bad}), msg)
    s = rr.rtf_table_style(align="right", header_align="left", row_height_twips=300,
                           cell_padding_left_twips=40, cell_padding_right_twips=None)
    assert (s.align, s.header_align) == ("right", "left")
    assert (s.row_height_twips, s.cell_padding_left_twips) == (300, 40)
    assert s.cell_padding_right_twips is None
    assert _has(_rows(rr.rtftable({"a": ["1"]}, style=s)), "\\trrh300")


# R: FT-TB759 [FR-TB445 FR-TB446]
def test_the_rtf_table_style_example_a_header_rule_and_a_last_row_rule():
    tfl_style = rr.rtf_table_style(border_header=rr.rtf_border(top=True, bottom=True),
                                   border_last_row=rr.rtf_border(bottom=True),
                                   header_bold=False, header_align=None)
    r = _rows(rr.rtftable({"Parameter": ["Age"], "Value": ["75.1"]}, style=tfl_style))
    assert len(r) == 2
    assert "\\clbrdrt" in r[0] and "\\clbrdrb" in r[0]
    assert "\\b " not in r[0]
    # header alignment inherits the data: Parameter left, Value centred
    assert "\\ql\\li0\\ri0 Parameter" in r[0]
    assert "\\qc\\li0\\ri0 Value" in r[0]
    assert "\\clbrdrb" in r[1] and "\\clbrdrt" not in r[1]


# R: FT-TB760 [FR-TB588]
def test_rtf_table_style_with_checks_as_rtf_table_style_none_is_the_default():
    base = rr.rtf_table_style(header_bold=True, align="right")
    _raises(lambda: rr.rtf_table_style_with(base, border_header="x"),
            "`border_header` must be None or an rtf_border object.")
    _raises(lambda: rr.rtf_table_style_with(base, align="middle"),
            '`align` must be "left", "center" or "right".')
    _raises(lambda: rr.rtf_table_style_with(base, row_height_twips="a"),
            "`row_height_twips` must be a single non-negative integer")
    reset = rr.rtf_table_style_with(base, header_bold=None, align=None)
    assert reset.header_bold is False
    assert reset.align is None
    assert base.header_bold is True
    # (R's unnamed field has no keyword form)
    assert rr.rtf_table_style_with(base) == base


# R: FT-TB761 [FR-TB459 FR-TB460]
def test_the_rtf_table_style_tfl_and_with_examples():
    base = rr.rtf_table_style_tfl()
    v = rr.rtf_table_style_with(base, align="center", row_height_twips=280)
    assert (v.align, v.row_height_twips) == ("center", 280)
    assert base.align is None
    heavy = rr.rtf_table_style_with(rr.rtf_table_style_tfl(), header_bold=True,
                                    border_last_row=rr.rtf_border(bottom=True))
    r = _rows(rr.rtftable({"Parameter": ["Age", "Sex"], "Value": ["75.1", "53%"]}, style=heavy))
    assert "\\b Parameter" in r[0]
    assert "\\clbrdrb" in r[2]
    assert "\\clbrdr" not in r[1]
    r = _rows(rr.rtftable({"Parameter": ["Age"], "Value": ["75.1"]}, style=base))
    assert "\\clbrdrt" in r[0] and "\\clbrdrb" in r[0]
    assert "\\clbrdr" not in r[1]


# R: FT-TB762 [FR-TB425 FR-TB430 FR-TB439 FR-TB233]
def test_the_style_header_examples():
    df = {"Item": ["Age", "Sex"], "A": [1, 2], "B": [3, 4], "C": [5, 6]}
    hdr = rr.rtf_col_header(
        [rr.col_cell(0, ""), rr.col_cell((1, 3), "Treatment")],
        [rr.col_cell(0, ""), rr.col_cell((1, 3), "(N = 254)")],
        ["Item", "Placebo", "Drug A", "Drug B"])
    tbl = rr.rtftable(df, col_header=hdr, border="tfl")
    tbl = rr.style_header(tbl, row=1, cols=[1, 2, 3],
                          border=rr.rtf_border(top=True, bottom="none"))
    tbl = rr.style_body(rr.style_cols(tbl, cols=["B", "C"], align="center"),
                        rows=lambda r: r["Item"] == "Age", bold=True)
    tbl = rr.style_zone(tbl, last_row=rr.rtf_border(bottom="double"))
    tbl = rr.add_header_row(tbl, [rr.col_cell((1, 3), "STUDY01")], position="top")
    r = _rows(tbl)
    assert len(r) == 6
    assert "STUDY01" in r[0]
    # a rule above the "(N = 254)" cell, none on the cell under it
    n254 = r[2]
    assert "(N = 254)" in n254
    assert "\\clbrdrt\\brdrs\\brdrw15\\clvertalb\\cellx13680" in n254
    assert "\\clbrdrb" not in n254
    # the Age row bold in every column, the Sex row not
    assert "\\b Age\\b0" in r[4] and "\\b 5\\b0" in r[4]
    assert "\\b " not in r[5]
    # the double rule under the last row
    assert r[5].count("\\clbrdrb\\brdrdb") == 4


# R: FT-TB763 [FR-TB589].  R warns "unknown argument ... ignored"; Python's
# TypeError on a misspelt argument is the documented difference
# (docs/r-differences.md)
@pytest.mark.parametrize("a", ["row_height_twips", "cell_padding_left_twips",
                               "cell_padding_top_twips"])
def test_style_body_has_no_per_row_height_or_padding(a):
    t0 = rr.rtftable({"a": ["1", "2"]})
    with pytest.raises(TypeError, match=a):
        rr.style_body(t0, **{a: 300})


# R: FT-TB764 [FR-TB236] (completes tests/test_post_hoc.py)
def test_add_header_row_with_a_wrong_length_row_stops():
    t0 = rr.rtftable({"Item": ["x"], "A": ["1"], "B": ["2"]})
    _raises(lambda: rr.add_header_row(t0, ["a", "b"]),
            "`col_header` row 0 has 2 labels but the table has 3 columns")
    _raises(lambda: rr.add_header_row(t0, ["a", "b"]),
            'Give one label per column, or name the ones to change: {"Item": "..."}.')
    # a named row of fewer labels is a patch
    t1 = rr.add_header_row(t0, {"A": "Arm A"})
    assert [h.labels for h in t1.col_header] == [["Item", "Arm A", "B"], ["Item", "A", "B"]]


# R: FT-TB765 [FR-TB215 FR-TB212 FR-DC287]
def test_set_col_header_takes_a_named_row_the_examples():
    df = {"row_label": ["A", "B"], "g1": [1, 2], "g2": [3, 4], "Total": [5, 6]}
    tbl = rr.rtftable(df)
    assert rr.rtf_columns(tbl) == ["row_label", "g1", "g2", "Total"]
    assert rr.rtf_columns(rr.rtftable({"Item": ["x"], "A": [1], "B": [2]})) == ["Item", "A", "B"]
    # a named row is a patch
    assert rr.set_col_header(tbl, {"g1": "Low", "g2": "High"}).col_header[0].labels == \
        ["row_label", "Low", "High", "Total"]
    tbl = rr.set_col_header(
        tbl,
        [rr.col_cell("row_label", ""), rr.col_cell(("g1", "g2"), "Treatment")],
        {"row_label": "Category", "g1": "Low", "g2": "High", "Total": "Total"})
    assert len(tbl.col_header) == 2
    assert tbl.col_header[1].labels == ["Category", "Low", "High", "Total"]
    tr = [c for c in tbl.col_header[0].spans if c.label == "Treatment"][0]
    assert (tr.start, tr.end) == (1, 2)


# R: FT-TB766 [FR-TB346 FR-TB345 FR-TB363] (completes tests/test_decimal_vs_r.py)
def test_set_decimal_split_the_example_rows():
    df = {"Statistic": ["Mean", "SD", "p-value"], "Value": ["12.3", "1.05", "<0.001"]}
    tbl = rr.set_decimal_split(rr.rtftable(df), cols="Value")
    r = _rows(tbl)
    assert _has(r, "\\qr\\li0\\ri0 12\\cell\\ql\\li0\\ri0 .3\\cell")
    assert _has(r, "\\qr\\li0\\ri0 <0\\cell\\ql\\li0\\ri0 .001\\cell")
    assert [row[1] for row in tbl.rows] == df["Value"]


# R: FT-TB767 [FR-TB590]
def test_stub_cols_output_goes_through_as_rtftables_as_an_indented_table():
    ae = _ae()
    ae = {k: v[:2] + [x] + v[2:] for (k, v), x in zip(ae.items(),
                                                      ["Organ class A", "Term 4", "2 (1.4%)"], strict=False)}
    tb = rr.stub_cols(ae, vars=["soc", "pt"])
    # the groups are found on the indentation
    b = rr.as_rtftables(tb, blank_rows="between_groups")[0]
    assert b.blank_rows == [4]
    # a group cut by the page continues with " (Cont.)"
    pages = rr.as_rtftables(tb, split="group_force", max_rows=3)
    assert pages[0].rows[0][0] == "Organ class A"
    assert pages[1].rows[0][0] == "Organ class A (Cont.)"
    # group_safe keeps a label row with its children
    pages = rr.as_rtftables(tb, split="group_safe", max_rows=5)
    assert [p.rows[0][0] for p in pages] == ["Organ class A", "Organ class B"]


# R: FT-TB768 [FR-TB193 FR-TB196 FR-TB199] (completes tests/test_phase4_helpers.py)
def test_the_stub_cols_examples():
    ae2 = {"soc": [""] + _ae()["soc"], "pt": ["Any adverse event"] + _ae()["pt"],
           "n": ["9 (6.3%)"] + _ae()["n"]}
    tbl = rr.stub_cols(ae2, vars=["soc", "pt"])
    pages = rr.as_rtftables(tbl, split="group_force", max_rows=4)
    assert [p.nrows for p in pages] == [4, 2]


# R: FT-TB769 [FR-TB591 FR-TB207]
def test_stub_spec_of_one_column_and_the_examples():
    d = {"soc": ["S1", "S1", "S2"], "pt": ["p1", "p2", "p3"], "n": ["1", "2", "3"]}
    one = rr.stub_spec("soc", label="Organ")
    p = rr.as_rtftables(d, stub=one)[0]
    assert p.column_names == ["Organ", "pt", "n"]
    assert [r[0] for r in p.rows] == d["soc"]
    assert rr.as_rtftables(d, stub=rr.stub_spec("soc"))[0].column_names == list(d)
    with pytest.raises(TypeError, match="stub_vars"):
        rr.as_rtftables(d, stub_vars=["soc", "pt"])
    with pytest.raises(TypeError, match="stub_label"):
        rr.as_rtftables(d, stub_label="x")
    s1 = rr.stub_spec(["SOC", "PT"], label="System Organ Class / Preferred Term")
    s2 = rr.stub_spec(["SOC", "PT"], layout="columns")
    s3 = rr.stub_spec(["SOC", "PT"], indent=0, label_span=True)
    assert [s.layout for s in (s1, s2, s3)] == ["merged", "columns", "merged"]
    assert "label_span : TRUE" in str(s3)

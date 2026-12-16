"""R tests/testthat/test-tm-gaps-g3.R, ported (P5d batch a).

The traceability-gap tests of interfaces (FT-IX30xx), listings (FT-LS30xx)
and one of the page layout (FT-PL3047).  Blocks on ARD, table_plan, R
graphics devices and the AI manual are R-only or out of scope.  Covered
rows whose Python test checks only part of the block are completed here.
"""

import re

import pandas as pd
import pytest

import rtfreporter as rr


@pytest.fixture(autouse=True)
def _reset_options():
    rr.rtfreporter_reset_defaults()
    yield
    rr.rtfreporter_reset_defaults()


def _render(doc, **kw):
    return rr.generate_rtfreport(doc, **kw)


def _lst_df():
    return pd.DataFrame({"S": ["S1", "S1", "S2", "S2", "S3", "S3"],
                         "A": ["a1", "a2", "a3", "a4", "a5", "a6"],
                         "B": list("abcdef")})


def _lst_spec():
    return rr.listing_spec([rr.listing_col("S", width=6), rr.listing_col("A", width=6),
                            rr.listing_col("B", width=3)])


def _labels(tb):
    return [r.labels for r in tb.col_header]


# FT-IX3000 [FR-IX123] (covered row: the footer group's start in the
# document's font added here)
def test_ft_ix3000_a_footer_in_its_own_font_starts_in_the_documents():
    doc = rr.rtf_section(rr.rtf_document(), page=1,
                         footer=rr.rtf_footer({"l": "FOOTX"}, font="Arial"))
    out = _render(rr.rtf_tables(doc, pd.DataFrame({"A": ["1", "2"], "B": ["x", "y"]})))
    assert ("{\\fonttbl{\\f0\\fnil\\fcharset0 Courier New;}{\\f1\\fnil\\fcharset0 Arial;}}"
            in out)
    assert "{\\footer \\f0\\fs18" in out
    assert "\\f1 FOOTX\\cell" in out


# FT-IX3003 [FR-IX301]
def test_ft_ix3003_program_precedence(monkeypatch):
    from rtfreporter import _run_tokens

    def fb(**kw):
        doc = rr.rtf_section(rr.rtf_document(**kw), page=1,
                             footer=rr.rtf_footer([{"l": "P={PROGRAM}"}]))
        return rr.rtf_tables(doc, rr.as_rtftables(pd.DataFrame({"A": ["a"]})))

    rr.rtfreporter_options(program="opt.py")
    monkeypatch.setattr(_run_tokens, "_find_program", lambda: "found/f.py")
    out = _render(fb())
    assert "P=opt.py" in out and "found/f.py" not in out
    assert "P=doc.py" in _render(fb(program="doc.py"))
    rr.rtfreporter_options(program=None)
    monkeypatch.setattr(_run_tokens, "_find_program", lambda: None)
    out = _render(fb(program_fallback="b"), program_fallback="a")
    assert "P=a.py" in out and "P=b.py" not in out


# FT-IX3004 [FR-IX303]
def test_ft_ix3004_a_default_argument_comes_from_the_option():
    rr.rtfreporter_options(font_lang={"east_asian": "ja"})
    assert rr.rtf_document().font_lang == {"east_asian": "ja"}
    rr.rtfreporter_options(font_lang=None, **{"page.paper_size": "A4"})
    assert rr.rtf_document().page.paper_size == "A4"
    assert rr.rtf_document(page=rr.rtf_page(paper_size="Letter")).page.paper_size == "Letter"


# FT-IX3005 [FR-IX305]
def test_ft_ix3005_rtf_config_replaces_watermark_and_font_lang_whole():
    d = rr.rtf_config(rr.rtf_document(watermark=rr.rtf_watermark("A", color="#112233")),
                      watermark="B")
    assert d.watermark.text == "B"
    assert d.watermark.color == "#C8C8C8"
    d2 = rr.rtf_config(rr.rtf_document(font_lang={"latin": "en", "east_asian": "ja"}),
                       font_lang={"latin": "ko"})
    assert d2.font_lang == {"latin": "ko"}


# FT-IX3006 [FR-IX317] (R's label attribute: pandas attrs["labels"])
def test_ft_ix3006_an_explicit_col_header_wins():
    df = pd.DataFrame({"label": ["x", "y"], "G_a": [1, 2], "G_b": [3, 4]})
    rebuilt = rr.as_rtftables(df, header_sep="_")[0].col_header
    assert len(rebuilt) == 2
    assert rebuilt[0].spans[1].label == "G"
    given = rr.as_rtftables(df, header_sep="_", col_header=["L", "P", "Q"])[0]
    assert _labels(given) == [["L", "P", "Q"]]
    lst = rr.as_rtftables(_lst_df(), listing=_lst_spec(),
                          col_header=[["X", "Y", "Z", "V", "W"]])[0]
    assert _labels(lst) == [["X", "Y", "Z", "V", "W"]]
    own = rr.as_rtftables(_lst_df(), listing=_lst_spec())[0]
    assert _labels(own) == [["S", "", "A", "", "B"]]
    lab = pd.DataFrame({"a": [1, 2], "b": [3, 4]})
    lab.attrs["labels"] = {"a": "Labelled A"}
    assert _labels(rr.as_rtftables(lab)[0])[0] == ["Labelled A", "b"]
    assert _labels(rr.as_rtftables(lab, col_header=["P", "Q"])[0]) == [["P", "Q"]]


# FT-IX3007 [FR-IX318 FR-IX351] (Python prints a collapsed repeat as "")
def test_ft_ix3007_a_listing_supplies_defaults_only():
    df, spec = _lst_df(), _lst_spec()
    own = rr.as_rtftables(df, listing=spec, max_rows=20)[0]
    assert own.blank_rows == [0]
    assert own.column_names == ["S", ".sp1", "A", ".sp2", "B"]
    mine = rr.as_rtftables(df, listing=spec, max_rows=20, group_col="S", group_by="indent",
                           drop_cols="A", blank_row_first=False)[0]
    assert not mine.blank_rows
    assert mine.column_names == ["S", ".sp1", ".sp2", "B"]
    assert len(rr.as_rtftables(df, listing=spec, max_rows=4)) == 3
    assert len(rr.as_rtftables(df, listing=spec, max_rows=4, split="none")) == 1
    tb = rr.as_rtftables(df, listing=spec, col_header=[["X", "Y", "Z", "V", "W"]],
                         col_spec=[{"col": 0, "align": "right"}])[0]
    assert _labels(tb) == [["X", "Y", "Z", "V", "W"]]
    assert tb.col_spec[0].align == "right"
    assert tb.col_spec[2].align == "left"
    assert rr.as_rtftables(df, listing=spec,
                           col_rel_width=[5, 1, 5, 1, 5])[0].col_rel_width == [5, 1, 5, 1, 5]

    def rows_of(**kw):
        return [len(p.rows) for p in rr.as_rtftables(df, listing=spec, max_rows=5,
                                                      group_col="S", **kw)]

    assert rows_of() == [5, 5, 2]
    assert rows_of(group_by="indent") == [4, 4, 4]
    mark = rr.listing_spec([rr.listing_col("S", width=6, collapse_repeats=True),
                            rr.listing_col("A", width=6), rr.listing_col("B", width=3)])
    marked = [r[0] for r in rr.as_rtftables(df, listing=mark, max_rows=20)[0].rows]
    assert sum(1 for v in marked if v) == 3
    assert [marked[i] for i in (0, 4, 8)] == ["S1", "S2", "S3"]
    given = [r[0] for r in rr.as_rtftables(df, listing=mark, max_rows=20,
                                           collapse_repeats="A")[0].rows]
    assert given == ["S1"] * 4 + ["S2"] * 4 + ["S3"] * 4


# FT-IX3008 [FR-IX319]
def test_ft_ix3008_column_widths_twips_wins_outright():
    tbl = rr.rtftable(pd.DataFrame({"a": ["1"], "b": ["2"], "c": ["3"]}),
                      column_widths_twips=[3000, 2000, 1000], table_width_twips=9000,
                      col_rel_width=[1, 1, 1])
    out = _render(rr.rtf_tables(rr.rtf_document(), tbl))
    cellx = re.findall(r"\\cellx[0-9]+", out)
    assert len(cellx) >= 3
    assert list(dict.fromkeys(cellx)) == ["\\cellx3000", "\\cellx5000", "\\cellx6000"]


# FT-IX3009 [FR-IX320]
def test_ft_ix3009_the_stub_is_built_first():
    ae = pd.DataFrame({"SOC": ["Cardiac", "Cardiac", "GI"],
                       "PT": ["Arrhythmia", "Tachycardia", "Nausea"],
                       "Placebo": ["3", "2", "5"], "Active": ["1", "0", "4"]})
    st = rr.stub_spec(["SOC", "PT"], label="SOC / PT")
    dropped = rr.as_rtftables(ae, stub=st, split="none", drop_cols="SOC / PT")[0]
    assert dropped.column_names == ["Placebo", "Active"]
    with pytest.raises(ValueError, match=re.escape(
            "`drop_cols` column 'PT' not found in the table.")):
        rr.as_rtftables(ae, stub=st, split="none", drop_cols="PT")
    with pytest.raises(ValueError, match=re.escape("`group_col` 'PT' not found in the table.")):
        rr.as_rtftables(ae, stub=st, split="none", group_col="PT", group_by="indent")
    g = rr.as_rtftables(ae, stub=st, split="none", group_col="SOC / PT", group_by="indent")[0]
    assert g.column_names == ["SOC / PT", "Placebo", "Active"]
    s = rr.as_rtftables(ae, stub=st, split="none", sort_by="Placebo", sort_desc=True)[0]
    assert [r[0].replace("\xa0", "") for r in s.rows] == [
        "Nausea", "Arrhythmia", "Tachycardia", "Cardiac", "GI"]
    with pytest.raises(ValueError, match=re.escape(
            "`group_col` column 'SOC / PT' not found in the table.")):
        rr.as_rtftables(ae, stub=st, split="by_value", group_col="SOC / PT")
    assert [p.name for p in rr.as_rtftables(ae, stub=st, split="by_value",
                                            group_col="SOC")] == ["Cardiac", "GI"]


# FT-IX3010 [FR-IX322] (0-based row_title)
def test_ft_ix3010_drop_cols_positions():
    df = pd.DataFrame({c: [f"{c.lower()}1", f"{c.lower()}2"] for c in "ABCDE"})
    t1 = rr.as_rtftables(df, drop_cols="B", row_title=2, col_rel_width=[1, 9, 2, 3, 4])[0]
    assert t1.column_names == ["A", "C", "D", "E"]
    assert t1.row_title == [1]
    assert t1.col_rel_width == [1, 2, 3, 4]
    pgs = rr.paginate_cols(rr.as_rtftables(df, drop_cols="B"), at=2)
    assert [p.column_names for p in pgs] == [["A", "C"], ["A", "D", "E"]]


# FT-IX3011 [FR-IX323] (Python's blank_rows are R's positions)
def test_ft_ix3011_sort_by_is_applied_first():
    df = pd.DataFrame({"G": ["b", "a", "b", "a", "a", "a"],
                       "V": ["v1", "v2", "v3", "v4", "v5", "v6"]})
    bl = rr.as_rtftables(df, sort_by="G", group_col="G", blank_rows="between_groups")[0]
    assert [r[1] for r in bl.rows] == ["v2", "v4", "v5", "v6", "v1", "v3"]
    assert bl.blank_rows == [4]
    unsorted = rr.as_rtftables(df, group_col="G", blank_rows="between_groups")[0]
    assert unsorted.blank_rows == [1, 2, 3]
    pg = rr.as_rtftables(df, sort_by="G", group_col="G", max_rows=3, split="group_force",
                         cont_label="(cont.)")
    assert len(pg) == 3
    assert [r[1] for r in pg[0].rows] == ["v2", "v4"]
    assert pg[1].rows[0][0] == "a(cont.)"
    assert [r[1] for r in pg[1].rows] == ["", "v5", "v6"]
    assert [r[0] for r in pg[2].rows] == ["b", "b"]
    cs = [{"bold": [i % 2 == 1, i == 4]} for i in range(1, 7)]
    order = [1, 3, 4, 5, 0, 2]
    styled = rr.as_rtftables(df, sort_by="G", group_col="G", blank_rows="between_groups",
                             cell_styles=cs)[0]
    assert [r[1] for r in styled.rows] == ["v2", "v4", "v5", "v6", "v1", "v3"]
    assert styled.cell_styles == [cs[i] for i in order]
    paged = rr.as_rtftables(df, sort_by="G", group_col="G", max_rows=3, split="group_force",
                            cont_label="(cont.)", cell_styles=cs)
    assert paged[1].cell_styles == [None, cs[4], cs[5]]
    assert paged[2].cell_styles == [cs[0], cs[2]]
    hidden = rr.as_rtftables(df, sort_by="G", drop_cols="G", cell_styles=cs)[0]
    assert hidden.column_names == ["V"]
    assert [r[0] for r in hidden.rows] == ["v2", "v4", "v5", "v6", "v1", "v3"]
    assert hidden.cell_styles == [{"bold": [cs[i]["bold"][1]]} for i in order]


# FT-IX3012 [FR-IX326]
def test_ft_ix3012_paginate_cols_order_decides_the_sections():
    d = pd.DataFrame({"a": list("abcdef"), "b": [1, 2, 3, 4, 5, 6], "c": list("ABCDEF"),
                      "d": [6, 5, 4, 3, 2, 1]})
    pg = [rr.rtftable(d.iloc[0:3]), rr.rtftable(d.iloc[3:6])]
    pg[0].name, pg[1].name = "g1", "g2"

    def n_sections(order):
        x = rr.paginate_cols(pg, at=2, order=order, fit=False)
        doc = rr.rtf_tables(rr.rtf_document(), x, auto_section=True)
        return len(doc._report().sections)

    assert n_sections("down") == 2
    assert n_sections("across") == 4


# FT-IX3013 [FR-IX329] (Python's set_blank_rows() positions are 0-based)
def test_ft_ix3013_set_blank_rows_group_col_leaves_other_rules_alone():
    df = pd.DataFrame({"G": ["A", "  a1", "  a2", "B", "  b1", "  b2"],
                       "L": ["x", "x", "y", "y", "y", "z"]})
    rules = [rr.blank_rows_by_change("L", include_before_first=False,
                                     include_after_last=False),
             rr.blank_rows_by_rule(col="G", pattern="^B", where="before"), 1]

    def pos(**kw):
        return rr.set_blank_rows(df, blank_rows=rules, **kw).blank_rows

    assert pos() == [1, 2, 4]
    assert pos(group_col="G", group_by="indent") == [1, 2, 4]
    assert pos(group_col="G", group_by="value") == [1, 2, 4]

    def bg(by):
        return rr.set_blank_rows(df, blank_rows="between_groups", group_col="G",
                                 group_by=by).blank_rows

    assert bg("indent") == [2]
    assert bg("value") == [0, 1, 2, 3, 4]


# FT-IX3014 [FR-IX336]
def test_ft_ix3014_a_look_field_resolves_in_order():
    d = pd.DataFrame({"a": ["x"], "b": ["y"], "c": ["z"]})

    def aligns(t):
        return [s.align for s in t.col_spec]

    assert aligns(rr.rtftable(d)) == ["left", "center", "center"]
    sty = rr.rtf_table_style(align="left")
    assert aligns(rr.rtftable(d, style=sty)) == ["left", "left", "left"]
    cs = [{"col": 1, "align": "right"}]
    assert aligns(rr.rtftable(d, col_spec=cs, style=sty)) == ["left", "right", "left"]
    both = rr.rtf_table_style(row_height_twips=300, cell_padding_left_twips=100)
    assert rr.rtftable(d, style=both).row_height_twips == 300
    assert rr.rtftable(d, style=both).cell_padding_left_twips == 100
    mine = rr.rtftable(d, style=both, row_height_twips=400, cell_padding_left_twips=50)
    assert mine.row_height_twips == 400
    assert mine.cell_padding_left_twips == 50
    assert rr.rtftable(d).row_height_twips is None
    hs = rr.rtf_table_style(header_align="left")

    def ha(t):
        return [s.header_align for s in t.col_spec]

    assert ha(rr.rtftable(d, style=hs)) == ["left", "left", "left"]
    assert ha(rr.rtftable(d, style=hs, col_header_align="center")) == ["center"] * 3


# FT-IX3015 [FR-IX338]
def test_ft_ix3015_a_col_cell_border_is_that_cells_four_edges():
    d = pd.DataFrame({"a": ["x"], "b": ["y"], "c": ["z"]})
    tbl = rr.rtftable(d, border=None, col_header=[
        [rr.col_cell(0, ""), rr.col_cell((1, 2), "SPAN", border=rr.rtf_border(all=True))],
        ["a", "b", "c"]])
    rows = _render(rr.rtf_tables(rr.rtf_document(), tbl)).split("\n")
    span = [r for r in rows if "SPAN" in r]
    edges = ("\\clbrdrt\\brdrs\\brdrw15\\clbrdrb\\brdrs\\brdrw15"
             "\\clbrdrl\\brdrs\\brdrw15\\clbrdrr\\brdrs\\brdrw15\\clvertalb\\cellx13680")
    assert len(span) == 1
    assert edges in span[0]
    assert span[0].count("\\clbrdrt") == 1
    assert not any("\\clbrdr" in r for r in rows if "SPAN" not in r and "\\cell" in r)


# FT-IX3016 [FR-IX342] (0-based positions)
def test_ft_ix3016_a_column_name_col_cell_stays_over_its_column():
    d = pd.DataFrame({"SOC": ["X", "X"], "PT": ["p", "q"], "Active": ["1", "2"],
                      "Placebo": ["3", "4"]})
    named = rr.rtf_col_header([rr.col_cell("Active", "SPAN")])

    def span_of(t):
        cells = [c for c in t.col_header[0].spans if c.label == "SPAN"]
        return [cells[0].start, cells[0].end]

    stubbed = rr.as_rtftables(d, stub=rr.stub_spec(["SOC", "PT"], label="Stub"),
                              col_header=named)[0]
    assert stubbed.column_names == ["Stub", "Active", "Placebo"]
    assert span_of(stubbed) == [1, 1]
    dropped = rr.as_rtftables(d, drop_cols="SOC", col_header=named)[0]
    assert dropped.column_names == ["PT", "Active", "Placebo"]
    assert span_of(dropped) == [1, 1]
    numeric = rr.as_rtftables(d, drop_cols="SOC",
                              col_header=rr.rtf_col_header([rr.col_cell(2, "SPAN")]))[0]
    assert span_of(numeric) == [2, 2]


# FT-IX3017 [FR-IX344] (covered row: no width returns the text as it stands)
def test_ft_ix3017_flow_breaks_after_the_separator_once_full():
    d = pd.DataFrame({"AEDECOD": ["40/F/SCREENING/COMPLETED"]})
    body = rr.build_listing(d, rr.listing_spec([
        rr.listing_col("AEDECOD", layout="flow", width=12, sep="/")]))
    assert [r[0] for r in body.rows[:3]] == ["40/F/", "SCREENING/", "COMPLETED"]
    nowidth = rr.build_listing(d, rr.listing_spec([
        rr.listing_col("AEDECOD", layout="flow", sep="/")]))
    assert nowidth.rows[0][0] == "40/F/SCREENING/COMPLETED"


# FT-IX3018 [FR-IX347]
def test_ft_ix3018_a_columns_sep_align_layout_win():
    from rtfreporter.listing import _layout

    d = pd.DataFrame({"A": ["x"], "B": ["y"]})
    sp = rr.listing_spec([
        rr.listing_col(["A", "B"], name="AB", sep=" | ", align="right", layout="flow",
                       width=20),
        rr.listing_col("A", name="A2", width=20)], sep="/", align="left", layout="stack")
    lay = _layout(rr.build_listing(d, sp).listing)
    assert lay[0]["label"] == "A | B"
    assert lay[0]["align"] == "right"
    assert lay[2]["align"] == "left"
    assert rr.build_listing(d, sp).rows[0][0] == "x | y"

    def two(col_layout, spec_layout):
        s = rr.listing_spec([rr.listing_col(["A", "B"], width=20, layout=col_layout)],
                            layout=spec_layout)
        return [r[0] for r in rr.build_listing(d, s).rows[:2]]

    assert two("flow", "stack") == ["x/y", ""]
    assert two("stack", "flow") == ["x/", "y"]
    assert two(None, "flow") == ["x/y", ""]
    assert two(None, "stack") == ["x/", "y"]
    tpl = rr.listing_spec([rr.listing_col("A")])
    assert [tpl.sep, tpl.align, tpl.layout] == ["/", "left", "stack"]
    b2 = rr.build_listing(d, rr.listing_spec([
        rr.listing_col(["A", "B"], name="P", sep="-"),
        rr.listing_col(["A", "B"], name="Q")], sep="|"))
    assert [b2.rows[0][b2.column_names.index(c)] for c in ("P", "Q")] == ["x-y", "x|y"]


# FT-IX3019 [FR-IX348]
def test_ft_ix3019_an_explicit_listing_spec_argument_wins():
    base = rr.listing_spec([rr.listing_col("A")])
    assert [base.spacer_rel_width, base.blank_row_first] == [1, True]
    assert base.layout == "stack"
    assert base.wrap_custom is False
    over = rr.listing_spec([rr.listing_col("A")], type="multiline", spacer_rel_width=3,
                           blank_row_first=False, layout="flow",
                           wrap=lambda text, width, sep, layout: text)
    assert over.spacer_rel_width == 3
    assert over.blank_row_first is False
    assert over.layout == "flow"
    assert over.wrap_custom is True
    assert over.wrap("t", 5, "/", "stack") == "t"


# FT-IX3020 [FR-IX350 FR-LS153]
def test_ft_ix3020_rel_width_then_width_then_label_then_10():
    d = pd.DataFrame({"A": ["a"], "B": ["b"], "C": ["c"], "D": ["d"]})
    spec = rr.listing_spec([
        rr.listing_col("A", width=11, rel_width=20), rr.listing_col("B", width=11),
        rr.listing_col("C", label="Unique\nSubject ID"), rr.listing_col("D", label="")],
        spacer=False)
    assert spec.cols[1].rel_width is None
    assert rr.as_rtftables(d, listing=spec)[0].col_rel_width == [20, 11, 10, 10]
    s12 = rr.listing_spec([rr.listing_col("A", width=11, rel_width=12)], spacer=False)
    assert rr.as_rtftables(d, listing=s12)[0].col_rel_width[0] == 12


NB = "\xa0"


# FT-IX3021 [FR-IX361]
def test_ft_ix3021_by_takes_formats_and_refuses_signif_digits():
    df = pd.DataFrame({"stat": ["a", "b", "a"], "v": [1.23456, 123.456, 0.0123456]})
    fm = {"a": {"signif": 3}, "b": {"digits": 1}}
    both = "Give either `by` + `formats`, or `signif` / `digits` -- not both."
    with pytest.raises(ValueError, match=re.escape(both)):
        rr.fmt_numeric(df, cols="v", by="stat", formats=fm, signif=4)
    with pytest.raises(ValueError, match=re.escape(both)):
        rr.fmt_numeric(df, cols="v", by="stat", formats=fm, digits=2)
    out = rr.fmt_numeric(df, cols="v", signif=4, formats=["garbage"])
    assert list(out["v"]) == ["1.235", "123.5", "0.01235"]
    ruled = rr.fmt_numeric(df, cols="v", by="stat", formats=fm)
    assert list(ruled["v"]) == ["1.23", "123.5", "0.0123"]


# FT-IX3022 [FR-IX364]
def test_ft_ix3022_pct_unit_and_pct_sign():
    want = f"{NB}{NB}1{NB}(50.0)"
    assert rr.fmt_count_pct([1], [0.5]) == [want]
    assert rr.fmt_count_pct([1], [50], pct_unit="percent") == [want]
    signed = f"{NB}{NB}1{NB}(50.0%)"
    assert rr.fmt_count_pct([1], [0.5], pct_sign=True) == [signed]
    assert rr.fmt_count_pct([1], [50], pct_unit="percent", pct_sign=True) == [signed]
    assert signed.index(")") == want.index(")") + 1
    assert rr.fmt_count_pct([1, 108], [0.5, 0.353], pct_sign=True) == [
        f"{NB}{NB}1{NB}(50.0%)", f"108{NB}(35.3%)"]


# FT-IX3023 [FR-IX365]
def test_ft_ix3023_the_na_cell_is_padded_like_the_others():
    x = ["1 (1.2%)", None, "108 (35.3%)"]
    cp = rr.fmt_count_paren(x, na="-")
    assert cp[1] == NB * 2 + "-" + NB * 8
    assert rr.fmt_count_paren(x, na="-", nbsp=" ")[1] == "  -" + " " * 8
    assert cp[0] == f"{NB}{NB}1{NB}({NB}1.2%)"
    pc = rr.fmt_count_pct([1, 108, None], [0.5, 0.353, None], na="-")
    assert pc[2] == NB * 2 + "-" + NB * 7
    assert rr.fmt_count_pct([1, 108, None], [0.5, 0.353, None], na="-",
                            nbsp=" ")[2] == "  -" + " " * 7
    vp = rr.fmt_value_paren(["1.5 (0.2)", "10.25 (3.1)", None], na="-")
    assert vp[2] == NB * 4 + "-" + NB * 6
    assert rr.fmt_value_paren(["1.5 (0.2)", "10.25 (3.1)", None], na="-",
                              nbsp=" ")[2] == "    -" + " " * 6
    assert rr.fmt_right_align(["1", "108", None], na="-")[2] == NB * 2 + "-"
    assert rr.fmt_right_align(["1", "108", None], na="-", nbsp=" ")[2] == "  -"


# FT-IX3024 [FR-IX366]
def test_ft_ix3024_fmt_count_paren_missing_cell_and_wide_token():
    def unbsp(z):
        return [v.replace(NB, " ") for v in z]

    x = ["1 (1.2%)", None, "9 (3.6%)"]
    for bare in (True, False):
        assert unbsp(rr.fmt_count_paren(x, na="-", bare=bare)) == [
            "1 (1.2%)", "-       ", "9 (3.6%)"]
        assert unbsp(rr.fmt_count_paren(x, na="n/a", bare=bare)) == [
            "  1 (1.2%)", "n/a       ", "  9 (3.6%)"]


# FT-IX3033 [FR-IX380 FR-IX382]
def test_ft_ix3033_toc_takes_the_tables_files(tmp_path):
    import csv

    d = tmp_path / "in"
    od = tmp_path / "out"
    d.mkdir()
    od.mkdir()

    def mk(file, no, title, mark):
        doc = rr.rtf_section(rr.rtf_document(), page=1, header=rr.rtf_header(
            rows=[{"c": f"Table {no}"}, {"c": title}]))
        doc = rr.rtf_tables(doc, pd.DataFrame({"A": [mark]}))
        rr.generate_rtfreport(doc, str(d / file), overwrite=True)
        return str(d / file)

    a = mk("a.rtf", "14.1.1", "Demog", "MARKAAA")
    b = mk("b.rtf", "14.3.1", "AEs", "MARKBBB")
    mk("c.rtf", "14.2.1", "Vitals", "MARKCCC")

    def marks(f):
        with open(f) as fh:
            return re.findall(r"MARK[ABC]{3}", fh.read())

    def write_csv(rows, path):
        keys = list(rows[0])
        with open(path, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=keys)
            w.writeheader()
            for r in rows:
                w.writerow(r)

    sp = rr.assemble_folder(str(d))
    assert [r["file"].replace("\\", "/").rsplit("/", 1)[-1] for r in sp] == [
        "a.rtf", "c.rtf", "b.rtf"]
    gone = f"`toc`: file '{sp[1]['file']}' is not in `input_files`."
    with pytest.raises(ValueError, match=re.escape(gone)):
        rr.assemble_rtf(toc=sp, input_files=[a, b], output_file=str(od / "x.rtf"))
    cpath = str(od / "toc.csv")
    write_csv(sp, cpath)
    with pytest.raises(ValueError, match=re.escape(gone)):
        rr.assemble_rtf(toc=cpath, input_files=[a, b], output_file=str(od / "x.rtf"))
    edited = [dict(r, order=i + 1) for i, r in enumerate(sp[::-1])]
    write_csv(edited, cpath)
    o1 = str(od / "o1.rtf")
    rr.assemble_rtf(toc=cpath, output_file=o1)
    assert marks(o1) == ["MARKBBB", "MARKCCC", "MARKAAA"]
    sf = str(od / "spec.csv")
    with open(sf, "w") as fh:
        fh.write("garbage,spec\n")

    def tables(path):
        with open(path, newline="") as fh:
            return [r["table"] for r in csv.DictReader(fh)]

    o2 = str(od / "o2.rtf")
    rr.assemble_folder(str(d), o2, spec_file=sf, overwrite=True)
    assert tables(sf) == ["14.1.1", "14.2.1", "14.3.1"]
    assert marks(o2) == ["MARKAAA", "MARKCCC", "MARKBBB"]
    write_csv(edited, sf)
    o3 = str(od / "o3.rtf")
    rr.assemble_folder(str(d), o3, spec_file=sf, overwrite=True)
    assert tables(sf) == ["14.1.1", "14.2.1", "14.3.1"]
    assert marks(o3) == ["MARKAAA", "MARKCCC", "MARKBBB"]


# FT-IX3034 [FR-IX386] (a matplotlib drawing function for R's plot())
def test_ft_ix3034_width_twips_sets_the_page_size():
    pytest.importorskip("matplotlib")
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    def draw():
        plt.plot(range(1, 11))

    def goal(rw):
        doc = rr.rtf_figures(rr.rtf_document(), draw, width_twips=4000, render_width=rw,
                             render_height=2, render_dpi=100)
        return re.search(r"\\picwgoal[0-9]+\\pichgoal[0-9]{1,5}", _render(doc)).group(0)

    assert goal(3) == "\\picwgoal4000\\pichgoal2667"
    assert goal(8) == "\\picwgoal4000\\pichgoal1000"


# FT-IX3037 [FR-IX404]
def test_ft_ix3037_fmt_numeric_rules_missing_rows_and_modes():
    d = pd.DataFrame({"stat": ["a", "a", None], "v": [1.23456, 0.0123456, None],
                      "w": ["x", "y", "z"]})
    fixed = rr.fmt_numeric(d, "v", by="stat",
                           formats={"a": {"signif": 3, "small": "fixed"}}, small="signif")
    assert list(fixed["v"]) == ["1.23", "0.01", ""]
    sig = rr.fmt_numeric(d, "v", by="stat", formats={"a": {"signif": 3}}, small="signif")
    assert list(sig["v"]) == ["1.23", "0.0123", ""]
    assert list(fixed["stat"]) == list(d["stat"])
    miss = pd.DataFrame({"stat": ["a", None], "v": [1.5, 2.5]})
    with pytest.raises(ValueError, match=re.escape("no format for ''")):
        rr.fmt_numeric(miss, "v", by="stat", formats={"a": {"digits": 1}})
    assert rr.fmt_numeric(d, "w").equals(d)
    assert rr.fmt_numeric(d, "w", by="stat").equals(d)
    d2 = pd.DataFrame({"stat": ["n", " Mean ", "SD", "Other"],
                       "a": [24, 902.3312, 230.1234, 0.5], "b": [1.5, 2.5, None, 3.5],
                       "s": ["x", "y", "z", "w"], "o": [1.23456, 2, 3, 4]})
    sg = rr.fmt_numeric(d2, ["a", "b", "s"], signif=3)
    assert list(sg["a"]) == ["24.0", "902", "230", "0.500"]
    assert list(sg["b"]) == ["1.50", "2.50", "", "3.50"]
    assert list(sg["a"]) == list(rr.fmt_signif(list(d2["a"]), 3))
    for c in ("s", "o", "stat"):
        assert list(sg[c]) == list(d2[c])
    dg = rr.fmt_numeric(d2, ["a", "b"], digits=1, na="--")
    assert list(dg["a"]) == ["24.0", "902.3", "230.1", "0.5"]
    assert list(dg["b"]) == ["1.5", "2.5", "--", "3.5"]
    assert list(dg["a"]) == list(rr.fmt_round(list(d2["a"]), 1))
    assert list(rr.fmt_numeric(d2, "b", digits=0)["b"]) == ["2", "2", "", "4"]
    assert list(rr.fmt_numeric(d2, "b", digits=0, rounding="sas")["b"]) == ["2", "3", "", "4"]
    assert list(rr.fmt_numeric(d2, "b", by="stat", rounding="sas",
                               formats={".default": {"digits": 0}})["b"]) == [
        "2", "3", "", "4"]
    rules = {"n": {"digits": 0}, "Mean": {"signif": 4}, "SD": {"signif": 2, "small": "fixed"},
             ".default": {"digits": 2}}
    by_rule = rr.fmt_numeric(d2, ["a", "b", "s"], by="stat", formats=rules, na="NA!")
    assert list(by_rule["a"]) == ["24", "902.3", "230", "0.50"]
    assert list(by_rule["b"]) == ["2", "2.500", "NA!", "3.50"]
    for c in ("s", "o", "stat"):
        assert list(by_rule[c]) == list(d2[c])


def _ls_df():
    d = pd.DataFrame({"S": ["S1", "S1", "S2"], "A": ["a1", "a2", "a3"],
                      "B": ["b1", "b2", "b3"]})
    d.attrs["labels"] = {"A": "Lab A"}
    return d


def _ls_cols():
    return [rr.listing_col("S", width=6), rr.listing_col("A", width=6),
            rr.listing_col("B", width=6)]


def _col(frame, name):
    j = frame.column_names.index(name)
    return [r[j] for r in frame.rows]


# FT-LS3000 [FR-LS101 FR-LS105 FR-LS106] (a Frame for R's data.frame)
def test_ft_ls3000_build_listing_columns_gutters_and_record():
    from rtfreporter.listing import ListingSpec

    d = _ls_df()
    b = rr.build_listing(d, rr.listing_spec(_ls_cols()))
    assert b.column_names == ["S", ".sp1", "A", ".sp2", "B", ".rtf_record"]
    assert _col(b, ".sp1") == [""] * 6
    assert _col(b, ".sp2") == [""] * 6
    assert isinstance(b.listing, ListingSpec)
    assert rr.build_listing(d, rr.listing_spec(_ls_cols(), record=False)).column_names == [
        "S", ".sp1", "A", ".sp2", "B"]
    assert rr.build_listing(d, rr.listing_spec(_ls_cols(), spacer=False)).column_names == [
        "S", "A", "B", ".rtf_record"]
    named = rr.build_listing(d, rr.listing_spec(_ls_cols(), record="REC"))
    assert named.column_names == ["S", ".sp1", "A", ".sp2", "B", "REC"]


# FT-LS3001 [FR-LS107]
def test_ft_ls3001_the_label_is_resolved_and_handed_back():
    d = _ls_df()
    b = rr.build_listing(d, rr.listing_spec(_ls_cols()))

    def labels(x):
        return [cl.label for cl in x.listing.cols]

    assert labels(b) == ["S", "Lab A", "B"]
    d.attrs["labels"] = {"A": "Changed"}
    assert _labels(rr.as_rtftables(b)[0]) == [["S", "", "Lab A", "", "B"]]
    assert labels(b) == ["S", "Lab A", "B"]
    again = rr.build_listing(d, rr.listing_spec(_ls_cols()))
    assert labels(again) == ["S", "Change\nd", "B"]


# FT-LS3002 [FR-LS110]
def test_ft_ls3002_a_built_body_renders_as_the_listing_argument():
    d = _ls_df()
    spec = rr.listing_spec(_ls_cols())
    via_body = rr.as_rtftables(rr.build_listing(d, spec), max_rows=4)
    direct = rr.as_rtftables(d, listing=spec, max_rows=4)
    assert [vars(p) for p in via_body] == [vars(p) for p in direct]
    assert len(direct) == 2
    assert [len(p.rows) for p in direct] == [4, 2]
    assert [r[0] for r in direct[0].rows] == ["S1", "", "S1", ""]
    assert direct[0].column_names == ["S", ".sp1", "A", ".sp2", "B"]


# FT-LS3003 [FR-LS115]
def test_ft_ls3003_several_missing_variables():
    d = pd.DataFrame({"S": ["S1", "S2"]})
    with pytest.raises(ValueError, match=re.escape(
            'Columns "A", "B" not in `data` (listing column "A").')):
        rr.build_listing(d, rr.listing_spec([rr.listing_col(["A", "B"])]))
    with pytest.raises(ValueError, match=re.escape(
            'Column "NOPE" not in `data` (listing column "NOPE").')):
        rr.build_listing(d, rr.listing_spec([rr.listing_col("NOPE")]))


# FT-LS3004 [FR-LS117] (Python's message says "list of lines" for R's
# "character vector of lines")
def test_ft_ls3004_a_wrap_returning_a_bad_value_stops():
    d = pd.DataFrame({"S": ["S1", "S2"]})
    msg = "The listing's `wrap` function must return a non-empty list of lines."

    def sp(w):
        return rr.listing_spec([rr.listing_col("S", width=10)], wrap=w)

    for w in (lambda text, width, sep, layout: 42 if text == "S" else text,
              lambda text, width, sep, layout: 42 if text == "S1" else text,
              lambda text, width, sep, layout: []):
        with pytest.raises((TypeError, ValueError), match=re.escape(msg)):
            rr.build_listing(d, sp(w))


# FT-LS3005 [FR-LS121 FR-LS124]
def test_ft_ls3005_multiline_defaults_and_the_default_rule():
    sp = rr.listing_spec([rr.listing_col("A")])
    assert sp.spacer_rel_width == 1
    assert [sp.sep, sp.align, sp.layout] == ["/", "left", "stack"]
    assert sp.blank_row_first is True and sp.blank_row is True and sp.spacer is True
    dd = pd.DataFrame({"A": ["Alpha"], "B": ["one two three four"],
                       "C": ["abcdefghijklmnopq"]})
    b = rr.build_listing(dd, rr.listing_spec([
        rr.listing_col(["A", "B"], width=8, name="AB"), rr.listing_col("C", width=6)]))
    assert _col(b, "AB")[:4] == ["Alpha/", "one two", "three", "four"]
    assert _col(b, "C")[:3] == ["abcdef", "ghijkl", "mnopq"]
    d2 = pd.DataFrame({"A": ["a"], "B": ["b"]})
    cols = [rr.listing_col("A", width=3), rr.listing_col("B", width=3)]
    sp25 = rr.listing_spec(cols, spacer_rel_width=0.25)
    assert rr.as_rtftables(d2, listing=sp25)[0].col_rel_width == [3, 0.25, 3]
    assert rr.as_rtftables(d2, listing=rr.listing_spec(cols))[0].col_rel_width == [3, 1, 3]


# FT-LS3006 [FR-LS129 FR-LS130] (a str returned is one line, as R's string)
def test_ft_ls3006_a_custom_wrap_is_called_positionally():
    dd = pd.DataFrame({"A": ["x"], "B": ["y"]})

    def rec(**kw):
        seen = []

        def fn(a, b, c, d):
            seen.append({"text": a, "width": b, "sep": c, "layout": d})
            return a

        rr.build_listing(dd, rr.listing_spec([
            rr.listing_col(["A", "B"], name="AB", label="LAB", **kw)], wrap=fn))
        return seen

    def texts(s):
        return [z["text"] for z in s]

    st = rec(width=10, layout="stack")
    assert texts(st) == ["LAB", "x/", "y"]
    assert texts(rec(width=10, layout="flow")) == ["LAB", "x/y"]
    assert texts(rec(layout="stack")) == ["LAB", "x/y"]
    assert texts(rec(width=10, sep=" | ")) == ["LAB", "x | ", "y"]
    for z in st:
        assert isinstance(z["text"], str)
        assert z["width"] == 10
        assert z["sep"] == "/"
        assert z["layout"] in ("stack", "flow")
    assert st[0]["layout"] == "stack"
    assert st[1]["layout"] == "flow"
    assert rec(layout="flow")[1]["width"] is None
    dflt = rr.listing_spec([rr.listing_col("A", width=4)], wrap=None)
    assert dflt.wrap_custom is False
    assert _col(rr.build_listing(pd.DataFrame({"A": ["abcdefg"]}), dflt), "A")[:2] == [
        "abcd", "efg"]


# FT-LS3007 [FR-LS142]
def test_ft_ls3007_listing_col_leaves_its_settings_unset():
    from rtfreporter.listing import ListingCol

    cl = rr.listing_col("USUBJID")
    assert isinstance(cl, ListingCol)
    assert cl.name == "USUBJID"
    assert cl.width is None and cl.label is None and cl.sep is None
    assert cl.align is None and cl.layout is None


# FT-LS3008 [FR-LS145]
def test_ft_ls3008_width_in_characters_full_width_counts_two():
    w = rr.listing_col("A", width=15.0).width
    assert w == 15 and isinstance(w, int)
    d = pd.DataFrame({"A": ["ああいい"], "B": ["word " * 30]})
    b = rr.build_listing(d, rr.listing_spec([rr.listing_col("A", width=4)], spacer=False))
    assert _col(b, "A")[:2] == ["ああ", "いい"]
    b3 = rr.build_listing(d, rr.listing_spec([rr.listing_col("A", width=3)], spacer=False))
    assert _col(b3, "A")[:4] == ["あ", "あ", "い", "い"]
    nowrap = rr.build_listing(d, rr.listing_spec([rr.listing_col("B")], spacer=False))
    assert _col(nowrap, "B")[0] == ("word " * 30).strip()
    assert len(nowrap.rows) == 2
    wide = rr.as_rtftables(d, listing=rr.listing_spec([
        rr.listing_col("A", width=4, rel_width=9)], spacer=False))[0]
    assert wide.col_rel_width == [9]


# FT-LS3009 [FR-LS149] (covered row: no labels keeps the variable's name)
def test_ft_ls3009_fit_labels_supply_the_derived_header():
    d = pd.DataFrame({"USUBJID": ["A1", "A2"]})
    sp = rr.listing_spec([rr.listing_col("USUBJID")])
    fitted = rr.fit_listing_widths(d, sp, labels={"USUBJID": "Unique Subject ID"},
                                   total_width=60)
    assert fitted.cols[0].label == "Unique Subject ID"
    assert rr.fit_listing_widths(d, sp, total_width=60).cols[0].label == "USUBJID"


# FT-LS3010 [FR-LS171 FR-LS173 FR-LS178]
def test_ft_ls3010_listing_wrap_rules():
    assert rr.listing_wrap("a/b/c", 20, "/", layout="stack") == ["a/", "b/", "c"]
    assert rr.listing_wrap("a/b/c", 20, "/", layout="flow") == ["a/b/c"]
    seen = []

    def fn(a, b, c, d):
        seen.append(d)
        return a

    rr.build_listing(pd.DataFrame({"A": ["a/b/c"]}), rr.listing_spec([
        rr.listing_col("A", width=20, label="H")], wrap=fn))
    assert seen[1] == "flow"
    assert rr.listing_wrap("one,two three-four", 8, "") == ["one,two", "three-", "four"]
    assert rr.listing_wrap("  padded text  ", None) == ["padded text"]
    assert rr.listing_wrap("  padded text  ", None, layout="flow") == ["padded text"]
    assert rr.listing_wrap("  padded text  ", None, layout="stack") == ["padded text"]


# FT-LS3011 [FR-LS182 FR-LS183] (the code is a str of Python; its two
# private string helpers are R's base functions)
def test_ft_ls3011_listing_wrap_code_calls_the_exported_helpers():
    code = rr.listing_wrap_code("my_wrap")
    assert isinstance(code, str)
    lines = code.split("\n")
    assert any("listing_take(" in x for x in lines)
    assert any("listing_disp_width(" in x for x in lines)
    assert any("listing_split_after(" in x for x in lines)
    assert "from rtfreporter import" in code
    assert "rtfreporter.listing" not in code and "._" not in code
    assert "shared_disp_width" not in code
    assert not any(re.match(r"\s*def (listing_disp_width|listing_take|listing_split_after)\(",
                            x) for x in lines)
    env = {}
    exec(code, env)
    assert {k for k in env if k.startswith("my_wrap")} == {
        "my_wrap", "my_wrap_flow", "my_wrap_words"}
    assert env["my_wrap"]("a/b/c", 20, "/", "stack") == rr.listing_wrap("a/b/c", 20, "/",
                                                                        "stack")


# FT-LS3012 [FR-LS191 FR-LS193] (Python source)
def test_ft_ls3012_listing_code_writes_each_columns_settings():
    sp = rr.listing_spec([
        rr.listing_col(["A", "B"], width=12, sep=" | ", rel_width=7, name="X"),
        rr.listing_col("C", collapse_repeats=True, label="Line one\nLine two")])
    code = rr.listing_code(sp)
    for s in ("width=12", "sep=' | '", "rel_width=7", "name='X'", "collapse_repeats=True"):
        assert s in code
    cols = code.split("\n    listing_col")[1:]
    assert len(cols) == 2
    assert "name=" not in cols[1]
    back = eval(code, {"listing_spec": rr.listing_spec, "listing_col": rr.listing_col})
    assert back.cols[1].label == "Line one\nLine two"
    assert back.cols[1].collapse_repeats is True
    assert code.split("\n")[0] == "listing_spec(["
    assert not any(re.match(r"\w+ = ", x) for x in code.split("\n"))
    assert rr.listing_code(sp, name="listing").split("\n")[0] == "listing = listing_spec(["


# FT-LS3013 [FR-LS192]
def test_ft_ls3013_a_fitted_spec_writes_width_rel_width_label():
    d = pd.DataFrame({"A": ["aaaa", "bbbbbbbbbb"], "C": ["c1", "c2"]})
    fitted = rr.fit_listing_widths(d, rr.listing_spec([rr.listing_col("A"),
                                                       rr.listing_col("C")]), total_width=40)
    cols = rr.listing_code(fitted).split("\n    listing_col")[1:]
    assert len(cols) == 2
    for cl in cols:
        assert re.search(r"[^_]width=[0-9]+", cl)
        assert re.search(r"rel_width=[0-9]+", cl)
        assert "label=" in cl


def _fit_df():
    return pd.DataFrame({"ID": ["S1"] * 9 + ["S-LONG-IDENTIFIER-ABCDEFGHIJ"],
                         "NARROW": ["n"] * 10, "MID": ["middle text"] * 10})


def _fit_spec():
    return rr.listing_spec([rr.listing_col("ID"), rr.listing_col("NARROW"),
                            rr.listing_col("MID")], spacer=False)


def _widths(spec):
    return [int(cl.width) for cl in spec.cols]


# FT-LS3014 [FR-LS209] (R's rtf_listing_fit attribute: the spec's .fit)
def test_ft_ls3014_a_columns_demand():
    d, sp = _fit_df(), _fit_spec()
    half = rr.fit_listing_widths(d, sp, total_width=60, probs=0.5)
    full = rr.fit_listing_widths(d, sp, total_width=60, probs=1)
    assert _widths(full)[0] > _widths(half)[0]

    def demand(**kw):
        return list(rr.fit_listing_widths(d, sp, total_width=60, **kw).fit["demand"].values())

    assert demand(min_width=6) == [6, 6, 11]
    assert demand(min_width=12) == [12, 12, 12]
    assert sum(_widths(half)) == 60
    assert sum(_widths(full)) == 60
    assert sum(_widths(rr.fit_listing_widths(d, sp, total_width=60, min_width=12))) == 60
    lng = pd.DataFrame({"SHORT": ["12.5", "36.2"], "OTHER": ["aaaa", "bbbb"]})
    labs = {"SHORT": "Time since Initial Diagnosis to Date of First Dose of Study Drug "
                     "(months)", "OTHER": "Other"}
    lsp = rr.listing_spec([rr.listing_col("SHORT"), rr.listing_col("OTHER")], spacer=False)

    def hl(n):
        return rr.fit_listing_widths(lng, lsp, total_width=60, labels=labs,
                                     header_lines=n).cols[0].width

    assert hl(1) > hl(3)


# FT-LS3015 [FR-LS211]
def test_ft_ls3015_the_fit_fills_only_what_the_author_left_out():
    d = pd.DataFrame({"A": ["aaa", "bbb"], "B": ["cc", "dd"], "C": ["e", "f"]})
    d.attrs["labels"] = {"B": "B label long words here"}
    sp = rr.listing_spec([rr.listing_col("A", rel_width=40, label="MINE"),
                          rr.listing_col("B"), rr.listing_col("C")])
    fit = rr.fit_listing_widths(d, sp, total_width=50)
    w = _widths(fit)
    assert [cl.rel_width for cl in fit.cols] == [40, w[1], w[2]]
    assert [cl.label for cl in fit.cols] == ["MINE", "B label long words here", "C"]
    by_hand = rr.listing_spec([rr.listing_col("A", width=w[0], rel_width=40, label="MINE"),
                               rr.listing_col("B", width=w[1]),
                               rr.listing_col("C", width=w[2])])
    assert ([vars(p) for p in rr.as_rtftables(d, listing=fit)]
            == [vars(p) for p in rr.as_rtftables(d, listing=by_hand)])


# FT-LS3016 [FR-LS212 FR-LS214]
def test_ft_ls3016_page_total_width_and_font_size():
    d, sp = _fit_df(), _fit_spec()
    as_list = rr.fit_listing_widths(d, sp, page={"orientation": "portrait",
                                                 "paper_size": "A4"})
    as_page = rr.fit_listing_widths(d, sp, page=rr.rtf_page(orientation="portrait",
                                                            paper_size="A4"))
    assert as_list == as_page
    assert rr.fit_listing_widths(d, sp, page=None) == rr.fit_listing_widths(d, sp)
    assert sum(_widths(as_page)) < sum(_widths(rr.fit_listing_widths(d, sp)))
    assert (rr.fit_listing_widths(d, sp, total_width=50,
                                  page=rr.rtf_page(orientation="portrait"))
            == rr.fit_listing_widths(d, sp, total_width=50))
    assert rr.fit_listing_widths(d, sp) == rr.fit_listing_widths(d, sp,
                                                                 font_size_half_points=18)
    assert (sum(_widths(rr.fit_listing_widths(d, sp, font_size_half_points=16)))
            > sum(_widths(rr.fit_listing_widths(d, sp))))


# FT-LS3017 [FR-LS218]
def test_ft_ls3017_header_lines_defaults_to_4():
    import inspect

    assert inspect.signature(rr.fit_listing_widths).parameters["header_lines"].default == 4
    lng = pd.DataFrame({"SHORT": ["12.5", "36.2"], "OTHER": ["aaaa", "bbbb"]})
    labs = {"SHORT": "Time since Initial Diagnosis to Date of First Dose of Study Drug "
                     "(months)", "OTHER": "Other"}
    lsp = rr.listing_spec([rr.listing_col("SHORT"), rr.listing_col("OTHER")], spacer=False)
    omitted = rr.fit_listing_widths(lng, lsp, total_width=60, labels=labs)
    four = rr.fit_listing_widths(lng, lsp, total_width=60, labels=labs, header_lines=4)
    assert _widths(omitted) == _widths(four)
    assert omitted == four
    assert _widths(omitted) != _widths(rr.fit_listing_widths(lng, lsp, total_width=60,
                                                            labels=labs, header_lines=1))


# FT-LS3018 [FR-LS247] (None for R's NA)
def test_ft_ls3018_catx_stops_on_a_missing_sep():
    with pytest.raises((TypeError, ValueError), match=re.escape(
            "`sep` must be a single string.")):
        rr.catx(None, "a")
    assert rr.catx("-", "a", "b") == ["a-b"]


# FT-LS3019 [FR-LS252]
def test_ft_ls3019_a_slot_font_is_measured_by_its_latin_font():
    d, sp = _fit_df(), _fit_spec()
    named = rr.fit_listing_widths(d, sp, font={"latin": "Arial", "east_asian": "SimSun"})
    assert named == rr.fit_listing_widths(d, sp, font="Arial")
    assert _widths(named) != _widths(rr.fit_listing_widths(d, sp, font="Courier New"))


# FT-PL3047 [FR-PL987] (R builds the pages with table_plan(), out of scope;
# here the content's own footnote border is the one plan_footnotes() writes)
def test_ft_pl3047_a_content_takes_the_documents_footnote_border():
    fdoc = rr.rtf_border(bottom="double")
    df = pd.DataFrame({"A": ["1", "2"], "B": ["x", "y"]})
    notes = [["Note: Example Pharma data.", "Source: ADSL."]]

    def doc(tbl, **st):
        d = rr.rtf_section(rr.rtf_document(), page=1, header=None, footer=None)
        d = rr.rtf_tables(d, tbl, footnotes=notes)
        return rr.rtf_config(d, style=rr.rtf_style(title_format="table",
                                                   footnote_format="table", **st))

    def lines(d):
        return [x for x in _render(d).split("\n")
                if re.search("Note: Example|Source: ADSL", x)]

    r = lines(doc(rr.rtftable(df), footnotes={"border": fdoc}))
    assert not any("\\clbrdrt" in x for x in r)
    assert "\\clbrdrb\\brdrdb" in r[1]
    r2 = lines(rr.rtf_footnotes(doc(rr.rtftable(df)), notes, border=fdoc))
    assert any("\\clbrdrb\\brdrdb" in x for x in r2)
    tbl = rr.rtftable(df)
    tbl.footnotes_border = rr.rtf_border(top="double")
    own = lines(doc(tbl, footnotes={"border": fdoc}))
    assert "\\clbrdrt\\brdrdb" in own[0]
    assert not any("\\clbrdrb" in x for x in own)

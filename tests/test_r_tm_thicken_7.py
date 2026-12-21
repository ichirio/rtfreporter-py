"""Port of R tests/testthat/test-tm-thicken-7.R (interactions and the number
formatters): one test per R block, named after it.  The ARD blocks
(widen_ard, normalize_ard, table_plan: FT-IX5702, FT-IX5714..5716) are out of
scope in 0.8.x."""

import contextlib
import os
import re

import pytest

import rtfreporter as rr
from rtfreporter.format_count_pct import _realign_count_pct

NB = " "


def _plain(x):
    return [v.replace(NB, " ") for v in x]


def _col(page, name):
    j = page.column_names.index(name)
    return [r[j] for r in page.rows]


def _msg(fn, *a, **kw):
    with pytest.raises((ValueError, TypeError)) as e:
        fn(*a, **kw)
    return str(e.value)


@contextlib.contextmanager
def _opts(**kw):
    old = rr.rtfreporter_options(**kw)
    try:
        yield
    finally:
        rr.rtfreporter_options(**old)


def _render(doc, **kw):
    return doc.generate_rtfreport(**kw).replace("\r\n", "\n")


# ---------------------------------------------------------------------- FM

# R: FT-FM5701 [FR-FM178]
def test_count_alone_when_count_zero_or_percent_missing():
    alone = "  5       "
    assert rr.fmt_count_pct([5], [None], na="-", nbsp=" ") == [alone]
    assert rr.fmt_count_pct([5], [float("inf")], nbsp=" ") == [alone]
    assert rr.fmt_count_pct([5], [float("-inf")], nbsp=" ") == [alone]
    assert rr.fmt_count_pct([0], [0.5], nbsp=" ") == ["  0       "]
    assert rr.fmt_count_pct([0], [None], nbsp=" ") == ["  0       "]
    out = rr.fmt_count_pct([0, 5, 5, 5, 12], [0.5, None, float("inf"), float("-inf"), 0.25],
                           nbsp=" ")
    assert out == ["  0       ", "  5       ", "  5       ", "  5       ", " 12 (25.0)"]
    assert not any("(" in x for x in out[:4])
    assert [len(x) for x in out] == [10] * 5
    assert rr.fmt_count_pct([5], [None]) == [alone.replace(" ", NB)]


# R: FT-FM5702 [FR-FM184] (covered: extends tests/test_count_pct_vs_r.py with
# the closing-parenthesis column and the explicit pct_sign=False)
def test_pct_sign_widens_every_branch():
    on = rr.fmt_count_pct([5, 14, 30, 7], [0.053, 0.5, 1, None], pct_sign=True, nbsp=" ")
    assert on == ["  5  (5.3%)", " 14 (50.0%)", " 30  (100%)", "  7        "]
    assert [len(x) for x in on] == [11] * 4
    assert [x.index(")") + 1 for x in on[:3]] == [11] * 3
    assert all(x.endswith("%)") for x in on[:3])
    assert len(rr.fmt_count_pct([None], [None], na="-", pct_sign=True, nbsp=" ")[0]) == 11
    off = rr.fmt_count_pct([5, 14, 30, 7], [0.053, 0.5, 1, None], nbsp=" ")
    assert off == ["  5  (5.3)", " 14 (50.0)", " 30  (100)", "  7       "]
    assert off == rr.fmt_count_pct([5, 14, 30, 7], [0.053, 0.5, 1, None], pct_sign=False,
                                   nbsp=" ")
    assert not any("%" in x for x in off)


def _count_pct(x, **kw):
    df = {"lab": list(range(1, len(x) + 1)), "a": x}
    return _plain(_col(rr.as_rtftables(df, align_count_pct=True, **kw)[0], "a"))


# R: FT-FM5703 [FR-FM200]
def test_count_pct_alignment_keeps_a_percents_digits():
    assert _count_pct(["5 (5.0)", "14 (50.0)", "30 (100.0)"]) == [
        "  5  (5.0)", " 14 (50.0)", " 30  (100)"]
    assert _count_pct(["5 (5.0)", "14 (16)"]) == ["  5  (5.0)", " 14 (  16)"]
    signed = _count_pct(["5 (5.0%)", "14 (16%)"])
    assert signed == ["  5  (5.0%)", " 14 (  16%)"]
    assert not any("16.0" in x for x in signed)
    assert _count_pct(["7 (3.25)", "14 (50.0)"]) == ["  7  (3.25)", " 14 (50.0)"]
    assert len({len(x) for x in _count_pct(["1 (0.5)", "22 (12.5)", "333 (99.9)",
                                             "4 (100.0)"])}) == 1


# R: FT-FM5704 [FR-FM205] (covered: extends tests/test_parity_p1_vs_r.py; R's
# .realign_count_pct() is rtfreporter.format_count_pct._realign_count_pct)
def test_count_pct_alignment_pads_with_the_nbsp():
    x = ["5 (5.0)", "14 (50.0)"]
    d = _realign_count_pct(x)
    assert d == [f"{NB}{NB}5{NB}{NB}(5.0)", f"{NB}14{NB}(50.0)"]
    assert not any(" " in v for v in d)
    assert d == rr.fmt_count_pct([5, 14], [5, 50], pct_unit="percent")
    assert _realign_count_pct(x, nbsp=" ") == ["  5  (5.0)", " 14 (50.0)"]
    assert _realign_count_pct(x, nbsp=".") == ["..5..(5.0)", ".14.(50.0)"]
    df = {"lab": ["a", "b"], "a": x}
    assert _col(rr.as_rtftables(df, align_count_pct=True)[0], "a") == d


# R: FT-FM5705 [FR-FM222]
def test_count_paren_aligns_the_na_token():
    x = ["1 (1.2%)", "-", None, "NE", "n/a", "75.2 (8.6)"]
    out = rr.fmt_count_paren(x, na="-", nbsp=" ")
    assert out[:3] == ["1 (1.2%)", "-       ", "-       "]
    assert out[1] == out[2]
    assert out[3:] == ["NE", "n/a", "75.2 (8.6)"]
    assert rr.fmt_count_paren(["108 (35.3%)", "-", "NE"], na="-", nbsp=" ") == [
        "108 (35.3%)", "  -        ", "NE"]
    assert rr.fmt_count_paren(["1 (1.2%)", "-"], nbsp=" ") == ["1 (1.2%)", "-"]


# R: FT-FM5706 [FR-FM254] (R's NA has no Python form)
def test_nbsp_and_pct_sign_checks():
    nb = '`nbsp` must be a single string -- the padding character, "\\u00a0" by default.'
    for bad in (None, [" ", "."], 1, []):
        assert _msg(rr.fmt_count_pct, [1], [0.5], nbsp=bad) == nb, bad
        assert _msg(rr.fmt_value_paren, ["1 (0.5)"], nbsp=bad) == nb, bad
    assert rr.fmt_count_pct([1], [0.5], nbsp="") == ["1(50.0)"]
    assert rr.fmt_value_paren(["12 (3.4)", "1 (0.5)"], nbsp="") == ["12(3.4)", "1(0.5)"]
    ps = "`pct_sign` must be True or False."
    for bad in (None, "yes", 1, [True, False]):
        assert _msg(rr.fmt_count_pct, [1], [0.5], pct_sign=bad) == ps, bad
    assert rr.fmt_count_pct([1], [0.5], pct_sign=True, nbsp=" ") == ["  1 (50.0%)"]


# R: FT-FM5707 [FR-FM150] (R's scipen has no Python form; the text
# fmt_numeric() makes and what set_decimal_split() cuts are ported)
def test_fmt_numeric_text_is_what_decimal_split_cuts():
    from rtfreporter.decimal_split import plan
    from rtfreporter.render import compute_cellx

    d = {"lab": ["a", "b", "c"], "v": [123456, 1e10, 1 / 3]}
    f = rr.fmt_numeric(d, "v", digits=2)
    assert f["v"] == ["123456.00", "10000000000.00", "0.33"]
    out = "".join(rr.render.render_rtftable(rr.rtftable(f, border="none"), 9360))
    assert "e+" not in out
    assert "10000000000.00" in out
    tbl = rr.set_decimal_split(rr.rtftable(f, border="none"), cols="v")
    pl = plan(tbl, compute_cellx(2, 9360, tbl), tbl.col_spec, "script")
    left, right, _ = pl["parts"][1]
    assert list(left) == ["123456", "10000000000", "0"]
    assert list(right) == [".00", ".00", ".33"]


# R: FT-FM5708 [FR-FM146] (R's NA has no Python form)
def test_fmt_signif_digits_check():
    msg = "`fmt_signif(digits = )` must be a single positive integer."
    for bad in (0, -1, 1.5, float("inf"), [1, 2], "2", True):
        assert _msg(rr.fmt_signif, 1.234, digits=bad) == msg, bad
    assert rr.fmt_signif(0.012345, digits=1) == "0.01"
    assert rr.fmt_signif(123.456, digits=1) == "123"


# ---------------------------------------------------------------------- IX

# R: FT-IX5701 [FR-IX123] (covered: extends tests/test_r_font_slots.py with
# the header's start and Arial)
def test_header_and_footer_in_their_own_font_start_in_the_documents():
    doc = rr.rtf_section(rr.rtf_document(), page=1,
                         header=rr.rtf_header([{"l": "HEADX"}], font="Arial"),
                         footer=rr.rtf_footer([{"l": "FOOTX"}], font="Arial")).rtf_tables(
        {"A": ["1", "2"]})
    out = _render(doc)
    assert ("{\\fonttbl{\\f0\\fnil\\fcharset0 Courier New;}{\\f1\\fnil\\fcharset0 Arial;}}"
            in out)
    assert "{\\header \\f0\\fs18" in out
    assert "{\\footer \\f0\\fs18" in out
    assert "\\f1 HEADX\\cell" in out
    assert "\\f1 FOOTX\\cell" in out


# R: FT-IX5703 [FR-IX303]
def test_font_page_and_font_lang_default_from_the_options():
    with _opts(font="Arial", **{"page.paper_size": "a4"}, font_lang={"east_asian": "ja"}):
        d = rr.rtf_document()
        assert d.font_table[0] == "Arial"
        assert d.page.paper_size == "a4"
        assert d.font_lang == {"east_asian": "ja"}
        e = rr.rtf_document(font_table=[{"name": "Times New Roman"}],
                            page=rr.rtf_page(paper_size="letter"), font_lang={"latin": "en"})
        assert e.font_table[0] == "Times New Roman"
        assert e.page.paper_size == "letter"
        assert e.font_lang == {"latin": "en"}
        rr.rtfreporter_options(font=None, font_lang=None, **{"page.paper_size": None})
        f = rr.rtf_document()
        assert f.font_table[0] == "Courier New"
        assert f.page.paper_size == "letter"
        assert f.font_lang is None


# R: FT-IX5704 [FR-IX305]
def test_rtf_config_merges_page_and_style_replaces_the_rest():
    d = rr.rtf_document(
        page=rr.rtf_page(paper_size="a4", orientation="portrait"),
        style=rr.rtf_style(font_size_half_points=20, row_height_twips=300),
        font_table=[{"name": "Arial"}, {"name": "Times New Roman"}],
        color_table=["#000000", "#FF0000"],
        watermark=rr.rtf_watermark("A", color="#112233"),
        font_lang={"latin": "en", "east_asian": "ja"})
    e = rr.rtf_config(d, page={"orientation": "landscape"},
                      style=rr.rtf_style(row_height_twips=400),
                      font_table=[{"name": "Courier New"}], color_table=["#00FF00"],
                      watermark="B", font_lang={"latin": "ko"})
    assert e.page.paper_size == "a4"
    assert e.page.orientation == "landscape"
    assert e.style.shared["font_size_half_points"] == 20
    assert e.style.shared["row_height_twips"] == 400
    assert e.font_table == ["Courier New"]
    assert e.color_table == ["#00FF00"]
    assert e.watermark.text == "B"
    assert e.watermark.color == "#C8C8C8"
    assert e.font_lang == {"latin": "ko"}
    assert d.page.orientation == "portrait"
    assert len(d.font_table) == 2


# R: FT-IX5705 [FR-IX322]
def test_drop_cols_header_on_printed_columns_col_spec_on_input():
    df = {k: [f"{k.lower()}1", f"{k.lower()}2"] for k in "ABCDE"}
    t1 = rr.as_rtftables(df, drop_cols="B", col_header=[["H1", "H2", "H3", "H4"]],
                         col_spec=[{"col": 2, "align": "right"}])[0]
    assert t1.column_names == ["A", "C", "D", "E"]
    assert [h.labels for h in t1.col_header] == [["H1", "H2", "H3", "H4"]]
    assert ("the label row has 5 labels but the table has 4 printed columns"
            in _msg(rr.as_rtftables, df, drop_cols="B",
                    col_header=[["H1", "H2", "H3", "H4", "H5"]]))
    assert [s.align for s in t1.col_spec] == ["left", "right", "center", "center"]
    t2 = rr.as_rtftables(df, drop_cols="B", col_header=[
        [rr.col_cell(0, ""), rr.col_cell([1, 2], "SPAN"), rr.col_cell(3, "")],
        ["A", "C", "D", "E"]])[0]
    span = [s for s in t2.col_header[0].spans if s.label == "SPAN"][0]
    assert (span.start, span.end) == (1, 2)


# R: FT-IX5706 [FR-IX323]
def test_sort_by_first_styles_follow_and_a_dropped_key_sorts():
    df = {"grp": ["B", "A", "B", "A"], "ord": [2, 1, 1, 2], "Label": ["b2", "a1", "b1", "a2"]}
    cs = [{"bold": [True, False, False]}, {"bold": [False, True, False]},
          {"bold": [False, False, True]}, {"bold": [True, True, False]}]
    res = rr.as_rtftables(df, sort_by="Label", cell_styles=cs)[0]
    assert _col(res, "Label") == ["a1", "a2", "b1", "b2"]
    assert res.cell_styles == [cs[1], cs[3], cs[2], cs[0]]
    carrier = rr.as_rtftables(df, sort_by="ord", drop_cols="ord")[0]
    assert "ord" not in carrier.column_names
    assert _col(carrier, "Label") == ["a1", "b1", "b2", "a2"]
    g = rr.as_rtftables(df, sort_by="grp", group_col="grp", blank_rows="between_groups")[0]
    assert _col(g, "Label") == ["a1", "a2", "b2", "b1"]
    assert g.blank_rows == [2]


# R: FT-IX5707 [FR-IX342]
def test_paginate_cols_refuses_to_cut_a_selector_span():
    x = {"lab": ["r1", "r2"], "Placebo____D1": [1, 2], "Placebo____D2": [3, 4],
         "Drug____D1": [5, 6], "Drug____D2": [7, 8]}
    tb = rr.rtftable(x, col_header=rr.rtf_col_header([
        rr.col_cell(rr.col_key("Placebo"), "Placebo"), rr.col_cell(rr.col_key("Drug"), "Drug")]))
    assert ("`paginate_cols()` would break the spanning header cell 'Placebo' (columns 1..2) at "
            "column 2.") in _msg(rr.paginate_cols, tb, at=2, allow_span_break=False)
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        pages = rr.paginate_cols(tb, at=3, allow_span_break=False)
    assert [p.column_names for p in pages] == [["lab", "Placebo____D1", "Placebo____D2"],
                                               ["lab", "Drug____D1", "Drug____D2"]]


def _listing_one(layout, width=None):
    d = {"AEDECOD": ["40/F/SCREENING/COMPLETED"]}
    out = rr.build_listing(d, rr.listing_spec([rr.listing_col("AEDECOD", layout=layout,
                                                              width=width, sep="/")]))
    return _col(out, "AEDECOD")


# R: FT-IX5708 [FR-IX344]
def test_flow_with_a_width_breaks_at_the_separator():
    assert _listing_one("flow", 12) == ["40/F/", "SCREENING/", "COMPLETED", ""]
    assert _listing_one("flow")[0] == "40/F/SCREENING/COMPLETED"
    assert _listing_one("stack")[0] == "40/F/SCREENING/COMPLETED"
    assert _listing_one("flow") == _listing_one("stack")


# R: FT-IX5709 [FR-IX348]
def test_listing_spec_multiline_defaults_and_overrides():
    base = rr.listing_spec([rr.listing_col("A")])
    assert base.type == "multiline"
    assert base.sep == "/"
    assert base.spacer is True
    assert base.spacer_rel_width == 1
    assert base.blank_row is True
    assert base.blank_row_first is True
    assert base.align == "left"
    assert base.layout == "stack"
    assert base.wrap_custom is False
    over = rr.listing_spec([rr.listing_col("A")], type="multiline", sep="|", spacer=False,
                           spacer_rel_width=3, blank_row=False, blank_row_first=False,
                           align="right", layout="flow",
                           wrap=lambda text, width, sep, layout: text)
    assert over.sep == "|"
    assert over.spacer is False
    assert over.spacer_rel_width == 3
    assert over.blank_row is False
    assert over.blank_row_first is False
    assert over.align == "right"
    assert over.layout == "flow"
    assert over.wrap_custom is True
    d = {"S": ["s1", "s2"], "A": ["a", "b"]}
    assert ".rtf_record" in rr.build_listing(d, base).column_names
    assert ".rtf_record" not in rr.build_listing(
        d, rr.listing_spec([rr.listing_col("A")], record=False)).column_names
    named = rr.build_listing(d, rr.listing_spec([rr.listing_col("A")], record="REC"))
    assert "REC" in named.column_names
    assert ".rtf_record" not in named.column_names


# R: FT-IX5710 [FR-IX350]
def test_listing_rel_width_then_width_then_label():
    d = {k: [k.lower()] for k in "ABCDE"}
    spec = rr.listing_spec([
        rr.listing_col("A", width=11, rel_width=20), rr.listing_col("B", width=11),
        rr.listing_col("C", label="Visit\nDay"), rr.listing_col("D", label="Study Site Number"),
        rr.listing_col("E")], spacer=False)
    assert rr.as_rtftables(d, listing=spec)[0].col_rel_width == [20, 11, 5, 17, 1]


# R: FT-IX5711 [FR-IX356]
def test_listing_gutters_come_out_of_the_budget():
    d = {"USUBJID": [f"PILOT-20{4 + i // 4}-10{i + 1:02d}" for i in range(12)],
         "AEDECOD": ["HYPERGLYCAEMIA", "UPPER RESPIRATORY TRACT INFECTION"] * 6,
         "AETOXGR": ["3", "4", "3", "2"] * 3}

    def spent(**kw):
        cols = [rr.listing_col("USUBJID"), rr.listing_col("AEDECOD"), rr.listing_col("AETOXGR")]
        fit = rr.fit_listing_widths(d, rr.listing_spec(cols, **kw), total_width=60)
        return sum(int(c.width) for c in fit.cols)
    assert spent(spacer=False) == 60
    assert spent() == 58
    assert spent(spacer_rel_width=3) == 54
    assert spent(spacer_rel_width=0.5) == 59


def _subjects(**kw):
    d = {"USUBJID": ["S1", "S1", "S2", "S2"], "AEDECOD": ["Cough", "Headache", "Nausea", "Rash"]}
    lkw = {k: v for k, v in kw.items() if k == "blank_row"}
    akw = {k: v for k, v in kw.items() if k != "blank_row"}
    spec = rr.listing_spec([rr.listing_col("USUBJID", label="Subject", collapse_repeats=True),
                            rr.listing_col("AEDECOD", label="Term")], **lkw)
    v = _col(rr.as_rtftables(d, listing=spec, **akw)[0], "USUBJID")
    return ["" if x is None else x for x in v]


# R: FT-IX5712 [FR-IX357]
def test_listing_collapse_repeats_with_and_without_blank_rows():
    with_blank = _subjects()
    assert len(with_blank) == 8
    assert [x for x in with_blank if x] == ["S1", "S2"]
    assert [with_blank[0], with_blank[4]] == ["S1", "S2"]
    assert _subjects(blank_row=False) == ["S1", "", "S2", ""]


# R: FT-IX5713 [FR-IX318]
def test_a_callers_collapse_repeats_beats_the_listings():
    assert [x for x in _subjects() if x] == ["S1", "S2"]
    assert _subjects(collapse_repeats="AEDECOD") == ["S1"] * 4 + ["S2"] * 4


# R: FT-IX5717 [FR-IX380] (covered: extends tests/test_assemble_toc_table.py
# with the "not in input_files" refusal)
def test_assemble_toc_table_or_path_without_input_files(tmp_path):
    d = tmp_path / "in"
    od = tmp_path / "out"
    d.mkdir()
    od.mkdir()

    def mk(file, no, title, mark):
        doc = rr.rtf_section(rr.rtf_document(), page=1, header=rr.rtf_header(
            [{"c": f"Table {no}"}, {"c": title}]), footer=None).rtf_tables({"A": [mark]})
        p = str(d / file)
        doc.generate_rtfreport(p, overwrite=True)
        return p
    a = mk("a.rtf", "14.1.1", "Demog", "MARKAAA")
    b = mk("b.rtf", "14.3.1", "AEs", "MARKBBB")
    mk("c.rtf", "14.2.1", "Vitals", "MARKCCC")

    def marks(f):
        with open(f, encoding="ascii") as fh:
            return re.findall(r"MARK[ABC]{3}", fh.read())
    sp = rr.assemble_folder(str(d))
    edited = [dict(r) for r in sp[::-1]]
    for i, r in enumerate(edited, start=1):
        r["order"] = i
    o1 = str(od / "o1.rtf")
    rr.assemble_rtf(toc=edited, output_file=o1)
    assert marks(o1) == ["MARKBBB", "MARKCCC", "MARKAAA"]
    csv = str(od / "toc.csv")
    import csv as _csv
    with open(csv, "w", newline="", encoding="utf-8") as fh:
        w = _csv.DictWriter(fh, fieldnames=list(edited[0]))
        w.writeheader()
        for r in edited:
            w.writerow({k: "" if v is None else v for k, v in r.items()})
    o2 = str(od / "o2.rtf")
    rr.assemble_rtf(toc=csv, output_file=o2)
    assert marks(o2) == ["MARKBBB", "MARKCCC", "MARKAAA"]
    assert _msg(rr.assemble_rtf, toc=edited, input_files=[a, b],
                output_file=str(od / "o3.rtf")) == (
        f"`toc`: file '{sp[1]['file']}' is not in `input_files`.")
    assert not os.path.exists(od / "o3.rtf")


# R: FT-IX5718 [FR-IX386]
def test_figure_size_on_the_page_and_the_inches_drawn():
    pytest.importorskip("matplotlib")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    def draw():
        plt.plot(range(1, 11))

    def goal(**kw):
        rtf = _render(rr.rtf_document().rtf_figures(draw, render_dpi=100, **kw))
        return re.search(r"\\picwgoal[0-9]+\\pichgoal[0-9]{1,5}", rtf).group(0)
    assert goal(width_twips=4000, render_width=3, render_height=2) == (
        "\\picwgoal4000\\pichgoal2667")
    assert goal(width_twips=4000, render_width=8, render_height=2) == (
        "\\picwgoal4000\\pichgoal1000")
    assert goal(height_twips=3000, render_width=3, render_height=2) == (
        "\\picwgoal4500\\pichgoal3000")
    assert goal(width_twips=4000, height_twips=1000, render_width=3, render_height=2) == (
        "\\picwgoal4000\\pichgoal1000")
    assert goal(render_width=3, render_height=2) == "\\picwgoal4320\\pichgoal2880"
    plt.close("all")


# R: FT-IX5719 [FR-IX359]
def test_an_explicit_rounding_wins_over_the_option():
    with _opts(rounding="sas"):
        assert [rr.round_num(2.5, 0), rr.round_num(2.5, 0, rounding="r")] == [3, 2]
        assert [rr.fmt_round(2.5, 0), rr.fmt_round(2.5, 0, rounding="r")] == ["3", "2"]
        assert [rr.fmt_signif(2.5, 1), rr.fmt_signif(2.5, 1, rounding="r")] == ["3", "2"]
        df = {"v": [2.5]}
        assert [rr.fmt_numeric(df, "v", digits=0)["v"][0],
                rr.fmt_numeric(df, "v", digits=0, rounding="r")["v"][0]] == ["3", "2"]
        assert (rr.fmt_count_pct([1], [1 / 16], nbsp=" ")
                + rr.fmt_count_pct([1], [1 / 16], nbsp=" ", rounding="r")) == [
            "  1  (6.3)", "  1  (6.2)"]
    with _opts(rounding="r"):
        assert [rr.round_num(2.5, 0), rr.round_num(2.5, 0, rounding="sas")] == [2, 3]
        assert (rr.fmt_count_pct([1], [1 / 16], nbsp=" ")
                + rr.fmt_count_pct([1], [1 / 16], nbsp=" ", rounding="sas")) == [
            "  1  (6.2)", "  1  (6.3)"]


# R: FT-IX5720 [FR-IX362] (covered: extends tests/test_formatters_vs_r.py
# with fmt_numeric(small=))
def test_small_decides_what_digits_means_below_one():
    assert rr.fmt_signif(0.0004567, 4) == "0.0004567"
    assert rr.fmt_signif(0.0004567, 4, small="fixed") == "0.000"
    assert rr.fmt_signif([0.0004567, 0.012345], 2) == ["0.00046", "0.012"]
    assert rr.fmt_signif([0.0004567, 0.012345], 2, small="fixed") == ["0.0", "0.0"]
    df = {"v": [0.0004567]}
    assert rr.fmt_numeric(df, "v", signif=4)["v"] == ["0.0004567"]
    assert rr.fmt_numeric(df, "v", signif=4, small="fixed")["v"] == ["0.000"]


# R: FT-IX5721 [FR-IX367]
def test_the_na_token_follows_the_column():
    signed = _count_pct(["5 (5.0%)", "14 (50.0%)", None], na="-")
    assert signed == ["  5  (5.0%)", " 14 (50.0%)", "  -        "]
    assert [len(x) for x in signed] == [11] * 3
    assert _count_pct(["5 (5.0)", "14 (50.0)", None], na="-") == [
        "  5  (5.0)", " 14 (50.0)", "  -       "]
    assert _count_pct(["text", None], na="-") == ["text", "-"]
    assert _count_pct(["text", "-", None], na="-") == ["text", "-", "-"]


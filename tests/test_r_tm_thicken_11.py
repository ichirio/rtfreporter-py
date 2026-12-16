"""Port of R tests/testthat/test-tm-thicken-11.R (the adapters and the input of
as_rtftables() / as_rtftable() / rtf_tables()): one test per R block, named
after it.  Positions are 0-based in Python.  The gtsummary, rtables,
rlistings, flextable, huxtable and tfrmt parts are R-only sources; a pandas
DataFrame stands for R's data.frame / tibble, ``df.attrs["labels"]`` for a
column's label attribute."""

import math
import re
import struct
import zlib

import pytest

import rtfreporter as rr

pd = pytest.importorskip("pandas")
gt = pytest.importorskip("great_tables")
from great_tables import loc, px, style  # noqa: E402

NB = " "


def _plain(x):
    return [v.replace(NB, " ") for v in x]


def _col(page, name):
    j = page.column_names.index(name) if isinstance(name, str) else name
    return [r[j] for r in page.rows]


def _labels(page):
    """The label (last) header row's labels."""
    h = page.col_header[-1]
    return h.labels if h.labels is not None else [s.label for s in h.spans]


def _render(tbl):
    return rr.rtf_document().rtf_tables(tbl).generate_rtfreport().replace("\r\n", "\n")


def _df():
    return pd.DataFrame({"a": ["x", "y"], "b": [1.5, 2.5]})


# R: FT-TB6101 [FR-TB102] (gt_tbl, data.frame; the other sources are R-only)
def test_as_rtftable_takes_a_gt_and_a_data_frame():
    g = rr.as_rtftable(gt.GT(_df()))
    assert isinstance(g, rr.RtfTable)
    assert [v for c in zip(*g.rows, strict=True) for v in c] == ["x", "y", "1.5", "2.5"]
    d = rr.as_rtftable(_df())
    assert isinstance(d, rr.RtfTable)
    assert _col(d, "a") == ["x", "y"]
    assert _col(d, "b") == [1.5, 2.5]


# R: FT-TB6103 [FR-TB109]
def test_as_rtftable_arguments_act_as_in_as_rtftables():
    s = pd.DataFrame({"soc": ["S1", "S1", "S2"], "pt": ["p1", "p2", "p3"],
                      "n": ["1", "2", "3"], "x": ["q", "r", "s"]})
    d = rr.as_rtftable(s, drop_cols="x")
    assert d.column_names == ["soc", "pt", "n"]
    assert d == rr.as_rtftables(s, drop_cols="x")[0]
    so = rr.as_rtftable(s, sort_by="n", sort_desc=True)
    assert _col(so, "n") == ["3", "2", "1"]
    assert so == rr.as_rtftables(s, sort_by="n", sort_desc=True)[0]
    cr = rr.as_rtftable(s, collapse_repeats="soc")
    assert _col(cr, "soc") == ["S1", None, "S2"]   # R: NA (printed blank)
    assert cr == rr.as_rtftables(s, collapse_repeats="soc")[0]
    h = pd.DataFrame({"lab": ["a", "b"], "T|n": ["1", "2"], "T|pct": ["3", "4"]})
    hd = rr.as_rtftable(h, header_sep="|")
    assert len(hd.col_header) == 2
    assert hd.col_header[1].labels == ["lab", "n", "pct"]
    assert hd.col_header[0].spans[1].label == "T"
    assert hd == rr.as_rtftables(h, header_sep="|")[0]
    st = rr.as_rtftable(s, stub=rr.stub_spec(["soc", "pt"]))
    assert st == rr.as_rtftables(s, stub=rr.stub_spec(["soc", "pt"]))[0]
    assert _plain(_col(st, 0)) == ["S1", "    p1", "    p2", "S2", "    p3"]
    ad = pd.DataFrame({"id": ["01", "02"], "term": ["HEAD", "BACK"]})
    sp = rr.listing_spec([rr.listing_col("id", width=8, label="Subject"),
                          rr.listing_col("term", width=10, label="Term")])
    li = rr.as_rtftable(ad, listing=sp)
    assert li == rr.as_rtftables(ad, listing=sp)[0]
    assert li.col_header[0].labels == ["Subject", "", "Term"]


# R: FT-TB6104 [FR-TB114] (gt, a list of GT tables -- R's gt_group --, data
# frames and a list of sources; the other sources are R-only)
def test_as_rtftables_takes_every_kind_of_source_and_a_list():
    d = pd.DataFrame({"g": ["A", "A", "B", "B"], "v": ["a", "b", "c", "d"],
                      "n": [1, 2, 3, 4], "h": [5, 6, 7, 8]})
    gb = rr.as_rtftables(gt.GT(d, groupname_col="g").cols_hide("h"))[0]
    assert gb.column_names == ["v", "n"]
    assert len(gb.rows) == 6
    assert _plain(_col(gb, "v")) == ["A", "  a", "  b", "B", "  c", "  d"]
    assert _col(gb, "n") == ["", "1", "2", "", "3", "4"]
    grp = rr.as_rtftables([gt.GT(d.iloc[:2][["v", "n"]]), gt.GT(d.iloc[2:][["v", "n"]])])
    assert len(grp) == 2
    assert _col(grp[1], "v") == ["c", "d"]
    assert _col(rr.as_rtftables(d)[0], "v") == ["a", "b", "c", "d"]
    assert rr.as_rtftables(d)[0].column_names == ["g", "v", "n", "h"]
    lst2 = rr.as_rtftables([d, gt.GT(d.iloc[:2][["v", "n"]])])
    assert len(lst2) == 2
    assert lst2[0].column_names == ["g", "v", "n", "h"]
    assert _col(lst2[1], "v") == ["a", "b"]


def _g6107():
    g = gt.GT(_df()).tab_spanner("S", columns=["a", "b"])
    g = g.tab_header(title="TT", subtitle="SS").tab_source_note("SN")
    g = g.cols_width({"a": "100px", "b": "300px"}).cols_align("right", columns="b")
    g = g.cols_label(a="LA")
    return g.tab_style(style.text(weight="bold"), loc.body(columns="b", rows=[0]))


# R: FT-TB6107 [FR-TB118] (gt and data frame parts; R's NULL col_header is the
# names' label row here)
def test_read_meta_default_off_and_tokens():
    g = _g6107()
    for p in (rr.as_rtftables(g)[0], rr.as_rtftables(g, read_meta=True)[0]):
        assert len(p.col_header) == 2
        assert p.col_header[1].labels == ["LA", "b"]
        assert p.col_header[0].spans[0].label == "S"
        assert p.col_spec[1].align == "right"
        assert p.column_widths_twips == [1500, 4500]
        assert p.titles == ["TT", "SS"]
        assert p.footnotes == ["SN"]
        assert p.cell_styles is not None
    off = rr.as_rtftables(g, read_meta=False)[0]
    assert [v for c in zip(*off.rows, strict=True) for v in c] == ["x", "y", "1.5", "2.5"]
    assert [h.labels for h in off.col_header] == [["a", "b"]]
    assert off.column_widths_twips is None
    assert off.titles is None and off.footnotes is None and off.cell_styles is None
    assert off.col_spec[1].align == "center"

    def tok(t):
        return rr.as_rtftables(g, read_meta=t)[0]
    ch = tok("col_header")
    assert [h.labels for h in ch.col_header] == [["LA", "b"]]
    assert ch.column_widths_twips is None and ch.titles is None and ch.cell_styles is None
    sp = tok("spanning")
    assert len(sp.col_header) == 2
    assert sp.col_header[0].spans[0].label == "S"
    assert sp.col_header[1].labels == ["a", "b"]
    al = tok("alignment")
    assert al.col_spec[1].align == "right"
    assert [h.labels for h in al.col_header] == [["a", "b"]]
    assert al.column_widths_twips is None
    wd = tok("widths")
    assert wd.column_widths_twips == [1500, 4500]
    assert wd.titles is None
    ti = tok("titles")
    assert ti.titles == ["TT", "SS"]
    assert ti.footnotes is None
    fo = tok("footnotes")
    assert fo.footnotes == ["SN"]
    assert fo.titles is None
    st = tok("styles")
    assert st.cell_styles is not None
    assert st.column_widths_twips is None
    df = pd.DataFrame({"a": [1, 2], "b": [3, 4]})
    df.attrs["labels"] = {"a": "Label A"}
    assert [h.labels for h in rr.as_rtftables(df)[0].col_header] == [["Label A", "b"]]
    assert [h.labels for h in rr.as_rtftables(df, read_meta="labels")[0].col_header] == [
        ["Label A", "b"]]
    assert [h.labels for h in rr.as_rtftables(df, read_meta=False)[0].col_header] == [
        ["a", "b"]]


# R: FT-TB6108 [FR-TB148] (Python keeps an infinite number a number; it is
# written as R writes it, "Inf" / "-Inf")
def test_na_counts_nan_missing_and_infinities_print():
    m = pd.DataFrame({"g": ["a", "a", "b", "b", "b"],
                      "v": [float("nan"), float("-inf"), float("inf"), None, 2],
                      "s": ["NA", "NaN", "NA", "NaN", "x"]})
    b = rr.as_rtftables(m, na="-")[0]
    v = _col(b, "v")
    assert v[0] == "-" and v[3] == "-"
    assert v[1] == float("-inf") and v[2] == float("inf")
    assert _col(b, "s") == ["NA", "NaN", "NA", "NaN", "x"]
    cr = rr.as_rtftables(m, na="-", collapse_repeats="g")[0]
    assert _col(cr, "g") == ["a", None, "b", None, None]
    pg = rr.as_rtftables(m, na="-", collapse_repeats="g", split="rows", split_rows=[2])
    assert len(pg) == 2
    assert _col(pg[0], "g") == ["a", None]
    assert _col(pg[1], "g") == ["b", None, None]
    assert math.isinf(_col(pg[1], "v")[0]) and _col(pg[1], "v")[1:] == ["-", 2.0]
    r = rr.as_rtftables(m[["g", "v"]], na="-", collapse_repeats="g")
    txt = _render(r[0])
    assert "NA" not in txt and "nan" not in txt
    assert "-Inf" in txt
    assert txt.count("\\ql\\li0\\ri0 \\cell") == 3
    assert txt.count("\\qc\\li0\\ri0 -\\cell") == 2


# R: FT-TB6109 [FR-TB155] (covered: extends tests/test_listing_vs_r.py with the
# default and the build_listing() equivalence)
def test_listing_is_none_by_default_and_reshapes_as_build_listing():
    import inspect

    assert inspect.signature(rr.as_rtftables).parameters["listing"].default is None
    ad = pd.DataFrame({"id": ["01", "02"], "term": ["HEAD", "BACK"]})
    sp = rr.listing_spec([rr.listing_col("id", width=8, label="Subject"),
                          rr.listing_col("term", width=10, label="Term")])
    a = rr.as_rtftables(ad, listing=sp)[0]
    b = rr.as_rtftables(rr.build_listing(ad, sp))[0]
    assert a.rows == b.rows
    assert a.col_header == b.col_header


# R: FT-TB6110 [FR-TB119]
def test_a_data_frame_column_label_is_its_header_label():
    df = pd.DataFrame({"a": [1, 2], "b": [3, 4], "c": [5, 6]})
    df.attrs["labels"] = {"a": "Label A", "c": "Label C"}
    want = [["Label A", "b", "Label C"]]

    def hdr(**kw):
        return [h.labels for h in rr.as_rtftables(df, **kw)[0].col_header]
    assert hdr() == want
    assert hdr(read_meta=True) == want
    assert hdr(read_meta="labels") == want
    assert hdr(read_meta=False) == [["a", "b", "c"]]
    assert _col(rr.as_rtftable(df, read_meta=False), "a") == [1, 2]
    assert hdr(read_meta=["titles", "widths", "spanning"]) == [["a", "b", "c"]]
    assert hdr(read_meta=["labels", "titles", "styles"]) == want
    g = gt.GT(pd.DataFrame({"p": ["x"]})).tab_header(title="TT")
    only = rr.as_rtftables([g, df], read_meta="titles")
    assert only[0].titles == ["TT"]
    assert [h.labels for h in only[1].col_header] == [["a", "b", "c"]]
    bad = pd.DataFrame({"a": [1, 2], "b": [3, 4], "c": [5, 6]})
    bad.attrs["labels"] = {"a": "", "b": None, "c": ["x", "y"]}
    assert [h.labels for h in rr.as_rtftables(bad)[0].col_header] == [["a", "b", "c"]]


# R: FT-TB6111 [FR-TB161] (the gtsummary / rtables / tfrmt parts are R-only)
def test_the_stub_is_built_before_pagination():
    ae = pd.DataFrame({"SOC": ["Cardiac", "Cardiac", "GI", "GI"],
                       "PT": ["Arr", "Tach", "Nau", "Vom"],
                       "N": ["3", "2", "5", "1"], "M": ["a", "b", "c", "d"]})
    st = rr.stub_spec(["SOC", "PT"])
    body = rr.as_rtftables(ae, stub=st)[0]
    assert body.column_names == ["SOC / PT", "N", "M"]
    assert len(body.rows) == 6
    assert _plain(_col(body, 0)) == ["Cardiac", "    Arr", "    Tach", "GI", "    Nau",
                                     "    Vom"]
    r = rr.as_rtftables(ae, stub=st, drop_cols=2, sort_by=1, sort_desc=True)[0]
    assert r.column_names == ["SOC / PT", "N"]
    assert _col(r, "N")[:4] == ["5", "3", "2", "1"]
    assert rr.as_rtftables(ae, stub=st, drop_cols="N")[0].column_names == ["SOC / PT", "M"]
    for gc in ("SOC / PT", 0):
        p = rr.as_rtftables(ae, stub=st, split="group_safe", max_rows=3, group_col=gc,
                            group_by="indent")
        assert len(p) == 2
        assert _plain(_col(p[0], 0)) == ["Cardiac", "    Arr", "    Tach"]
        assert _plain(_col(p[1], 0)) == ["GI", "    Nau", "    Vom"]
    p4 = rr.as_rtftables(ae, stub=st, split="group_safe", max_rows=4, group_by="indent")
    assert [len(x.rows) for x in p4] == [3, 3]


def _hdr(nm, **kw):
    """The header as text: a spanning row as "from-to:label" cells (1-based, as
    R's figures) joined with "|", the leaf row as the labels joined with "/"."""
    df = pd.DataFrame([["1"] * len(nm)], columns=nm)
    out = []
    for r in rr.as_rtftables(df, **kw)[0].col_header:
        if r.labels is not None:
            out.append("/".join(r.labels))
        else:
            out.append("|".join(f"{s.start + 1}-{s.end + 1}:{s.label}" for s in r.spans))
    return out


# R: FT-TB6112 [FR-TB162]
def test_header_sep_rebuilds_the_spanning_header():
    nm = ["label", "Trt____A____n", "Trt____A____pct", "Trt____B____n", "Trt____B____pct",
          "Total____n"]
    assert _hdr(nm) == ["1-1:|2-5:Trt|6-6:", "1-1:|2-3:A|4-5:B|6-6:Total",
                        "label/n/pct/n/pct/n"]
    assert _hdr(["a", "A____x", "B____x", "A____y"]) == ["1-1:|2-2:A|3-3:B|4-4:A", "a/x/x/y"]
    assert _hdr(["a", "A____x", "A____y", "B____y", "B____z"]) == ["1-1:|2-3:A|4-5:B",
                                                                  "a/x/y/y/z"]
    assert _hdr(["label", "Trt____n", "Trt________pct"]) == ["1-2:|3-3:Trt", "1-1:|2-2:Trt|3-3:",
                                                             "label/n/pct"]
    assert _hdr(["label", "T___tlang_delim___A", "T___tlang_delim___B"]) == ["1-1:|2-3:T",
                                                                            "label/A/B"]
    assert _hdr(["label", "T____A", "T____B"]) == ["1-1:|2-3:T", "label/A/B"]
    assert _hdr(["label", "T____A", "T___tlang_delim___B"]) == ["1-1:|2-3:T", "label/A/B"]
    names = ["label", "T____A", "T____B"]
    assert _hdr(names, header_sep=None) == ["label/T____A/T____B"]
    df = pd.DataFrame([["1", "2", "3"]], columns=names)
    assert rr.as_rtftables(df, header_sep=None)[0].column_names == names
    assert _hdr(["a", "b"]) == ["a/b"]
    assert _hdr(["a", "T.A.1", "T.A.2", "T.B.1"], header_sep=".") == [
        "1-1:|2-4:T", "1-1:|2-3:A|4-4:B", "a/1/2/1"]
    assert _hdr(["a", "A|x", "A|y"], header_sep="|") == ["1-1:|2-3:A", "a/x/y"]
    assert _hdr(["a", "A\\Ex", "A\\Ey"], header_sep="\\E") == ["1-1:|2-3:A", "a/x/y"]
    assert _hdr(names, header_sep=".") == ["label/T____A/T____B"]
    assert _hdr(["id", "A.|x", "A.|y"], header_sep=[".", ".|"]) == ["1-1:|2-3:A", "id/x/y"]
    assert _hdr(["id", "A.|x", "A.|y"], header_sep=[".|", "."]) == ["1-1:|2-3:A", "id/x/y"]
    with pytest.raises((ValueError, TypeError)) as e:
        rr.as_rtftables(df, header_sep=1)
    assert str(e.value) == "`header_sep` must be None or a list of separators."


def _cellx(tbl):
    line = next(x for x in _render(tbl).split("\n") if "cellx" in x)
    return [int(v) for v in re.findall(r"cellx([0-9]+)", line)]


# R: FT-TB6113 [FR-TB163]
def test_auto_width_sizes_the_columns_not_the_table():
    import inspect

    df = pd.DataFrame({"lab": ["a", "bbbbbbbbbbbbbbbbbb"],
                       "A very long header label here": ["1", "2"], "z": ["1", "2"]})
    assert inspect.signature(rr.as_rtftables).parameters["auto_width"].default is False
    on = rr.as_rtftables(df, auto_width=True)[0]
    off = rr.as_rtftables(df, auto_width=False)[0]
    w = rr.auto_col_widths(df, col_header=list(df.columns))
    assert on.column_widths_twips == list(w)
    assert list(w) == [2237, 3429, 720]
    assert off.column_widths_twips is None
    assert rr.as_rtftables(df)[0].column_widths_twips is None
    on6 = rr.as_rtftables(df, auto_width=True, table_width_twips=6000)[0]
    off6 = rr.as_rtftables(df, auto_width=False, table_width_twips=6000)[0]
    ex_on, ex_off = _cellx(on6), _cellx(off6)
    assert ex_on[2] == 6000 and ex_off[2] == 6000
    assert ex_on != ex_off
    ws = on6.column_widths_twips
    assert ex_on == [ws[0], ws[0] + ws[1], sum(ws)]
    ex = rr.as_rtftables(df, auto_width=True, column_widths_twips=[1000, 2000, 3000])[0]
    assert ex.column_widths_twips == [1000, 2000, 3000]


# R: FT-TB6114 [FR-TB164]
def test_table_width_twips_is_the_total_width():
    import inspect

    df = pd.DataFrame({"lab": ["a", "b"], "x": ["1", "2"], "z": ["3", "4"]})
    assert inspect.signature(rr.as_rtftables).parameters["table_width_twips"].default is None
    assert rr.as_rtftables(df)[0].table_width_twips is None
    assert _cellx(rr.as_rtftables(df)[0])[2] == 13680
    for aw in (False, True):
        tb = rr.as_rtftables(df, table_width_twips=6000, auto_width=aw)[0]
        assert tb.table_width_twips == 6000
        assert _cellx(tb)[2] == 6000
    rel = rr.as_rtftables(df, table_width_twips=6000, col_rel_width=[1, 2, 3])[0]
    assert _cellx(rel) == [1000, 3000, 6000]
    rt = rr.rtftable(df, table_width_twips=6000, col_rel_width=[1, 2, 3])
    assert _cellx(rt) == _cellx(rel)
    assert _cellx(rr.rtftable(df, table_width_twips=6000))[2] == 6000
    assert _cellx(rr.as_rtftables(df, table_width_twips=9000)[0])[2] == 9000


# R: FT-TB6115 [FR-TB166]
def test_as_rtftables_forwards_table_arguments_to_every_page():
    d = pd.DataFrame({"a": ["1", "2", "3"], "b": ["4", "5", "6"], "c": ["7", "8", "9"]})
    p = rr.as_rtftables(d, split="rows", split_rows=[1], drop_cols="c", col_header=["A", "B"],
                        col_spec=[{"col": 1, "align": "right"}], row_title=1,
                        col_rel_width=[1, 3], row_height_twips=300)
    assert len(p) == 2
    for pg in p:
        assert [h.labels for h in pg.col_header] == [["A", "B"]]
        assert pg.col_spec[1].align == "right"
        assert pg.row_title == [1]  # stored as a list of positions
        assert pg.col_rel_width == [1, 3]
        assert pg.row_height_twips == 300
    w = rr.as_rtftables(d, split="rows", split_rows=[1], column_widths_twips=[1000, 2000, 3000])
    assert w[0].column_widths_twips == [1000, 2000, 3000]
    assert w[1].column_widths_twips == [1000, 2000, 3000]
    bold1 = [{"bold": i == 0} for i in range(3)]
    cs = rr.as_rtftables(d, split="rows", split_rows=[1], cell_styles=bold1)
    assert len(cs) == 2
    assert cs[0].cell_styles[0]["bold"] is True
    assert cs[1].cell_styles[0]["bold"] is not True
    assert rr.rtftable(d, row_title=1, row_height_twips=300).row_title == [1]
    s = pd.DataFrame({"soc": ["S1", "S1"], "pt": ["p1", "p2"], "n": ["1", "2"],
                      "x": ["q", "r"]})
    sp = rr.as_rtftables(s, stub=rr.stub_spec(["soc", "pt"]), drop_cols="x",
                         col_header=["Term", "N"])[0]
    assert [h.labels for h in sp.col_header] == [["Term", "N"]]
    with pytest.raises(ValueError, match="the label row has 4 labels but the table has 2 "
                                         "printed columns"):
        rr.as_rtftables(s, stub=rr.stub_spec(["soc", "pt"]), drop_cols="x",
                        col_header=["a", "b", "c", "d"])
    g = gt.GT(_df()).cols_width({"a": "100px", "b": "300px"}).cols_align("right", columns="b")
    assert rr.as_rtftables(g)[0].col_spec[1].align == "right"
    assert rr.as_rtftables(g)[0].column_widths_twips == [1500, 4500]
    e = rr.as_rtftables(g, col_spec=[{"col": 1, "align": "left"}],
                        column_widths_twips=[1000, 2000])[0]
    assert e.col_spec[1].align == "left"
    assert e.column_widths_twips == [1000, 2000]


def _bolds(pages):
    return [[bool(s and s.get("bold")) for s in p.cell_styles] for p in pages]


# R: FT-TB6116 [FR-TB167]
def test_cell_styles_follow_their_rows():
    d = pd.DataFrame({"k": ["c", "a", "b"], "v": ["3", "1", "2"]})
    sty = [{"bold": i == 0} for i in range(3)]
    s = rr.as_rtftables(d, sort_by="k", cell_styles=sty)[0]
    assert _col(s, "k") == ["a", "b", "c"]
    assert _bolds([s]) == [[False, False, True]]
    sd = rr.as_rtftables(d, sort_by="k", sort_desc=True, cell_styles=sty)[0]
    assert _bolds([sd]) == [[True, False, False]]
    pg = rr.as_rtftables(d, sort_by="k", cell_styles=sty, split="group_force", max_rows=2,
                         group_col=0)
    assert len(pg) == 2
    assert [len(p.cell_styles) for p in pg] == [2, 1]
    assert _bolds(pg) == [[False, False], [True]]
    st = pd.DataFrame({"soc": ["S1", "S1", "S2"], "pt": ["p1", "p2", "p3"], "n": ["1", "2", "3"]})
    sty3 = [{"bold": i == 2} for i in range(3)]
    q = rr.as_rtftables(st, cell_styles=sty3, stub=rr.stub_spec(["soc", "pt"]))[0]
    assert _plain(_col(q, 0)) == ["S1", "    p1", "    p2", "S2", "    p3"]
    assert len(q.cell_styles) == 5
    assert _bolds([q]) == [[False, False, False, False, True]]


def _png(path):
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 20, 15, 8, 0,
                                                                          0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(b"\x00" * 21 * 15)) + chunk(b"IEND", b""))
    return str(path)


# R: FT-TB6117 [FR-TB170] (table_plan is out of scope; an S3 method of one's
# own has no Python form)
def test_rtf_tables_takes_every_kind_of_input(tmp_path):
    def content(doc):
        return [p["content"] for p in doc._pages]
    d4 = pd.DataFrame({"Item": [f"Item {i}" for i in range(1, 5)], "A": [1, 2, 3, 4]})
    pg = rr.as_rtftables(d4, split="rows", split_rows=[2])
    da = rr.rtf_tables(rr.rtf_document(), pg)
    assert len(da._pages) == 2
    assert _col(content(da)[1], "Item") == ["Item 3", "Item 4"]
    dd = rr.rtf_tables(rr.rtf_document(), d4)
    assert len(dd._pages) == 1
    assert isinstance(content(dd)[0], rr.RtfTable)
    assert content(dd)[0].rows == rr.rtftable(d4).rows
    assert content(dd)[0].border == rr.rtftable(d4).border
    rt = rr.rtftable(d4, table_width_twips=6000)
    dr = rr.rtf_tables(rr.rtf_document(), rt)
    assert content(dr)[0].table_width_twips == 6000
    assert content(dr)[0].rows == rt.rows
    png = _png(tmp_path / "f.png")
    dg = rr.rtf_tables(rr.rtf_document(), rr.rtfplot(png))
    assert isinstance(content(dg)[0], rr.Figure)
    g = gt.GT(pd.DataFrame({"a": ["x", "y"], "b": ["1", "2"]}))
    d3 = rr.rtf_tables(rr.rtf_document(), g)
    assert isinstance(content(d3)[0], rr.RtfTable)
    assert _col(content(d3)[0], "a") == ["x", "y"]
    dl = rr.rtf_tables(rr.rtf_document(), [g, pd.DataFrame({"c": ["z"]}), rr.rtfplot(png), rt])
    assert [type(b).__name__ for b in content(dl)] == ["RtfTable", "RtfTable", "Figure",
                                                       "RtfTable"]
    assert _col(content(dl)[1], "c") == ["z"]


# R: FT-TB6118 [FR-TB192] (gt part; gtsummary is R-only)
def test_rtf_tables_reads_a_gt_as_as_rtftables_does():
    g = gt.GT(_df()).cols_label(a="GA", b="GB").cols_align("right", columns="b")
    g = g.tab_header(title="TT", subtitle="SS").tab_source_note("SN")
    df = pd.DataFrame({"c": ["z"]})
    own = rr.as_rtftables(g)[0]
    for doc, i in ((rr.rtf_tables(rr.rtf_document(), g), 0),
                   (rr.rtf_tables(rr.rtf_document(), [g, df]), 0),
                   (rr.rtf_tables(rr.rtf_document(), [df, g]), 1)):
        blk = doc._pages[i]
        assert blk["content"].col_header == own.col_header
        assert blk["content"].col_spec == own.col_spec
        assert blk["title"] == own.titles
        assert blk["footnote"] == own.footnotes
        assert blk["content"].rows == own.rows
    b = rr.rtf_tables(rr.rtf_document(), g)._pages[0]
    assert [h.labels for h in b["content"].col_header] == [["GA", "GB"]]
    assert b["content"].col_spec[1].align == "right"
    assert b["title"] == ["TT", "SS"]
    assert b["footnote"] == ["SN"]
    with pytest.raises(TypeError, match="read_gt"):
        rr.rtf_tables(rr.rtf_document(), g, read_gt=True)


# R: FT-TB6119 [FR-TB577] (covered: extends tests/test_gt_adapter.py with the
# assertions it lacks; the caption and gtsummary parts have no Python form)
def test_gt_labels_alignment_spanners_widths_titles_notes_marks():
    g = gt.GT(pd.DataFrame({"a": ["x", "y"], "b": [1.5, 2.5], "c": [3, 4]}))
    g = g.cols_label(a="LA").cols_align("right", columns="c")
    g = g.tab_spanner("Sp", columns=["b", "c"]).tab_header(title="TT", subtitle="SS")
    g = g.tab_source_note("SN").tab_footnote("FN1", locations=loc.body(columns="b", rows=[0]))
    p = rr.as_rtftables(g.cols_width({"a": "60px", "b": "120px", "c": "180px"}))[0]
    assert p.col_header[1].labels == ["LA", "b", "c"]
    assert p.col_spec[2].align == "right"
    assert [(s.start, s.end) for s in p.col_header[0].spans] == [(0, 0), (1, 2)]
    assert [s.label for s in p.col_header[0].spans] == ["", "Sp"]
    assert p.column_widths_twips == [900, 1800, 2700]
    assert p.col_rel_width is None
    assert p.titles == ["TT", "SS"]
    assert p.footnotes == ["^{1} FN1", "SN"]
    assert _plain(_col(p, "b")) == ["^{1} 1.5", "2.5"]
    pc = rr.as_rtftables(g.cols_width({"a": "20%", "b": "30%", "c": "50%"}))[0]
    assert pc.col_rel_width == [20, 30, 50]
    assert pc.column_widths_twips is None


# R: FT-TB6120 [FR-TB578]
def test_gt_tab_style_declarations_are_carried():
    d = pd.DataFrame({"Item": ["Age", "Sex"], "P": ["1", "2"], "A": ["3", "4"], "B": ["5", "6"]})

    def txt(a):
        return style.text(weight="bold", style="italic", decorate="underline", align=a)
    g = gt.GT(d, rowname_col="Item").tab_spanner(label="Sp", columns=["P", "A", "B"], id="sp")
    g = g.tab_style(txt("left"), loc.spanner_labels(ids=["sp"]))
    g = g.tab_style(style.borders(sides="bottom", style="double", weight=px(2)),
                    loc.column_labels(columns="A"))
    g = g.tab_style(txt("right"), loc.body(columns="P", rows=[1]))
    g = g.tab_style(style.borders(sides="top", style="solid", weight=px(1)),
                    loc.body(columns="B", rows=[0]))
    g = g.tab_style(txt("center"), loc.stub(rows=[1]))
    g = g.tab_style(style.borders(sides="bottom", color="transparent"),
                    loc.body(columns="A", rows=[1]))
    p = rr.as_rtftables(g)[0]
    assert p.column_names == ["rowname", "P", "A", "B"]
    sp = p.col_header[0].spans[1]
    assert sp.label == "Sp"
    assert sp.bold and sp.italic and sp.underline
    assert sp.align == "left"
    lab = p.col_header[1]
    assert lab.labels is None and len(lab.spans) == 4
    assert [s.label for s in lab.spans] == ["", "P", "A", "B"]
    assert lab.spans[2].border.bottom.style == "double"
    assert lab.spans[2].border.bottom.width == 30
    assert lab.spans[1].border is None
    cs = p.cell_styles
    assert cs[1]["bold"] == [True, True, None, None]
    assert cs[1]["italic"] == [True, True, None, None]
    assert cs[1]["underline"] == [True, True, None, None]
    assert cs[1]["align"] == ["center", "right", None, None]
    assert cs[0]["border"][3].top.style == "single"
    assert cs[0]["border"][3].top.width == 15
    assert "border" not in cs[1]
    o = rr.style_header(p, row=0, cols=[1, 2, 3], bold=False)
    assert not o.col_header[0].spans[1].bold
    ob = rr.style_body(p, rows=1, cols=1, bold=False)
    assert ob.cell_styles[1]["bold"] == [True, False, None, None]
    oc = rr.style_cols(p, cols=1, align="left")
    assert oc.col_spec[1].align == "left"
    none = rr.as_rtftables(g, read_meta=["col_header", "spanning"])[0]
    assert none.cell_styles is None
    assert none.col_header[1].labels is not None
    tg = gt.GT(d).tab_style(style.borders(sides="top", color="#FFFFFF00"),
                            loc.column_labels(columns="B"))
    tp = rr.as_rtftables(tg)[0]
    assert tp.cell_styles is None
    assert tp.col_header[0].labels is not None


# R: FT-TB6106 [FR-TB116].  A dict is R's named list; each page carries its
# name on .name.  R also numbers repeated names on the list ("X...1",
# "X...2"): a Python list has no names, so both pages are "X"
# (docs/r-differences.md, set_col_header(by = "name")).
def test_ft_tb6106_a_dict_names_its_pages_as_r():
    d = pd.DataFrame({"grp": ["A", "A", "B"], "v": ["1", "2", "3"]})
    df = pd.DataFrame({"x": [str(i) for i in range(1, 7)]})
    p = rr.as_rtftables({"X": df, "Y": df.iloc[:2]}, split="group_force",
                        max_rows=3, min_group_rows=0)
    assert [pg.name for pg in p] == ["X", "X", "Y"]          # R: X...1, X...2, Y
    assert [_col(pg, "x") for pg in p] == [["1", "2", "3"], ["4", "5", "6"], ["1", "2"]]
    # one input making one page keeps its name, beside one whose split names its pages
    q = rr.as_rtftables({"One": d.iloc[:2], "Z": d, "Last": d.iloc[2:]},
                        split="by_value", group_col="grp")
    assert [pg.name for pg in q] == ["One", "Z.A", "Z.B", "Last"]
    assert _col(q[2], "v") == ["3"] and _col(q[3], "v") == ["3"]
    assert rr.as_rtftables({}, split="by_value", group_col="grp") == []
    assert rr.as_rtftables({}) == [] and rr.as_rtftables([]) == []
    # without a split that names, one page keeps the list name
    assert [pg.name for pg in rr.as_rtftables({"a": df, "b": df})] == ["a", "b"]
    # a split input of a dict: <list name>.<page name>
    s = rr.as_rtftables({"X": d}, split="by_value", group_col="grp")
    assert [pg.name for pg in s] == ["X.A", "X.B"]
    assert _col(s[0], "v") == ["1", "2"]

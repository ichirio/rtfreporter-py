"""Port of R tests/testthat/test-tm-gaps-g4.R (P5d batch b, part g4b): the
blocks FT-TB3044 .. FT-TB6701 -- document flow, stubs, column headers,
header_map(), paginate_cols(), blank rows, set_decimal_split() and read_meta.

Every expected value is a literal of the R test (messages in Python's terms:
positions 0-based, see docs/r-differences.md); none needs R to compute it.
"""

import pytest

import rtfreporter as rr
from rtfreporter import AFTER_LAST, BEFORE_FIRST

pd = pytest.importorskip("pandas")

NB4 = " " * 4


def _df(n, prefix="Item"):
    # R .g4_df()
    return pd.DataFrame({"Item": [f"{prefix} {i:02d}" for i in range(1, n + 1)],
                         "A": list(range(1, n + 1))})


def _pages(doc):
    # the physical pages of a document without sections: one more than its \page
    return doc.generate_rtfreport().count("\\page") + 1


def _breaks(doc):
    return [b["page_break"] for b in doc._pages]


def _quotes(msg):
    # R's sQuote() under a UTF-8 locale; the R test compares with plain quotes
    return msg.replace("‘", "'").replace("’", "'")


# ---- rtf_tables() flow -------------------------------------------------------

# R test-tm-gaps-g4.R: "FT-TB3044 [FR-TB182]: page_break takes one value each;
# TRUE is the default; later pages and the first content begin a page"
def test_page_break_one_value_each_true_default():
    doc = rr.rtf_tables(rr.rtf_document(), [_df(3), _df(3), _df(3)],
                        page_break=[True, False, False])
    assert _breaks(doc) == [True, False, False]
    assert _pages(doc) == 1                                  # the three share a page
    mid = rr.rtf_tables(rr.rtf_document(), [_df(3), _df(3), _df(3)],
                        page_break=[True, True, False])
    assert _pages(mid) == 2

    explicit = rr.rtf_tables(rr.rtf_document(), [_df(3), _df(3)], page_break=True)
    omitted = rr.rtf_tables(rr.rtf_document(), [_df(3), _df(3)])
    assert explicit._pages == omitted._pages
    assert _breaks(omitted) == [True, True]
    assert _pages(omitted) == 2

    # the first content has no page to flow onto; a table's own later pages begin a page
    first = rr.rtf_tables(rr.rtf_document(), [_df(3)], page_break=False)
    assert first.generate_rtfreport().count("\\page") == 0
    later = rr.rtf_tables(rr.rtf_tables(rr.rtf_document(), [_df(5)]),
                          rr.as_rtftables(_df(60), split="rows", split_rows=24),
                          page_break=False)
    assert _breaks(later) == [True, False, True]
    assert _pages(later) == 2


# R test-tm-gaps-g4.R: "FT-TB3047 [FR-TB192]: rtf_tables() reads a gt as
# as_rtftables() does, alone and in a list"
def test_rtf_tables_reads_a_gt_alone_and_in_a_list():
    gt = pytest.importorskip("great_tables")
    g = (gt.GT(pd.DataFrame({"a": ["x", "y"], "b": [1.5, 2.5]}))
         .cols_label(a="GA", b="GB").cols_align("right", columns="b")
         .tab_header(title="TT").tab_source_note("SN"))
    own = rr.as_rtftables(g)[0]
    for doc in (rr.rtf_tables(rr.rtf_document(), g),
                rr.rtf_tables(rr.rtf_document(), [g, _df(2)])):
        blk = doc._pages[0]
        tbl = blk["content"]
        assert [h.labels for h in tbl.col_header] == [["GA", "GB"]]     # the labels
        assert tbl.col_spec[1].align == "right"                         # the alignment
        assert tbl.col_spec == own.col_spec
        assert blk["title"] == ["TT"]                                   # the title
        assert blk["footnote"] == ["SN"]                                # the source note
        assert [r[1] for r in tbl.rows] == ["1.5", "2.5"]


# ---- stub_cols(), stub_spec() --------------------------------------------------

def _first(fr):
    return [r[0] for r in fr.rows]


def _col(fr, name):
    j = fr.column_names.index(name)
    return [r[j] for r in fr.rows]


# R test-tm-gaps-g4.R: "FT-TB3048 [FR-TB199]: group_summary folds an empty ('' or
# NA) and a parent-equal leaf onto the group's label row"
def test_group_summary_folds_empty_and_parent_leaves():
    def mk(pt):
        return pd.DataFrame({"soc": ["S1", "S1", "S1", "S2", "S2"], "pt": pt,
                             "n": [str(i) for i in range(1, 6)]})

    na_leaf = mk([None, "p1", "p2", "S2", "p3"])
    em_leaf = mk(["", "p1", "p2", "S2", "p3"])
    v = ["soc", "pt"]
    # an "" leaf folds like an NA leaf
    e_na = rr.stub_cols(na_leaf, vars=v, group_summary="empty")
    e_em = rr.stub_cols(em_leaf, vars=v, group_summary="empty")
    assert e_em.rows == e_na.rows
    assert _first(e_em) == ["S1", NB4 + "p1", NB4 + "p2", "S2", NB4 + "S2", NB4 + "p3"]
    assert _col(e_em, "n") == ["1", "2", "3", None, "4", "5"]
    # "all" does both folds (the S2 leaf equals its parent): no row of its own
    all_ = rr.stub_cols(em_leaf, vars=v, group_summary="all")
    assert _first(all_) == ["S1", NB4 + "p1", NB4 + "p2", "S2", NB4 + "p3"]
    assert _col(all_, "n") == [str(i) for i in range(1, 6)]
    assert rr.stub_cols(em_leaf, vars=v, group_summary=["empty", "parent"]).rows == all_.rows
    # "parent" only folds the parent-equal leaf; the "" leaf keeps an indented row
    par = rr.stub_cols(em_leaf, vars=v, group_summary="parent")
    assert _first(par) == ["S1", NB4, NB4 + "p1", NB4 + "p2", "S2", NB4 + "p3"]
    assert _col(par, "n") == [None, "1", "2", "3", "4", "5"]
    # None disables like "none": every leaf is a row, S2's too
    none = rr.stub_cols(em_leaf, vars=v, group_summary="none")
    assert rr.stub_cols(em_leaf, vars=v, group_summary=None).rows == none.rows
    assert len(none.rows) == 7
    assert _col(none, "n") == [None, "1", "2", "3", None, "4", "5"]


# R test-tm-gaps-g4.R: "FT-TB3049 [FR-TB200]: the merged layout gives one indented
# stub column in place of the hierarchy"
def test_merged_layout_is_one_indented_stub_column():
    d = pd.DataFrame({"group": ["A", "A", "B"], "label": ["x", "y", "z"],
                      "v": ["1", "2", "3"]})
    out = rr.stub_cols(d, vars=["group", "label"])
    assert out.column_names == ["group / label", "v"]     # the hierarchy columns are gone
    assert _first(out) == ["A", NB4 + "x", NB4 + "y", "B", NB4 + "z"]
    assert _col(out, "v") == [None, "1", "2", None, "3"]
    assert rr.stub_cols(d, vars=["group", "label"], layout="merged").rows == out.rows


# R test-tm-gaps-g4.R: "FT-TB3050 [FR-TB207]: stub_spec() carries group_summary
# and as_rtftables() folds as stub_cols() does"
def test_stub_spec_carries_group_summary():
    d = pd.DataFrame({"SOC": ["S1", "S1", "S1", "S2", "S2"],
                      "PT": ["", "p1", "p2", "S2", "p3"],
                      "N": [str(i) for i in range(1, 6)]})
    sp = rr.stub_spec(["SOC", "PT"], group_summary="all")
    assert sp.group_summary == "all"
    via_spec = rr.as_rtftables(d, stub=sp)[0]
    direct = rr.stub_cols(d, vars=["SOC", "PT"], group_summary="all")
    assert via_spec.column_names == direct.column_names
    assert via_spec.rows == direct.rows
    assert via_spec.nrows == 5
    none = rr.stub_spec(["SOC", "PT"], group_summary="none")
    assert rr.as_rtftables(d, stub=none)[0].nrows == 7


# R test-tm-gaps-g4.R: "FT-TB3051 [FR-TB208]: stub_spec() takes the defaults of
# stub_cols()"
def test_stub_spec_defaults_are_stub_cols_defaults():
    import inspect

    sp = rr.stub_spec(["SOC", "PT"])
    assert tuple(sp.group_summary) == ("empty", "parent")
    assert sp.group_summary == inspect.signature(rr.stub_cols).parameters["group_summary"].default
    assert sp.label is None
    assert sp.indent == 4
    assert sp.layout == "merged"
    assert sp.label_span is False


# R test-tm-gaps-g4.R: "FT-TB3052 [FR-TB210]: stub_spec(layout) is refused at
# construction; the other settings when the stub is built"
def test_stub_spec_layout_refused_at_construction():
    with pytest.raises(ValueError, match="should be one of .merged., .columns."):
        rr.stub_spec(["SOC", "PT"], layout="nope")
    sp = rr.stub_spec(["SOC", "PT"], indent=-1)                 # no error here
    assert isinstance(sp, rr.StubSpec)
    d = pd.DataFrame({"SOC": ["S1", "S1"], "PT": ["a", "b"], "N": ["1", "2"]})
    with pytest.raises(ValueError) as e:
        rr.as_rtftables(d, stub=sp)
    assert "`indent` must be a single non-negative integer." in str(e.value)


# R test-tm-gaps-g4.R: "FT-TB3053 [FR-TB211]: print() of a stub_spec shows the
# vars, layout and indent"
def test_print_of_a_stub_spec(capsys):
    import re

    print(rr.stub_spec(["SOC", "PT"], indent=2, layout="columns"))
    out = capsys.readouterr().out
    assert "<rtf_stub_spec>" in out
    assert re.search("vars +: SOC, PT", out)
    assert re.search("layout +: columns", out)
    assert re.search("indent +: 2", out)


# ---- set_col_header(), add_header_row(), header_map() -------------------------------

def _spans(row):
    return [(s.start, s.end, s.label) for s in row.spans]


def _stubbed():
    d = pd.DataFrame({"x": ["q", "q"], "soc": ["S1", "S1"], "pt": ["a", "b"],
                      "n": ["1", "2"], "m": ["3", "4"]})
    return rr.as_rtftables(d, drop_cols="x", stub=rr.stub_spec(["soc", "pt"]))[0]


# R test-tm-gaps-g4.R: "FT-TB3054 [FR-TB212]: set_col_header() cells by visible
# position land on the final printed columns"
def test_col_cells_by_visible_position():
    pg = _stubbed()
    assert pg.column_names == ["soc / pt", "n", "m"]
    by_pos = rr.set_col_header(pg, [rr.col_cell((1, 2), "Span")], ["Lab", "N", "M"])
    assert _spans(by_pos.col_header[0]) == [(0, 0, ""), (1, 2, "Span")]
    assert by_pos.col_header[1].labels == ["Lab", "N", "M"]
    by_name = rr.set_col_header(pg, [rr.col_cell(("n", "m"), "Span")], ["Lab", "N", "M"])
    assert by_name.col_header == by_pos.col_header
    one = rr.set_col_header(pg, [rr.col_cell(0, "Only first")])   # 0 is the stub, not "x"
    assert _spans(one.col_header[0])[0] == (0, 0, "Only first")


# R test-tm-gaps-g4.R: "FT-TB3055 [FR-TB213]: set_col_header(...) takes a prebuilt
# header, one argument as a whole header, several as rows"
def test_set_col_header_prebuilt_one_and_several():
    t2 = rr.rtftable(pd.DataFrame({"A": [1], "B": [2]}))
    pre = rr.set_col_header(t2, rr.rtf_col_header([rr.col_cell((0, 1), "Top")], ["a", "b"]))
    assert _spans(pre.col_header[0]) == [(0, 1, "Top")]
    assert pre.col_header[1].labels == ["a", "b"]
    one = rr.set_col_header(t2, ["A1", "B1"])
    assert [h.labels for h in one.col_header] == [["A1", "B1"]]
    two = rr.set_col_header(t2, ["A1", "B1"], ["A2", "B2"])
    assert [h.labels for h in two.col_header] == [["A1", "B1"], ["A2", "B2"]]


# R test-tm-gaps-g4.R: "FT-TB3056 [FR-TB216]: a col_cell pos may be a selector;
# one matching no column or non-adjacent columns is an error"
def test_col_cell_selector_and_pos_errors():
    d = pd.DataFrame({"lab": ["x"], "T1__n": ["1"], "T1__p": ["2"], "T2__n": ["3"]})
    tb = rr.rtftable(d)
    ok = rr.set_col_header(tb, [rr.col_cell(rr.col_key("T1", sep="__", part=0), "Group 1")],
                           ["l", "n", "p", "n"])
    assert _spans(ok.col_header[0])[1] == (1, 2, "Group 1")
    with pytest.raises(ValueError) as e:
        rr.set_col_header(tb, [rr.col_cell(rr.col_key("n", sep="__", part=1), "X")],
                          ["l", "a", "b", "c"])
    assert ('col_key("n") matched non-adjacent data columns (1, 3); a header cell can only '
            "span a contiguous range.") in str(e.value)
    with pytest.raises(ValueError) as e:
        rr.set_col_header(tb, [rr.col_cell(rr.col_key("zzz", sep="__", part=0), "X")],
                          ["l", "a", "b", "c"])
    assert 'col_key("zzz") matched no data columns.' in str(e.value)
    with pytest.raises(ValueError) as e:
        rr.set_col_header(tb, [rr.col_cell(("lab", "zzz"), "X")])
    assert '`pos` column name "zzz" not found in data columns.' in str(e.value)
    with pytest.raises(ValueError) as e:
        rr.set_col_header(tb, [rr.col_cell((0, 8), "X")])
    assert "`pos` 0-8 outside data column range 0..3." in str(e.value)


def _vt_pages():
    # R .g4_vt_pages(): two groups of period, each with two page_by values
    d = pd.DataFrame({"period": ["P1", "P1", "P2", "P2"], "pg": ["1", "2", "1", "2"],
                      "lab": ["x", "y", "z", "w"], "v1": "1", "v2": "2"})
    return rr.as_rtftables(d, split="by_value", group_col="period", page_by="pg",
                           drop_cols=["pg", "period"])


# R test-tm-gaps-g4.R: "FT-TB3057 [FR-TB223]: set_col_header(by = c('group',
# 'rows')) matches on the combination"
def test_set_col_header_values_by_group_and_rows(capsys):
    pg = _vt_pages()
    # Python: each page's .name is its group's base name (docs/r-differences.md)
    assert [p.name for p in pg] == ["P1", "P1", "P2", "P2"]
    hh = rr.rtf_col_header([rr.col_cell((1, 2), "Grp (N={n})")], ["Lab", "a", "b"])
    vals = pd.DataFrame({"group": ["P1", "P2", "P1", "P2"], "rows": ["1", "1", "2", "2"],
                         "n": [1, 2, 3, 4]})              # (P1,1)=1 (P2,1)=2 (P1,2)=3 (P2,2)=4
    out = rr.set_col_header(pg, hh, values=vals, by=["group", "rows"])
    assert [p.col_header[0].spans[1].label for p in out] == \
        ["Grp (N=1)", "Grp (N=3)", "Grp (N=2)", "Grp (N=4)"]
    # "name": R's unique names ("P1...1") are the base names here, one row per group
    byname = rr.set_col_header(pg, hh, values=pd.DataFrame({"name": ["P1", "P2"],
                                                            "n": [11, 13]}), by="name")
    assert [p.col_header[0].spans[1].label for p in byname] == \
        ["Grp (N=11)", "Grp (N=11)", "Grp (N=13)", "Grp (N=13)"]
    # "group", the default, with no group key of its own: the page name
    named = rr.as_rtftables({"A": pd.DataFrame({"g": ["u", "v", "w"], "k": [1, 2, 3]})},
                            split="rows", split_rows=[1, 2])
    assert [p.name for p in named] == ["A", "A", "A"]
    h2 = rr.rtf_col_header([rr.col_cell((0, 1), "N={n}")], ["g", "k"])
    capsys.readouterr()
    seven = rr.set_col_header(named, h2, values=pd.DataFrame({"group": ["A"], "n": [7]}))
    assert ('no group axis, so `by = "group"` matches on the page name instead'
            in capsys.readouterr().err)
    assert [p.col_header[0].spans[0].label for p in seven] == ["N=7"] * 3


# R test-tm-gaps-g4.R: "FT-TB3058 [FR-TB227]: set_col_header() on a named list
# returns a list of the same names"
def test_set_col_header_keeps_page_names_and_multi_df():
    d1 = pd.DataFrame({"Item": ["Age"], "A": ["1"], "B": ["3"]})
    # R's named list is a list of pages carrying .name
    out = rr.set_col_header(rr.as_rtftables({"a": d1, "b": d1}), ["I", "P", "D"])
    assert isinstance(out, list)
    assert [p.name for p in out] == ["a", "b"]
    assert [[h.labels for h in p.col_header] for p in out] == [[["I", "P", "D"]]] * 2
    # a table of several data frames takes the header for each of them
    m = rr.set_col_header(rr.rtftable([d1, d1]), ["i1", "p1", "d1"], ["i2", "p2", "d2"])
    assert len(m.col_header_list) == 2
    assert [h.labels for h in m.col_header_list[0]] == [["i1", "p1", "d1"], ["i2", "p2", "d2"]]
    assert m.col_header_list[1] == m.col_header_list[0]


# R test-tm-gaps-g4.R: "FT-TB3059 [FR-TB232]: add_header_row() places a named
# character row by column name"
def test_add_header_row_named_row_by_column_name():
    t2 = rr.rtftable(pd.DataFrame({"a": ["1"], "b": ["2"]}))
    x = rr.add_header_row(t2, {"b": "B2", "a": "A2"})
    assert x.col_header[0].labels == ["A2", "B2"]
    assert x.col_header[1].labels == ["a", "b"]
    y = rr.add_header_row(t2, {"b": "B2", "a": "A2"}, position="bottom")
    assert y.col_header[-1].labels == ["A2", "B2"]


_HM_KEYS = ["page", "name", "group", "rows", "row", "cell", "from", "to", "text"]


# R test-tm-gaps-g4.R: "FT-TB3060 [FR-TB251]: header_map() has one row per header
# cell of every page; a label cell covers one column"
def test_header_map_one_row_per_cell():
    pg = rr.set_col_header(_vt_pages(), [rr.col_cell((1, 2), "Grp")], ["Lab", "a", "b"])
    hm = rr.header_map(pg)
    assert list(hm[0]) == _HM_KEYS
    # per page: a spanning row of 2 cells (the unspanned column 0 and "Grp") and 3 labels
    assert len(hm) == 4 * (2 + 3)
    assert [r["page"] for r in hm] == [p for p in range(4) for _ in range(5)]
    assert [r["row"] for r in hm] == [0, 0, 1, 1, 1] * 4
    label_cells = [r for r in hm if r["row"] == 1]
    assert all(r["from"] == r["to"] for r in label_cells)
    assert [r["from"] for r in label_cells[:3]] == [0, 1, 2]
    assert [r["text"] for r in label_cells[:3]] == ["Lab", "a", "b"]
    span = [r for r in hm if r["row"] == 0 and r["text"] == "Grp"]
    assert len(span) == 4
    assert all(r["from"] == 1 and r["to"] == 2 for r in span)


def _per_page(hm, key):
    seen, out = set(), []
    for r in hm:
        if r["page"] not in seen:
            seen.add(r["page"])
            out.append(r[key])
    return out


# R test-tm-gaps-g4.R: "FT-TB3061 [FR-TB253]: header_map() gives group (else the
# name without '...n') and rows (NA when none)"
def test_header_map_group_and_rows():
    pg = rr.set_col_header(_vt_pages(), [rr.col_cell((1, 2), "Grp")], ["Lab", "a", "b"])
    hm = rr.header_map(pg)
    assert _per_page(hm, "name") == ["P1", "P1", "P2", "P2"]   # base names in Python
    assert _per_page(hm, "group") == ["P1", "P1", "P2", "P2"]  # the by_value key
    assert _per_page(hm, "rows") == ["1", "2", "1", "2"]       # the page_by value
    d = pd.DataFrame({"p": ["u", "v"], "k": [1, 2]})
    named = rr.header_map(rr.as_rtftables({"A": d, "B": d}, col_header=["p", "k"]))
    assert _per_page(named, "group") == ["A", "B"]             # no group key: the name
    assert _per_page(named, "rows") == [None, None]
    tail = rr.as_rtftables({"A": d}, split="rows", split_rows=1)
    hm2 = rr.header_map(rr.set_col_header(tail, ["p", "k"]))
    assert _per_page(hm2, "group") == ["A", "A"]
    assert all(r["rows"] is None for r in hm2)


# R test-tm-gaps-g4.R: "FT-TB3062 [FR-TB254]: header_map() gives no row to a page
# without a header; a zero-row frame has the same columns"
def test_header_map_page_without_header():
    d = pd.DataFrame({"p": ["u", "v"], "k": [1, 2]})
    with_hdr = rr.rtftable(d, col_header=["p", "k"])
    mixed = rr.header_map([with_hdr, rr.rtftable(d)])
    assert {r["page"] for r in mixed} == {0}
    assert len(mixed) == 2
    # Python: the map is a list of records, so no cell gives an empty list
    # (docs/r-differences.md); its records' keys are those of a page with a header
    assert rr.header_map(rr.rtftable(d)) == []
    assert list(rr.header_map(with_hdr)[0]) == _HM_KEYS


# R test-tm-gaps-g4.R: "FT-TB3063 [FR-TB260]: add_cont_label() puts NA in a
# non-character column and resets the row names"
def test_add_cont_label_na_in_a_non_character_column():
    # R's row names (r7, r9) and their reset are R's: a Frame has no row names
    df = pd.DataFrame({"g": ["B", "B"], "n": [3, 4]})
    out = rr.add_cont_label(df, "G")
    assert out.column_names == ["g", "n"]
    assert [r[0] for r in out.rows] == ["G (Cont.)", "B", "B"]
    assert [r[1] for r in out.rows] == [None, 3, 4]


# ---- paginate_cols() -------------------------------------------------------------------

def _pc_df():
    return pd.DataFrame({"P": ["a", "b"], "A_n": ["1", "2"], "A_m": ["3", "4"],
                         "B_n": ["5", "6"], "B_m": ["7", "8"]})


def _pc_hdr():
    return [[rr.col_cell((1, 2), "Alpha"), rr.col_cell((3, 4), "Beta")],
            ["P", "n", "m", "n", "m"]]


# R test-tm-gaps-g4.R: "FT-TB3065 [FR-TB272]: a list of pages is cut alike;
# positions refer to the printed columns"
def test_paginate_cols_list_cut_alike_and_printed_positions():
    pl = rr.as_rtftables({"a": _pc_df(), "b": _pc_df()}, col_header=_pc_hdr())
    out = rr.paginate_cols(pl, at=3, fit=False)
    assert len(out) == 4
    assert [p.name for p in out] == ["a", "b", "a", "b"]     # R "a...1", "b...1", ...
    assert [",".join(p.column_names) for p in out] == \
        ["P,A_n,A_m", "P,A_n,A_m", "P,B_n,B_m", "P,B_n,B_m"]

    # after drop_cols, a stub and a user col_header: position 2 is "m" of the printed table
    d = pd.DataFrame({"x": ["q", "q"], "soc": ["S1", "S1"], "pt": ["a", "b"],
                      "n": ["1", "2"], "m": ["3", "4"], "k": ["5", "6"]})
    pg = rr.as_rtftables(d, drop_cols="x", stub=rr.stub_spec(["soc", "pt"]),
                         col_header=["Term", "N", "M", "K"])[0]
    assert pg.column_names == ["soc / pt", "n", "m", "k"]
    cut = rr.paginate_cols(pg, at=2, fit=False)
    assert cut[0].column_names == ["soc / pt", "n"]
    assert cut[1].column_names == ["soc / pt", "m", "k"]
    assert [h.labels for h in cut[0].col_header] == [["Term", "N"]]
    assert [h.labels for h in cut[1].col_header] == [["Term", "M", "K"]]

    # a multi-DF table is cut on every constituent frame; an empty list gives an empty list
    multi = rr.paginate_cols(rr.rtftable([_pc_df(), _pc_df()]), at=3, fit=False)
    assert len(multi) == 2
    assert multi[0].section_names == [["P", "A_n", "A_m"]] * 2
    assert multi[1].section_names == [["P", "B_n", "B_m"]] * 2
    assert rr.paginate_cols([], at=1) == []


# R test-tm-gaps-g4.R: "FT-TB3066 [FR-TB283]: paginate_cols() with no way to cut,
# or two, stops with the full message"
def test_paginate_cols_one_way_to_cut():
    tb = rr.rtftable(_pc_df())
    with pytest.raises(ValueError) as e:
        rr.paginate_cols(tb)
    assert str(e.value) == ("One of `at` (the columns to cut before), `cut_by` or `every` "
                            "is required.")
    with pytest.raises(ValueError) as e:
        rr.paginate_cols(tb, at=1, cut_by=[[1, 2]])
    assert str(e.value) == "Give one of `at` or `cut_by`, not both."
    two_ways = "`paginate_cols()`: say where to cut one way -- `at`, `cut_by` or `every`."
    with pytest.raises(ValueError) as e:
        rr.paginate_cols(tb, at=1, every=2)
    assert str(e.value) == two_ways
    with pytest.raises(ValueError) as e:
        rr.paginate_cols(tb, cut_by=[[1, 2]], every=2)
    assert str(e.value) == two_ways


# R test-tm-gaps-g4.R: "FT-TB3067 [FR-TB285]: every column kept stops with the
# message of at/every or of cut_by"
def test_paginate_cols_every_column_kept():
    tb = rr.rtftable(_pc_df())
    with pytest.raises(ValueError) as e:
        rr.paginate_cols(tb, at=3, keep=[0, 1, 2, 3, 4])
    assert str(e.value) == ("`paginate_cols()` produced no column blocks: every column is a "
                            "kept (row-heading) column.")
    with pytest.raises(ValueError) as e:
        rr.paginate_cols(tb, cut_by="_", keep=[0, 1, 2, 3, 4])
    assert str(e.value) == "`cut_by` left no columns to split: every column is a kept column."


# R test-tm-gaps-g4.R: "FT-TB3068 [FR-TB286]: paginate_cols() on a list that is not
# pages, or pages of differing columns, stops"
def test_paginate_cols_list_of_non_pages_or_differing_columns():
    with pytest.raises(TypeError) as e:
        rr.paginate_cols([1, 2], at=1)
    # R names the type 'numeric'; Python its own type name
    assert str(e.value) == ("`paginate_cols()` on a list expects every element to be an "
                            "rtftable (as returned by as_rtftables()); element 1 is 'int'.")
    with pytest.raises(ValueError) as e:
        rr.paginate_cols([rr.rtftable(_pc_df()), rr.rtftable(_pc_df().iloc[:, :3])], at=1)
    assert str(e.value) == ("`paginate_cols()` needs every page to have the same columns; "
                            "page 1 has 5 and page 2 has 3.")


# ---- blank rows ------------------------------------------------------------------------
# set_blank_rows() gives 0-based positions (BEFORE_FIRST, i = after row i); an
# rtftable's .blank_rows holds R's form (0 = before the first row, k = after row k).

def _blank_df():
    return pd.DataFrame({"g": ["A", "A", "B", "B", "C"], "v": [1, 2, 3, 4, 5]})


# R test-tm-gaps-g4.R: "FT-TB3069 [FR-TB301]: set_blank_rows() gives sorted, unique
# integer positions and leaves the data"
def test_set_blank_rows_sorted_unique_and_data_kept():
    df = _blank_df()
    out = rr.set_blank_rows(df, blank_rows=[2, 0, 2, BEFORE_FIRST])   # R c(3, 1, 3, 0)
    assert out.blank_rows == [BEFORE_FIRST, 0, 2]                    # R c(0, 1, 3)
    assert out.column_names == ["g", "v"]
    assert out.rows == [["A", 1], ["A", 2], ["B", 3], ["B", 4], ["C", 5]]


# R test-tm-gaps-g4.R: "FT-TB3070 [FR-TB306]: set_blank_rows() drops an NA and a
# position above nrow(data) without a warning; -1 is after the last row"
def test_set_blank_rows_drops_na_and_past_the_end(recwarn):
    df = _blank_df()
    assert rr.set_blank_rows(df, blank_rows=[AFTER_LAST, 1]).blank_rows == [1, 4]
    assert rr.set_blank_rows(df, blank_rows=[None, 98, 1]).blank_rows == [1]
    assert len(recwarn) == 0
    # R drops -5 too; Python refuses a bare negative position (docs/r-differences.md 2.)
    with pytest.raises(ValueError, match="AFTER_LAST"):
        rr.set_blank_rows(df, blank_rows=[-5, 1])


# R test-tm-gaps-g4.R: "FT-TB3071 [FR-TB308]: a by_change spec is resolved on this
# data frame, each page on its own rows"
def test_by_change_resolved_per_page():
    df = _blank_df()
    assert rr.set_blank_rows(df, blank_rows=rr.blank_rows_by_change("g")).blank_rows == [1, 3]
    d2 = pd.DataFrame({"grp": ["A", "A", "B", "B", "C", "C"], "v": range(1, 7)})
    p = rr.as_rtftables(d2, blank_rows=rr.blank_rows_by_change("grp"), split="rows",
                        split_rows=3)
    assert len(p) == 2
    assert [r[0] for r in p[0].rows] == ["A", "A", "B"]
    assert p[0].blank_rows == [2]                                   # A,A | B
    assert [r[0] for r in p[1].rows] == ["B", "C", "C"]
    assert p[1].blank_rows == [1]                                   # B | C,C


# R test-tm-gaps-g4.R: "FT-TB3072 [FR-TB309]: a plain list of forms is unioned,
# duplicates dropped"
def test_list_of_forms_unioned():
    out = rr.set_blank_rows(_blank_df(), blank_rows=[0, rr.blank_rows_by_change("g"),
                                                     rr.blank_rows_by_rule("g", "^C")])
    # 0; the group changes after rows 1 and 3; "^C" (row 4) gets a blank before it: 3 again
    assert out.blank_rows == [0, 1, 3]                              # R c(1, 2, 4)


# R test-tm-gaps-g4.R: "FT-TB3073 [FR-TB313]: set_blank_rows(group_col) names the
# column groups are detected on"
def test_set_blank_rows_group_col():
    d3 = pd.DataFrame({"id": ["x1", "x2", "x3", "x4"], "grp": ["A", "A", "B", "B"]})

    def at(**k):
        return rr.set_blank_rows(d3, "between_groups", **k).blank_rows

    assert at(group_col=1) == [1]
    assert at(group_col="grp") == [1]
    assert at(group_col=None) == [0, 1, 2]                          # column 0: every id differs
    assert at() == [0, 1, 2]
    # used only with "between_groups"
    assert rr.set_blank_rows(d3, [0, 1], group_col=1).blank_rows == [0, 1]


# R test-tm-gaps-g4.R: "FT-TB3074 [FR-TB315]: set_blank_rows(group_by) auto equals
# the matching mode; a bogus value is refused"
def test_set_blank_rows_group_by():
    d4 = pd.DataFrame({"g": ["A", "", "", "B", "", "C"], "v": range(1, 7)})

    def at(d, **k):
        return rr.set_blank_rows(d, "between_groups", **k).blank_rows

    assert at(d4, group_by="filled") == [2, 4]
    assert at(d4) == at(d4, group_by="filled")
    assert at(d4, group_by="auto") == at(d4, group_by="filled")
    assert at(d4, group_by="value") == [0, 2, 3, 4]
    with pytest.raises(ValueError, match="should be one of .auto., .indent., .value., .filled."):
        at(d4, group_by="bogus")
    d5 = pd.DataFrame({"g": ["P", "  a", "  b", "Q", "  c"], "v": range(1, 6)})
    assert at(d5, group_by="indent") == [2]
    assert at(d5) == [2]


# R test-tm-gaps-g4.R: "FT-TB3075 [FR-TB317]: blank_rows_by_change() holds its four
# settings and no positions; set_blank_rows() resolves it"
def test_blank_rows_by_change_holds_four_settings():
    import dataclasses

    x = rr.blank_rows_by_change(["a", "b"], group_by="value", include_before_first=False,
                                include_after_last=True)
    assert [f.name for f in dataclasses.fields(x)] == \
        ["cols", "group_by", "include_before_first", "include_after_last"]
    assert list(x.cols) == ["a", "b"]
    assert x.group_by == "value"
    assert x.include_before_first is False
    assert x.include_after_last is True
    df = _blank_df()
    assert rr.set_blank_rows(df, blank_rows=rr.blank_rows_by_change("g")).blank_rows == [1, 3]


# R test-tm-gaps-g4.R: "FT-TB3076 [FR-TB318]: a change in any of the columns gets a
# blank row"
def test_by_change_over_several_columns():
    df = pd.DataFrame({"a": ["p", "p", "q", "q", "q"], "b": ["u", "v", "v", "w", "w"]})

    def br(spec):
        return rr.rtftable(df, blank_rows=spec).blank_rows

    assert br(rr.blank_rows_by_change("a")) == [0, 2, 5]
    assert br(rr.blank_rows_by_change("b")) == [0, 1, 3, 5]
    assert br(rr.blank_rows_by_change(["a", "b"])) == [0, 1, 2, 3, 5]


# R test-tm-gaps-g4.R: "FT-TB3077 [FR-TB323]: blank_rows_by_change(group_by =
# 'auto') on an indented column acts as 'indent'"
def test_by_change_auto_on_an_indented_column():
    d6 = pd.DataFrame({"g": ["P", "  a", "  b", "Q", "  c"]})

    def br(spec):
        return rr.rtftable(d6, blank_rows=spec).blank_rows

    indent = br(rr.blank_rows_by_change("g", group_by="indent"))
    assert indent == [0, 3, 5]
    assert br(rr.blank_rows_by_change("g", group_by="auto")) == indent
    assert br(rr.blank_rows_by_change("g")) == [0, 1, 2, 3, 4, 5]    # "value" default


# R test-tm-gaps-g4.R: "FT-TB3078 [FR-TB325 FR-TB326]: any include_before_first /
# include_after_last other than TRUE counts as FALSE"
@pytest.mark.parametrize("v", ["yes", 1, None, False])
def test_include_other_than_true_is_false(v):
    df = pd.DataFrame({"a": ["p", "p", "q", "q", "q"]})
    before = rr.rtftable(df, blank_rows=rr.blank_rows_by_change("a", include_before_first=v))
    assert before.blank_rows == [2, 5]                              # no 0
    after = rr.rtftable(df, blank_rows=rr.blank_rows_by_change("a", include_after_last=v))
    assert after.blank_rows == [0, 2]                               # no nrow(data)
    assert rr.rtftable(df, blank_rows=rr.blank_rows_by_change("a")).blank_rows == [0, 2, 5]


# R test-tm-gaps-g4.R: "FT-TB3079 [FR-TB327]: a column that is not in the data
# warns and the other columns still apply"
def test_by_change_missing_column_warns():
    df = pd.DataFrame({"a": ["p", "p", "q", "q", "q"]})
    with pytest.warns(UserWarning) as w:
        tb = rr.rtftable(df, blank_rows=rr.blank_rows_by_change(["x", "a"]))
    assert str(w[0].message) == "blank_rows_by_change column 'x' not found; ignored."
    assert tb.blank_rows == [0, 2, 5]


# R test-tm-gaps-g4.R: "FT-TB3080 [FR-TB328]: one row has no change to find: only
# the before-first and after-last rows"
def test_one_row_has_only_the_fences():
    one = pd.DataFrame({"g": ["A"]})
    assert rr.rtftable(one, blank_rows=rr.blank_rows_by_change("g")).blank_rows == [0, 1]
    none = rr.blank_rows_by_change("g", include_before_first=False, include_after_last=False)
    assert rr.rtftable(one, blank_rows=none).blank_rows == []


# R test-tm-gaps-g4.R: "FT-TB3081 [FR-TB329]: a by_change spec resolved on a page
# never falls on its first or last row"
def test_by_change_on_a_page_never_at_its_edges():
    df = _blank_df()
    spec = rr.blank_rows_by_change("g", include_before_first=True, include_after_last=True)
    pos = rr.set_blank_rows(df, blank_rows=spec).blank_rows
    assert pos == [1, 3]                                            # R c(2, 4)
    assert BEFORE_FIRST not in pos and len(df) - 1 not in pos
    assert rr.as_rtftables(df, blank_rows=spec)[0].blank_rows == [2, 4]


# R test-tm-gaps-g4.R: "FT-TB3082 [FR-TB330]: blank_rows_by_rule() holds col,
# pattern and where"
def test_blank_rows_by_rule_holds_col_pattern_where():
    import dataclasses

    x = rr.blank_rows_by_rule("lab", "^Total", "after")
    assert [f.name for f in dataclasses.fields(x)] == ["col", "pattern", "where"]
    assert x.col == "lab"
    assert x.pattern == "^Total"
    assert x.where == "after"
    assert rr.blank_rows_by_rule("lab", "^Total").where == "before"


# R test-tm-gaps-g4.R: "FT-TB3083 [FR-TB333]: a missing value in the column never
# matches the pattern"
def test_by_rule_missing_value_never_matches():
    df = pd.DataFrame({"lab": ["a", None, "Total"]})
    assert rr.rtftable(df, blank_rows=rr.blank_rows_by_rule("lab", ".")).blank_rows == [0, 2]
    assert rr.rtftable(df, blank_rows=rr.blank_rows_by_rule("lab", ".", "after")).blank_rows \
        == [1, 3]


# ---- set_decimal_split() ---------------------------------------------------------------

def _ds_df():
    return pd.DataFrame({"Item": ["a", "b"], "Mean": ["12.5", "3.25"], "SD": ["1.0", "0.5"]})


# R test-tm-gaps-g4.R: "FT-TB3084 [FR-TB341]: the console preview of a split table
# shows the cells unsplit"
def test_preview_of_a_split_table_is_unsplit():
    tb = rr.rtftable(_ds_df())
    sp = rr.set_decimal_split(tb, cols=1)
    assert sp.decimal_split is not None
    assert sp.rows == tb.rows
    shown = str(sp)
    assert shown == str(tb)
    assert "12.5" in shown and "3.25" in shown


# R test-tm-gaps-g4.R: "FT-TB3085 [FR-TB343]: set_decimal_split() on a list of
# non-tables stops with the message"
def test_set_decimal_split_list_of_non_tables():
    with pytest.raises(TypeError) as e:
        rr.set_decimal_split([1, 2], cols=0)
    # R names the type 'numeric'; Python its own type name
    assert str(e.value) == ("`set_decimal_split()` on a list expects every element to be an "
                            "rtftable (as returned by as_rtftables()); element 1 is 'int'.")


# R test-tm-gaps-g4.R: "FT-TB3086 [FR-TB344]: set_decimal_split(cols) is stored as
# positions of the final printed columns"
def test_set_decimal_split_cols_stored_as_printed_positions():
    tb = rr.rtftable(_ds_df())
    assert rr.set_decimal_split(tb, cols=1).decimal_split["cols"] == [1]
    assert rr.set_decimal_split(tb, cols=["Mean", 2]).decimal_split["cols"] == [1, 2]
    d = pd.DataFrame({"x": ["q", "q"], "soc": ["S1", "S1"], "pt": ["a", "b"],
                      "n": ["1.5", "2.25"], "m": ["3", "4"]})
    pg = rr.as_rtftables(d, drop_cols="x", stub=rr.stub_spec(["soc", "pt"]))[0]
    assert pg.column_names == ["soc / pt", "n", "m"]
    assert rr.set_decimal_split(pg, cols="m").decimal_split["cols"] == [2]
    assert rr.set_decimal_split(pg, cols=["n", 2]).decimal_split["cols"] == [1, 2]


# R test-tm-gaps-g4.R: "FT-TB3087 [FR-TB347]: set_decimal_split(cols) of a missing
# column or an outside position stops with the message"
def test_set_decimal_split_bad_cols():
    tb = rr.rtftable(_ds_df())
    with pytest.raises(ValueError) as e:
        rr.set_decimal_split(tb, cols="Nope")
    assert str(e.value) == "`set_decimal_split(cols)` column 'Nope' not found in the table."
    with pytest.raises(ValueError) as e:
        rr.set_decimal_split(tb, cols=8)
    assert str(e.value) == "`set_decimal_split(cols)` index 8 out of range (0..2)."


# R test-tm-gaps-g4.R: "FT-TB6701 [FR-TB120]: a read_meta token another adapter
# knows is skipped, a token no adapter knows stops, a wrong type stops"
def test_read_meta_tokens_across_adapters():
    gt = pytest.importorskip("great_tables")
    g = gt.GT(pd.DataFrame({"p": ["x"]})).tab_header(title="TT")
    df = pd.DataFrame({"a": [1, 2], "b": [3, 4]})
    df.attrs["labels"] = {"a": "Label A"}
    # gt with the data frame's token: accepted and ignored
    assert rr.as_rtftables(g, read_meta="labels") == rr.as_rtftables(g, read_meta=[])
    assert rr.as_rtftables(g, read_meta=["labels", "titles"]) == \
        rr.as_rtftables(g, read_meta="titles")
    # a list mixing the two shares one read_meta: each reads the tokens it knows
    mixed = rr.as_rtftables([g, df], read_meta=["labels", "titles"])
    assert mixed[0].titles == ["TT"]
    assert [h.labels for h in mixed[1].col_header] == [["Label A", "b"]]
    only_labels = rr.as_rtftables([g, df], read_meta="labels")
    assert only_labels[0].titles is None
    assert [h.labels for h in only_labels[1].col_header] == [["Label A", "b"]]
    # a token no adapter knows stops, on gt, on a data frame and in a list
    with pytest.raises(ValueError) as e:
        rr.as_rtftables(g, read_meta="lables")
    assert _quotes(str(e.value)) == (
        "Unknown gt `read_meta` token(s): 'lables'.  Allowed: 'col_header', 'alignment', "
        "'spanning', 'widths', 'titles', 'footnotes', 'footnote_marks', 'styles'; tokens "
        "only another adapter reads are skipped: 'labels'")
    with pytest.raises(ValueError) as e:
        rr.as_rtftables(df, read_meta=["labels", "lables"])
    assert _quotes(str(e.value)).startswith(       # R "data.frame" in Python's terms
        "Unknown data frame `read_meta` token(s): 'lables'.  Allowed: 'labels'; tokens only "
        "another adapter reads are skipped:")
    with pytest.raises(ValueError) as e:
        rr.as_rtftables([g, df], read_meta=["labels", "lables"])
    assert _quotes(str(e.value)).startswith("Unknown gt `read_meta` token(s): 'lables'")
    # the type guard (R NA has no Python value; R's message in Python's terms)
    msg = "`read_meta` must be False/True or a list of token names."
    with pytest.raises(ValueError) as e:
        rr.as_rtftables(g, read_meta=1)
    assert str(e.value) == msg
    with pytest.raises(ValueError) as e:
        rr.as_rtftables([g, df], read_meta=[True, False])
    assert str(e.value) == msg

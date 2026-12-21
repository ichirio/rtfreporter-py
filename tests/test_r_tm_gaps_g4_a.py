"""Port of R tests/testthat/test-tm-gaps-g4.R (P5d batch b, part g4a):
FT-TB3000 .. FT-TB3043 -- as_rtftable() / as_rtftables() (sources,
read_meta, splits, sorting, blank rows, cell formats, na, listing, stub,
widths, forwarded settings) and rtf_tables() (titles, footnotes, tokens,
auto_section).

The expected values are R's, written in the R test; positions are 0-based
here (docs/r-differences.md).  The rtables / rlistings / huxtable /
flextable / gtsummary / tfrmt / table_plan parts of a block are R-only and
left out.
"""

import pytest

import rtfreporter as rr

pd = pytest.importorskip("pandas")

NBSP = " "


def _unindent(xs):
    # a label column without its indent (spaces or non-breaking spaces)
    return [str(x).replace(NBSP, " ").strip() for x in xs]


def _col(t, j):
    return [r[j] for r in t.rows]


def _labels(t):
    return [h.labels if h.kind == "labels" else h.spans for h in t.col_header]


def _bodies(pages):
    return [p.rows for p in pages]


def _gt():
    return pytest.importorskip("great_tables")


def _ab():
    return pd.DataFrame({"a": ["x", "y"], "b": [1.5, 2.5]})


def _soc():
    return pd.DataFrame({"soc": ["S1", "S1", "S2"], "pt": ["p1", "p2", "p3"],
                         "n": ["1", "2", "3"], "x": ["q", "r", "s"]})


def _adsl():
    return pd.DataFrame({
        "USUBJID": ["01-701-1015", "01-701-1023", "01-701-1028"],
        "AEDECOD": ["HYPERGLYCAEMIA", "UPPER RESPIRATORY TRACT INFECTION", "SKIN ULCER"],
        "AELOC": ["UPPER", None, "LOWER"],
        "ARM": ["Placebo", "Xanomeline High Dose", "Xanomeline Low Dose"],
    })


def _spec():
    return rr.listing_spec([
        rr.listing_col("USUBJID", width=11, label="Unique\nSubject ID"),
        rr.listing_col(["AEDECOD", "AELOC"], width=16, label="Preferred Term/\nLocation"),
        rr.listing_col("ARM", width=12, label="Treatment Arm"),
    ])


# ---- as_rtftable() ------------------------------------------------------------

# R test-tm-gaps-g4.R: "FT-TB3000 [FR-TB102]: as_rtftable() takes a gt_tbl, an
# rtables tree, a listing_df and a huxtable" (the gt part; the others are R-only)
def test_tb3000_as_rtftable_takes_a_gt():
    gt = _gt()
    g = rr.as_rtftable(gt.GT(_ab()))
    assert isinstance(g, rr.RtfTable)
    assert _col(g, 0) == ["x", "y"]
    assert _col(g, 1) == ["1.5", "2.5"]


# R test-tm-gaps-g4.R: "FT-TB3002 [FR-TB107]: as_rtftable(read_meta) reads all by
# default and only the tokens given"
def test_tb3002_read_meta_all_and_one_token():
    gt = _gt()
    g = gt.GT(_ab()).tab_spanner("S", columns=["a", "b"]).tab_header(title="TT")
    every = rr.as_rtftable(g)
    assert len(every.col_header) == 2          # the spanner row and the label row
    assert every.col_header[0].spans[0].label == "S"
    assert every.titles == ["TT"]

    hdr = rr.as_rtftable(g, read_meta=["col_header"])
    assert _labels(hdr) == [["a", "b"]]
    assert hdr.titles is None

    # R: col_header NULL -- the column names, no header of the source's
    none = rr.as_rtftable(g, read_meta=False)
    assert not none.col_header_given
    assert none.titles is None


# R test-tm-gaps-g4.R: "FT-TB3003 [FR-TB108]: as_rtftable(...) forwards to
# rtftable(); an explicit value wins"
def test_tb3003_explicit_value_wins_over_the_gt():
    gt = _gt()
    g = gt.GT(_ab()).cols_label(a="GA", b="GB").cols_width({"a": "100px", "b": "300px"})
    own = rr.as_rtftable(g)
    assert own.column_widths_twips == [1500, 4500]       # the gt's own widths
    assert _labels(own) == [["GA", "GB"]]
    tb = rr.as_rtftable(g, col_rel_width=[1, 3], col_header=["P", "Q"])
    assert tb.col_rel_width == [1, 3]
    assert _labels(tb) == [["P", "Q"]]


# R test-tm-gaps-g4.R: "FT-TB3004 [FR-TB109]: as_rtftable() acts as
# as_rtftables()[[1]] for the other settings"
def test_tb3004_as_rtftable_is_the_first_page():
    s = _soc()
    stub = rr.stub_spec(["soc", "pt"])
    assert rr.as_rtftable(s, stub=stub) == rr.as_rtftables(s, stub=stub)[0]
    assert rr.as_rtftable(s, drop_cols="x") == rr.as_rtftables(s, drop_cols="x")[0]
    assert (rr.as_rtftable(s, sort_by="n", sort_desc=True)
            == rr.as_rtftables(s, sort_by="n", sort_desc=True)[0])
    assert (rr.as_rtftable(s, collapse_repeats="soc")
            == rr.as_rtftables(s, collapse_repeats="soc")[0])
    h = pd.DataFrame({"lab": ["a", "b"], "T|n": ["1", "2"], "T|pct": ["3", "4"]})
    assert rr.as_rtftable(h, header_sep="|") == rr.as_rtftables(h, header_sep="|")[0]
    assert len(rr.as_rtftable(h, header_sep="|").col_header) == 2
    assert (rr.as_rtftable(_adsl(), listing=_spec())
            == rr.as_rtftables(_adsl(), listing=_spec())[0])


# ---- as_rtftables(): result, sources, read_meta ------------------------------

# R test-tm-gaps-g4.R: "FT-TB3005 [FR-TB111]: the list is named for a value-based
# split and a named list"
def test_tb3005_pages_named_by_value_and_by_list_name():
    d = pd.DataFrame({"grp": ["A", "A", "B"], "v": ["1", "2", "3"]})
    res = rr.as_rtftables(d, split="by_value", group_col="grp")
    assert [p.name for p in res] == ["A", "B"]
    assert _col(res[0], 1) == ["1", "2"]
    assert _col(res[1], 1) == ["3"]
    assert isinstance(res, list) and len(res) == 2
    assert all(isinstance(p, rr.RtfTable) for p in res)
    assert len(rr.as_rtftables(d, split="rows", split_rows=2)) == 2   # R split_rows = 3

    # R's named list is a dict of data frames here
    lst = rr.as_rtftables({"a": pd.DataFrame({"x": ["1"]}), "b": pd.DataFrame({"x": ["2"]})})
    assert [p.name for p in lst] == ["a", "b"]
    assert [p.name for p in rr.as_rtftables(d)] == [None]


# R test-tm-gaps-g4.R: "FT-TB3006 [FR-TB114]: as_rtftables() gives the rendered
# body of each source" (the gt part)
def test_tb3006_gt_body_hidden_column_and_group_rows():
    gt = _gt()
    d = pd.DataFrame({"g": ["A", "A", "B", "B"], "v": ["a", "b", "c", "d"],
                      "n": [1, 2, 3, 4], "h": [5, 6, 7, 8]})
    body = rr.as_rtftables(gt.GT(d, groupname_col="g").cols_hide("h"))[0]
    assert body.column_names == ["v", "n"]                 # the hidden column is gone
    assert body.nrows == 6                                 # 4 rows + 2 group rows
    assert [x.replace(NBSP, " ") for x in _col(body, 0)] == ["A", "  a", "  b", "B", "  c", "  d"]
    assert _col(body, 1) == ["", "1", "2", "", "3", "4"]


# R test-tm-gaps-g4.R: "FT-TB3008 [FR-TB116]: a list input names pages
# '<list name>.<page name>'; an empty list gives list()"
def test_tb3008_list_name_dot_page_name():
    d = pd.DataFrame({"grp": ["A", "A", "B"], "v": ["1", "2", "3"]})
    res = rr.as_rtftables({"X": d}, split="by_value", group_col="grp")
    assert [p.name for p in res] == ["X.A", "X.B"]
    assert _col(res[0], 1) == ["1", "2"]
    assert rr.as_rtftables([]) == []


# an unnamed page among named ones is '<list name>.', as R pastes "" (checked
# against R at c5059b3: a split naming its pages c("a", "") gives "K.a", "K.")
def test_list_name_of_an_unnamed_page_among_named_ones():
    from rtfreporter.pagination import Frame

    def split(f, **_):
        a = Frame(f.column_names, f.rows[:2])
        a.name = "a"
        return [a, Frame(f.column_names, f.rows[2:])]
    d = pd.DataFrame({"g": ["A", "A", "B", "B", "C"], "v": ["1", "2", "3", "4", "5"]})
    assert [p.name for p in rr.as_rtftables({"K": d}, split=split)] == ["K.a", "K."]


# R test-tm-gaps-g4.R: "FT-TB3009 [FR-TB118]: as_rtftables(read_meta) reads all by
# default and only the token given"
def test_tb3009_each_read_meta_token_alone():
    gt = _gt()
    from great_tables import loc, style

    g = (gt.GT(_ab()).tab_spanner("S", columns=["a", "b"]).tab_header(title="TT")
         .tab_source_note("SN").cols_width({"a": "100px", "b": "300px"})
         .cols_align("right", columns="b")
         .tab_style(style.text(weight="bold"), loc.body(columns="b", rows=[0])))
    every = rr.as_rtftables(g)[0]
    assert every.titles == ["TT"]
    assert every.footnotes == ["SN"]
    assert len(every.col_header) == 2                        # spanning
    assert every.column_widths_twips == [1500, 4500]         # widths
    assert every.cell_styles is not None                     # styles

    def only(tok):
        return rr.as_rtftables(g, read_meta=[tok])[0]

    t = only("titles")
    assert t.titles == ["TT"]
    assert t.footnotes is None
    assert not t.col_header_given
    assert t.column_widths_twips is None
    f = only("footnotes")
    assert f.footnotes == ["SN"]
    assert f.titles is None
    w = only("widths")
    assert w.column_widths_twips == [1500, 4500]
    assert w.titles is None
    assert not w.col_header_given
    a = only("alignment")
    assert a.col_spec[1].align == "right"
    assert a.column_widths_twips is None
    assert a.titles is None
    s = only("styles")
    assert s.cell_styles is not None
    assert s.column_widths_twips is None
    assert s.titles is None
    assert only("titles").cell_styles is None

    # a data frame: "labels" reads the column labels (pandas attrs here)
    df = pd.DataFrame({"a": [1, 2], "b": [3, 4]})
    df.attrs["labels"] = {"a": "Label A"}
    assert _labels(rr.as_rtftables(df, read_meta=["labels"])[0]) == [["Label A", "b"]]
    assert not rr.as_rtftables(df, read_meta=False)[0].col_header_given


# R test-tm-gaps-g4.R: "FT-TB3011 [FR-TB120]: an unknown read_meta token and a
# wrong type stop with the given message"
def test_tb3011_read_meta_messages():
    gt = _gt()
    g = gt.GT(pd.DataFrame({"a": ["x"]}))
    with pytest.raises(ValueError) as e:
        rr.as_rtftables(g, read_meta=["bogus"])
    # R's sQuote(): curly quotes outside testthat, straight inside it
    got = str(e.value).replace("\u2018", "'").replace("\u2019", "'")
    assert ("Unknown gt `read_meta` token(s): 'bogus'.  Allowed: 'col_header', 'alignment', "
            "'spanning', 'widths', 'titles', 'footnotes', 'footnote_marks', 'styles'"
            in got)
    # R "a character vector of tokens": a list of token names here
    msg = "`read_meta` must be False/True or a list of token names."
    df = pd.DataFrame({"a": ["x"]})
    for bad in (1, [True, False]):
        with pytest.raises((ValueError, TypeError)) as e:
            rr.as_rtftables(df, read_meta=bad)
        assert msg in str(e.value)
    with pytest.raises((ValueError, TypeError)) as e:
        rr.as_rtftables(g, read_meta=1)
    assert msg in str(e.value)


# ---- as_rtftables(): split, max_rows, split_rows, group_col, group_by --------

def _grp8():
    return pd.DataFrame({"grp": ["A"] * 6 + ["B", "B"], "v": [str(i) for i in range(1, 9)]})


# R test-tm-gaps-g4.R: "FT-TB3012 [FR-TB121]: group_safe writes the continuation
# label for a group over max_rows; none is the default"
def test_tb3012_group_safe_cont_label_and_none_default():
    d = _grp8()
    p = rr.as_rtftables(d, split="group_safe", max_rows=4, group_col="grp", group_by="value")
    assert len(p) == 3
    assert _col(p[0], 1) == ["1", "2", "3", "4"]
    assert _col(p[1], 0) == ["A (Cont.)", "A", "A"]
    assert _col(p[1], 1) == ["", "5", "6"]
    assert _col(p[2], 0) == ["B", "B"]
    p2 = rr.as_rtftables(d, split="group_safe", max_rows=4, group_col="grp",
                         group_by="value", cont_label=" (cont.)")
    assert _col(p2[1], 0)[0] == "A (cont.)"

    # "none" is the default: one page, whatever max_rows says
    assert len(rr.as_rtftables(d, max_rows=2)) == 1
    assert _col(rr.as_rtftables(d, max_rows=2)[0], 1) == [str(i) for i in range(1, 9)]
    assert _bodies(rr.as_rtftables(d)) == _bodies(rr.as_rtftables(d, split="none"))


# R test-tm-gaps-g4.R: "FT-TB3013 [FR-TB122]: a custom split is called with the
# documented arguments on the cell-formatted body"
def test_tb3013_custom_split_arguments_and_result():
    from rtfreporter.pagination import Frame

    d = _grp8()
    seen = {}

    def rule(df, max_rows, group_col, group_by, cont_label, min_group_rows):
        seen.update(df=df, max_rows=max_rows, group_col=group_col, group_by=group_by,
                    cont_label=cont_label, min_group_rows=min_group_rows)
        # R's named list: a dict of frames names the pages
        return {"first": Frame(df.column_names, df.rows[:3]),
                "second": Frame(df.column_names, df.rows[3:])}

    res = rr.as_rtftables(d, split=rule, max_rows=3, group_col="grp", group_by="value",
                          cont_label=" (more)", min_group_rows=4,
                          cell_format=lambda x: [f"<{v}>" for v in x])
    assert list(seen) == ["df", "max_rows", "group_col", "group_by", "cont_label",
                          "min_group_rows"]
    assert seen["max_rows"] == 3
    assert seen["group_col"] == "grp"
    assert seen["group_by"] == "value"
    assert seen["cont_label"] == " (more)"
    assert seen["min_group_rows"] == 4
    assert [r[1] for r in seen["df"].rows] == [f"<{i}>" for i in range(1, 9)]  # cell-formatted
    assert [r[0] for r in seen["df"].rows] == list(d["grp"])                 # column 0 left alone
    assert [p.name for p in res] == ["first", "second"]   # the names become page names
    assert _col(res[1], 1) == [f"<{i}>" for i in range(4, 9)]

    msg = "A custom `split` function must return a non-empty list of Frame objects."
    for bad in (lambda df, **kw: [], lambda df, **kw: 1, lambda df, **kw: [1]):
        with pytest.raises(ValueError) as e:
            rr.as_rtftables(d, split=bad)
        assert msg in str(e.value)


# R test-tm-gaps-g4.R: "FT-TB3014 [FR-TB124]: max_rows is ignored by none and rows
# and is required by group_safe"
def test_tb3014_max_rows_ignored_or_required():
    d = pd.DataFrame({"grp": ["A", "A", "B", "B", "C", "C"],
                      "v": [str(i) for i in range(1, 7)]})
    assert len(rr.as_rtftables(d, max_rows=3)) == 1                     # split = "none"
    r = rr.as_rtftables(d, split="rows", split_rows=3, max_rows=1)       # R split_rows = 4
    assert [p.nrows for p in r] == [3, 3]
    gs = rr.as_rtftables(d, split="group_safe", max_rows=2)
    assert [p.nrows for p in gs] == [2, 2, 2]
    assert _col(gs[1], 0) == ["B", "B"]
    for s in ("group_safe", "group_force"):
        with pytest.raises(ValueError) as e:
            rr.as_rtftables(d, split=s)
        assert f'`max_rows` is required when split = "{s}".' in str(e.value)


# R test-tm-gaps-g4.R: "FT-TB3015 [FR-TB126]: split_rows = c(20, 40) cuts 1:19,
# 20:39, 40:nrow and is ignored by the other splits"
def test_tb3015_split_rows_cuts_and_is_ignored_elsewhere():
    d = pd.DataFrame({"a": [str(i) for i in range(1, 61)], "b": list(range(1, 61))})
    # R split_rows = c(20, 40): cut before rows 20 and 40 (1-based) = 19, 39 here
    p = rr.as_rtftables(d, split="rows", split_rows=[19, 39])
    assert [x.nrows for x in p] == [19, 20, 21]
    assert _col(p[0], 0) == [str(i) for i in range(1, 20)]
    assert _col(p[1], 0) == [str(i) for i in range(20, 40)]
    assert _col(p[2], 0) == [str(i) for i in range(40, 61)]
    for s in ("none", "group_safe", "group_force", "by_value"):
        with_sr = rr.as_rtftables(d, split=s, max_rows=25, split_rows=[19, 39])
        without = rr.as_rtftables(d, split=s, max_rows=25)
        assert _bodies(with_sr) == _bodies(without), s
    assert len(rr.as_rtftables(d, split="none", split_rows=[19, 39])) == 1
    assert len(rr.as_rtftables(d, split="group_force", max_rows=25, split_rows=[19, 39])) == 3


# R test-tm-gaps-g4.R: "FT-TB3016 [FR-TB127]: group_col by name or position, NULL
# = column 1, a factor is coerced for the continuation label"
def test_tb3016_group_col_forms_and_a_categorical():
    f = pd.DataFrame({"x": ["a", "b", "c", "d"], "grp": ["A", "A", "B", "B"], "v": [1, 2, 3, 4]})
    by_name = rr.as_rtftables(f, split="group_force", max_rows=3, group_col="grp")
    by_pos = rr.as_rtftables(f, split="group_force", max_rows=3, group_col=1)
    assert _bodies(by_name) == _bodies(by_pos)
    assert [p.nrows for p in by_name] == [2, 2]

    g = pd.DataFrame({"grp": ["A", "A", "A", "B"], "v": [1, 2, 3, 4]})
    for s in ("group_safe", "group_force", "by_value"):
        dflt = rr.as_rtftables(g, split=s, max_rows=2)
        assert _bodies(dflt) == _bodies(rr.as_rtftables(g, split=s, max_rows=2, group_col=0)), s
        assert _bodies(dflt) == _bodies(rr.as_rtftables(g, split=s, max_rows=2,
                                                         group_col="grp")), s
    # R names the pages "A...1", "A...2", "B"; a page's name here is its group's
    # (docs/r-differences.md, header_map()'s `name`)
    assert [p.name for p in rr.as_rtftables(g, split="by_value", max_rows=2)] == ["A", "A", "B"]

    gf = pd.DataFrame({"grp": pd.Categorical(["A", "A", "A", "B"]), "v": [1, 2, 3, 4]})
    for s in ("group_safe", "by_value"):
        pg = rr.as_rtftables(gf, split=s, max_rows=2, group_col="grp")
        assert len(pg) == 3, s
        assert all(isinstance(v, str) for p in pg for v in _col(p, 0)), s
        assert _col(pg[1], 0) == ["A (Cont.)", "A"], s


# R test-tm-gaps-g4.R: "FT-TB3017 [FR-TB130]: a split or group_by that is not
# listed is refused by match.arg()" (the choices of each message)
def test_tb3017_match_arg_lists_the_choices():
    import re

    d = pd.DataFrame({"grp": ["A", "B"], "v": [1, 2]})
    with pytest.raises(ValueError) as e:
        rr.as_rtftables(d, split="nonsense")
    assert re.search("should be one of .none., .rows., .group_safe., .group_force., .by_value.",
                     str(e.value))
    with pytest.raises(ValueError) as e:
        rr.as_rtftables(d, split="group_safe", max_rows=2, group_by="nonsense")
    assert re.search("should be one of .auto., .indent., .value., .filled.", str(e.value))


# ---- as_rtftables(): page_by, sort ------------------------------------------

# R test-tm-gaps-g4.R: "FT-TB3018 [FR-TB131]: page_by gathers a scattered value in
# the body's order; NULL is one page"
def test_tb3018_page_by_gathers_and_none_is_one_page():
    s = pd.DataFrame({"pg": ["P1", "P2", "P1"], "v": ["a", "b", "c"]})
    p = rr.as_rtftables(s, page_by="pg")
    assert [x.name for x in p] == ["P1", "P2"]
    assert _col(p[0], 1) == ["a", "c"]
    assert _col(p[1], 1) == ["b"]
    one = rr.as_rtftables(s)
    assert len(one) == 1
    assert one[0].name is None
    assert _col(one[0], 1) == ["a", "b", "c"]


# R test-tm-gaps-g4.R: "FT-TB3019 [FR-TB133]: page_by on a column the body lacks
# stops with the message"
def test_tb3019_page_by_unknown_column():
    s = pd.DataFrame({"pg": ["P1", "P2"], "v": ["a", "b"]})
    with pytest.raises(ValueError) as e:
        rr.as_rtftables(s, page_by="nope")
    assert "`page_by` column 'nope' not found in the table." in str(e.value)


def _gk():
    return pd.DataFrame({"g": ["x", "x", "y", "y", "z"], "k": [5, 3, 4, 1, 2]})


# R test-tm-gaps-g4.R: "FT-TB3020 [FR-TB134]: sort_by orders the rows before the
# pages are cut"
def test_tb3020_sort_before_the_cut():
    p = rr.as_rtftables(_gk(), sort_by="k", split="group_force", max_rows=2, group_col="g")
    assert len(p) == 3
    assert [float(v) for v in _col(p[0], 1)] == [1, 2]
    assert [float(v) for v in _col(p[1], 1)] == [3, 4]
    assert [float(v) for v in _col(p[2], 1)] == [5]
    assert _col(p[0], 0) == ["y", "z"]


# R test-tm-gaps-g4.R: "FT-TB3021 [FR-TB135]: sort_desc is ignored without sort_by;
# FALSE and NULL are ascending"
def test_tb3021_sort_desc_defaults():
    d = _gk()

    def k(**kw):
        return [float(v) for v in _col(rr.as_rtftables(d, **kw)[0], 1)]

    assert k(sort_desc=True) == [5, 3, 4, 1, 2]
    assert k(sort_by="k", sort_desc=False) == [1, 2, 3, 4, 5]
    assert k(sort_by="k", sort_desc=None) == [1, 2, 3, 4, 5]
    assert k(sort_by="k") == [1, 2, 3, 4, 5]
    assert k(sort_by="k", sort_desc=True) == [5, 4, 3, 2, 1]


# ---- as_rtftables(): blank rows ---------------------------------------------

# R test-tm-gaps-g4.R: "FT-TB3022 [FR-TB139]: blank_rows NULL gives none; integer
# positions and a list of forms are taken"
def test_tb3022_blank_rows_forms():
    df = pd.DataFrame({"a": ["p", "q", "r", "s", "t"]})
    assert not rr.as_rtftables(df)[0].blank_rows
    assert not rr.as_rtftables(df, blank_rows=None)[0].blank_rows
    # R c(2, 4): after rows 2 and 4 (1-based) = 1, 3 here; a table holds the
    # resolved positions as R does (k: after the k-th row, 0: before the first)
    assert rr.as_rtftables(df, blank_rows=[1, 3])[0].blank_rows == [2, 4]
    mixed = rr.as_rtftables(df, blank_rows=[1, rr.blank_rows_by_rule("a", "^s")])
    assert mixed[0].blank_rows == [2, 3]           # "^s" is row 4: a blank before it
    edges = rr.as_rtftables(df, blank_rows=[rr.BEFORE_FIRST, rr.AFTER_LAST])[0].blank_rows
    assert 0 in edges
    # None: the positions set_blank_rows() put on the input are honoured
    assert rr.as_rtftables(rr.set_blank_rows(df, [0, 2]))[0].blank_rows == [1, 3]


# R test-tm-gaps-g4.R: "FT-TB3023 [FR-TB140]: a blank_rows entry of no accepted
# form stops"
def test_tb3023_unrecognised_blank_rows_entry():
    df = pd.DataFrame({"a": ["p", "q"]})
    with pytest.raises(ValueError) as e:
        rr.as_rtftables(df, blank_rows=[True])
    assert "Unrecognised `blank_rows` entry: True" in str(e.value)
    with pytest.raises(ValueError) as e:
        rr.as_rtftables(df, blank_rows="nope")
    assert "Unrecognised `blank_rows` entry: nope" in str(e.value)


# ---- as_rtftables(): cell formats, na ---------------------------------------

def _cn():
    return pd.DataFrame({"l": ["a", "b"], "v": ["5 (10.0)", "10 (5.0)"]})


# R test-tm-gaps-g4.R: "FT-TB3024 [FR-TB143]: align_count_pct is ignored when
# cell_format is given" (the built-in name and the off state)
def test_tb3024_align_count_pct_ignored_under_cell_format():
    cn = _cn()

    def fmt(x):
        return [f"[{v}]" for v in x]

    both = rr.as_rtftables(cn, align_count_pct=True, cell_format=fmt)[0]
    assert _col(both, 1) == ["[5 (10.0)]", "[10 (5.0)]"]
    assert both.rows == rr.as_rtftables(cn, cell_format=fmt)[0].rows
    right = rr.as_rtftables(cn, cell_format="right_align")[0].rows
    assert rr.as_rtftables(cn, align_count_pct=True, cell_format="right_align")[0].rows == right
    assert _col(rr.as_rtftables(cn)[0], 1) == ["5 (10.0)", "10 (5.0)"]


# R test-tm-gaps-g4.R: "FT-TB3025 [FR-TB144]: align_count_pct of no accepted kind
# stops with the message"
def test_tb3025_align_count_pct_message():
    cn = pd.DataFrame({"l": ["a"], "v": ["5 (10.0)"]})
    with pytest.raises((ValueError, TypeError)) as e:
        rr.as_rtftables(cn, align_count_pct=3)
    assert ("`align_count_pct` must be TRUE / FALSE, the name of a built-in cell format, "
            "or a cell-format function." in str(e.value))


# R test-tm-gaps-g4.R: "FT-TB3026 [FR-TB145]: one formatter hits every data column
# but column 1; NULL leaves the body"
def test_tb3026_one_formatter_on_columns_after_the_first():
    c2 = pd.DataFrame({"l": ["a", "bb"], "x": ["5", "10"], "y": ["1 (2)", "33 (4)"]})
    nb = NBSP
    bare = rr.as_rtftables(c2, cell_format="count_paren_bare")[0]
    assert _col(bare, 0) == ["a", "bb"]                       # the label column is left alone
    assert _col(bare, 1) == [nb + "5", "10"]                  # a bare count is padded
    assert _col(bare, 2) == [nb + "1" + nb + "(2)", "33" + nb + "(4)"]
    plain = rr.as_rtftables(c2, cell_format="count_paren")[0]
    assert _col(plain, 1) == ["5", "10"]                      # not padded without bare
    assert _col(plain, 2) == _col(bare, 2)
    assert rr.as_rtftables(c2, cell_format="fmt_count_paren_bare")[0].rows == bare.rows
    assert _col(rr.as_rtftables(c2)[0], 1) == ["5", "10"]
    assert _col(rr.as_rtftables(c2)[0], 2) == ["1 (2)", "33 (4)"]
    assert _col(rr.as_rtftables(c2, cell_format=None)[0], 2) == ["1 (2)", "33 (4)"]


# R test-tm-gaps-g4.R: "FT-TB3027 [FR-TB147]: na prints in every column, with and
# without a formatter; '' leaves the cell empty"
def test_tb3027_na_in_every_column():
    n = pd.DataFrame({"l": ["a", None], "v": ["1 (2.0)", None], "w": [None, "22 (3.0)"]})
    plain = rr.as_rtftables(n, na="n/a")[0]
    assert _col(plain, 0) == ["a", "n/a"]
    assert _col(plain, 1) == ["1 (2.0)", "n/a"]
    assert _col(plain, 2) == ["n/a", "22 (3.0)"]
    aligned = rr.as_rtftables(n, na="n/a", align_count_pct=True)[0]
    assert _col(aligned, 0) == ["a", "n/a"]
    assert "n/a" in _col(aligned, 1)[1]
    assert "n/a" in _col(aligned, 2)[0]
    fmt = rr.as_rtftables(n, na="n/a", cell_format="right_align")[0]
    assert _col(fmt, 0) == ["a", "n/a"]
    assert "n/a" in _col(fmt, 1)[1]
    assert "n/a" in _col(fmt, 2)[0]
    empty = rr.as_rtftables(n, na="")[0]
    assert _col(empty, 0)[1] in (None, "")
    assert _col(empty, 1)[1] in (None, "")
    assert _col(empty, 2)[0] in (None, "")
    empty_fmt = rr.as_rtftables(n, na="", cell_format="right_align")[0]
    assert _col(empty_fmt, 1)[1] == ""
    assert _col(empty_fmt, 2)[0] == ""


# R test-tm-gaps-g4.R: "FT-TB3028 [FR-TB148]: na treats NaN as missing, prints Inf
# and -Inf, and leaves the strings 'NA' and 'NaN'"
def test_tb3028_na_nan_inf_and_strings():
    m = pd.DataFrame({"l": list("abcde"), "v": [float("nan"), float("-inf"), float("inf"),
                                                None, 2.0],
                      "s": ["NA", "NaN", "NA", "NaN", "x"]})
    from rtfreporter._escape import format_cell_text

    b = rr.as_rtftables(m, na="-")[0]
    # a cell prints as format_cell_text() writes it (R's data is character)
    assert [format_cell_text(v) for v in _col(b, 1)] == ["-", "-Inf", "Inf", "-", "2"]
    assert _col(b, 2) == ["NA", "NaN", "NA", "NaN", "x"]


# R test-tm-gaps-g4.R: "FT-TB3029 [FR-TB151]: first_rows with a custom split stops
# with the message"
def test_tb3029_first_rows_with_a_custom_split():
    with pytest.raises(ValueError) as e:
        rr.as_rtftables(_gk(), split=lambda df, **kw: [df], first_rows=2)
    assert ("`first_rows` paginates one table by rows or groups: not with `page_by` or a "
            "custom `split`." in str(e.value))


# ---- as_rtftables(): listing, stub, widths, forwarded settings ---------------

# R test-tm-gaps-g4.R: "FT-TB3030 [FR-TB155]: a listing spec joins, wraps and
# gutters the columns and gives the header" (the body, header, widths and
# alignment R asserts; the rendered page is test_listing_vs_r.py's)
def test_tb3030_listing_body_header_and_widths():
    tb = rr.as_rtftables(_adsl(), listing=_spec())[0]
    assert tb.column_names == ["USUBJID", ".sp1", "AEDECOD", ".sp2", "ARM"]
    # a blank row after each record (rows 3, 7 and 10); the cells wrapped to their widths
    assert _col(tb, 0) == ["01-701-1015", "", "", "01-701-1023", "", "", "",
                           "01-701-1028", "", ""]
    assert _col(tb, 2) == ["HYPERGLYCAEMIA/", "UPPER", "", "UPPER", "RESPIRATORY",
                           "TRACT INFECTION", "", "SKIN ULCER/", "LOWER", ""]
    assert _col(tb, 4) == ["Placebo", "", "", "Xanomeline",
                           "High Dose", "", "", "Xanomeline", "Low Dose", ""]
    assert _col(tb, 1) == [""] * 10
    assert _col(tb, 3) == [""] * 10
    assert _labels(tb) == [["Unique\nSubject ID", "", "Preferred Term/\nLocation", "",
                            "Treatment\nArm"]]          # wrapped to the width of 12
    assert tb.col_rel_width == [11, 1, 16, 1, 12]
    assert tb.col_spec[0].align == "left"


# R test-tm-gaps-g4.R: "FT-TB3031 [FR-TB157]: listing on a source it cannot apply
# to stops with each message" (the rlistings source is R-only)
def test_tb3031_listing_on_a_source_it_cannot_take():
    gt = _gt()
    for src, kind in ((42, "int"), ([1], "int"),
                      (gt.GT(pd.DataFrame({"a": [1]})), "GT")):
        with pytest.raises((ValueError, TypeError)) as e:
            rr.as_rtftables(src, listing=_spec())
        # R names the class: 'numeric', 'gt_tbl/list'
        assert f"`listing` applies to a data.frame or tibble source; got '{kind}'." in str(e.value)


# R test-tm-gaps-g4.R: "FT-TB3032 [FR-TB161]: drop_cols, sort_by and group_by refer
# to the reshaped body; a stubbed source gets no second stub" (the rtables part
# is R-only)
def test_tb3032_arguments_refer_to_the_reshaped_body():
    st = _soc()
    stub = rr.stub_spec(["soc", "pt"])
    r = rr.as_rtftables(st, stub=stub, drop_cols="x", sort_by="n", sort_desc=True)[0]
    assert r.column_names == ["soc / pt", "n"]
    assert _unindent(_col(r, 0)) == ["p3", "p2", "p1", "S1", "S2"]
    assert _col(r, 1) == ["3", "2", "1", None, None]
    # by position: 2 is "x" and 1 is "n" in the reshaped body (not in the input)
    r2 = rr.as_rtftables(st, stub=stub, drop_cols=2, sort_by=1, sort_desc=True)[0]
    assert r2.rows == r.rows

    p = rr.as_rtftables(st, stub=stub, split="group_safe", max_rows=3, group_by="indent")
    assert len(p) == 2
    assert _unindent(_col(p[0], 0)) == ["S1", "p1", "p2"]
    assert _unindent(_col(p[1], 0)) == ["S2", "p3"]


def _wide():
    return pd.DataFrame({"lab": ["a", "bbbbbbbbbbbbbbbbbb"],
                         "A very long header label here": ["1", "2"], "z": ["1", "2"]})


# R test-tm-gaps-g4.R: "FT-TB3033 [FR-TB163]: auto_width sizes each column to its
# widest content and does not change the table width"
def test_tb3033_auto_width_sizes_columns_only():
    df = _wide()
    on = rr.as_rtftables(df, auto_width=True)[0]
    off = rr.as_rtftables(df, auto_width=False)[0]
    w = on.column_widths_twips
    assert len(w) == 3
    assert w[1] > w[0]          # the 29-letter header label beats the 18-letter cell
    assert w[0] > w[2]          # the 18-letter cell beats the 1-letter column
    assert off.column_widths_twips is None
    assert rr.as_rtftables(df)[0].rows == off.rows
    assert rr.as_rtftables(df)[0].column_widths_twips == off.column_widths_twips
    assert on.table_width_twips == off.table_width_twips   # it divides the columns only
    both = rr.as_rtftables(df, auto_width=True, table_width_twips=6000)[0]
    assert both.table_width_twips == 6000
    assert sum(both.column_widths_twips) == 6000
    assert both.column_widths_twips[1] > both.column_widths_twips[0]


# R test-tm-gaps-g4.R: "FT-TB3034 [FR-TB164]: table_width_twips is NULL by default
# and holds with and without auto_width"
def test_tb3034_table_width_default_and_held():
    df = pd.DataFrame({"lab": ["a", "b"], "x": ["1", "2"]})
    assert rr.as_rtftables(df)[0].table_width_twips is None
    on = rr.as_rtftables(df, auto_width=True, table_width_twips=6000)[0]
    off = rr.as_rtftables(df, auto_width=False, table_width_twips=6000)[0]
    assert on.table_width_twips == 6000
    assert off.table_width_twips == 6000
    assert sum(on.column_widths_twips) == 6000


# R test-tm-gaps-g4.R: "FT-TB3035 [FR-TB166]: forwarded arguments reach every page;
# explicit wins; col_header is resolved after the stub"
def test_tb3035_forwarded_arguments():
    gt = _gt()
    x1 = pd.DataFrame({"a": ["1", "2"], "b": ["3", "4"]})
    x2 = pd.DataFrame({"a": ["5"], "b": ["6"]})
    p = rr.as_rtftables({"a": x1, "b": x2}, col_rel_width=[2, 1])
    assert [x.name for x in p] == ["a", "b"]
    assert p[0].col_rel_width == [2, 1]
    assert p[1].col_rel_width == [2, 1]

    g = gt.GT(_ab()).cols_label(a="GA", b="GB").cols_width({"a": "100px", "b": "300px"})
    assert _labels(rr.as_rtftables(g)[0]) == [["GA", "GB"]]
    r = rr.as_rtftables(g, col_header=["U", "V"], col_rel_width=[1, 1])[0]
    assert _labels(r) == [["U", "V"]]
    assert r.col_rel_width == [1, 1]

    st = _soc().drop(columns="x")
    s = rr.as_rtftables(st, stub=rr.stub_spec(["soc", "pt"]), col_header=["Term", "N"])[0]
    assert _labels(s) == [["Term", "N"]]                  # two printed columns
    with pytest.raises(ValueError) as e:
        rr.as_rtftables(st, stub=rr.stub_spec(["soc", "pt"]), col_header=["a", "b", "c"])
    assert "the label row has 3 labels but the table has 2 printed columns" in str(e.value)


# R test-tm-gaps-g4.R: "FT-TB3036 [FR-TB167]: cell_styles of the caller, one per
# row, follow their rows through the stub and the split"
def test_tb3036_cell_styles_follow_their_rows():
    def bold_row(k):
        return [{"bold": i == k} for i in range(3)]

    def bold(pg):
        return [bool((s or {}).get("bold")) if isinstance(s, dict) else bool(getattr(s, "bold", False))
                for s in pg.cell_styles]

    d = pd.DataFrame({"a": ["a", "b", "c"], "b": [1, 2, 3]})
    p = rr.as_rtftables(d, cell_styles=bold_row(0), split="group_force", max_rows=2, group_col=0)
    assert len(p) == 2
    assert bold(p[0]) == [True, False]
    assert len(p[1].cell_styles) == 1
    assert bold(p[1]) == [False]

    st = _soc().drop(columns="x")
    q = rr.as_rtftables(st, cell_styles=bold_row(2), stub=rr.stub_spec(["soc", "pt"]),
                        split="group_force", max_rows=2, group_col=0)
    assert len(q) == 3
    # pages: [S1, p1], [S1 (Cont.), p2], [S2, p3]; the style of row 2 (p3) is on the last row
    assert [len(pg.cell_styles) for pg in q] == [2, 2, 2]
    assert bold(q[0]) == [False, False]
    assert bold(q[1]) == [False, False]
    assert bold(q[2]) == [False, True]
    assert _unindent(_col(q[2], 0)) == ["S2", "p3"]


# ---- rtf_tables() -------------------------------------------------------------

def _df(n, prefix="Item"):
    return pd.DataFrame({"Item": [f"{prefix} {i:02d}" for i in range(1, n + 1)],
                         "A": list(range(1, n + 1))})


def _rtf(doc):
    return doc.generate_rtfreport().replace("\r\n", "\n")


BS = "\\"


# R test-tm-gaps-g4.R: "FT-TB3037 [FR-TB170]: rtf_tables() takes a plan,
# as_rtftables() pages, a gt, a gtsummary table, a plot and a list" (the
# table_plan and gtsummary parts are out of scope / R-only)
def test_tb3037_rtf_tables_takes_pages_a_gt_a_plot_and_a_list(tmp_path):
    gt = _gt()
    plt = pytest.importorskip("matplotlib.pyplot")
    from rtfreporter.figure import Figure  # R class rtfplot

    pg = rr.as_rtftables(_df(4), split="rows", split_rows=2)      # R split_rows = 3
    d2 = rr.rtf_tables(rr.rtf_document(), pg)
    assert len(d2._pages) == 2
    assert _col(d2._pages[1]["content"], 0) == ["Item 03", "Item 04"]

    g = gt.GT(pd.DataFrame({"a": ["x", "y"], "b": ["1", "2"]}))
    d3 = rr.rtf_tables(rr.rtf_document(), g)
    assert isinstance(d3._pages[0]["content"], rr.RtfTable)
    assert _col(d3._pages[0]["content"], 0) == ["x", "y"]

    png = tmp_path / "p.png"
    fig = plt.figure(figsize=(2, 1.5), dpi=100)
    plt.plot([1])
    fig.savefig(png)
    plt.close(fig)
    d5 = rr.rtf_tables(rr.rtf_document(), rr.rtfplot(str(png)))
    assert len(d5._pages) == 1
    assert isinstance(d5._pages[0]["content"], Figure)

    d6 = rr.rtf_tables(rr.rtf_document(), [g, pd.DataFrame({"c": ["z"]}), rr.rtfplot(str(png))])
    assert [type(b["content"]) for b in d6._pages] == [rr.RtfTable, rr.RtfTable, Figure]
    assert _col(d6._pages[1]["content"], 0) == ["z"]


# R test-tm-gaps-g4.R: "FT-TB3038 [FR-TB172]: titles: one block per table, NULL
# none, styled rows, blank rows, centred and bold by default"
def test_tb3038_titles_per_table_and_styled_rows():
    d = _df(2)
    two = rr.rtf_tables(rr.rtf_document(), [d, d], titles=[["A"], ["B"]])
    assert two._pages[0]["title"] == ["A"]
    assert two._pages[1]["title"] == ["B"]
    one = rr.rtf_tables(rr.rtf_document(), [d, d], titles=[["Same"]])
    assert one._pages[1]["title"] == ["Same"]
    none = rr.rtf_tables(rr.rtf_document(), [d], titles=None)
    assert none._pages[0]["title"] is None

    doc = rr.rtf_tables(rr.rtf_document(), [d], titles=[[
        "", {"text": "x", "align": "left", "italic": True}, "Plain"]])
    txt = _rtf(doc)
    # the blank row, the styled row (left, italic, still bold), the plain row (centred, bold)
    assert f"{BS}pard{BS}qc{BS}li0{BS}ri0{BS}par" in txt
    assert f"{BS}pard{BS}ql{BS}li0{BS}ri0 {BS}b {BS}i x{BS}i0 {BS}b0 {BS}par" in txt
    assert f"{BS}pard{BS}qc{BS}li0{BS}ri0 {BS}b Plain{BS}b0 {BS}par" in txt


# R test-tm-gaps-g4.R: "FT-TB3039 [FR-TB173]: footnotes: one block per table, NULL
# none, left-aligned and no rule by default"
def test_tb3039_footnotes_per_table_left_no_rule():
    d = _df(2)
    two = rr.rtf_tables(rr.rtf_document(), [d, d], footnotes=[["F1"], ["F2"]])
    assert two._pages[0]["footnote"] == ["F1"]
    assert two._pages[1]["footnote"] == ["F2"]
    none = rr.rtf_tables(rr.rtf_document(), [d], footnotes=None)
    assert none._pages[0]["footnote"] is None

    txt = _rtf(two)

    def row(w):
        return (f"{BS}trowd{BS}trrh230{BS}cellx13680{BS}ql{BS}li0{BS}ri0 {w}"
                f"{BS}cell{BS}row")

    assert row("F1") in txt          # left-aligned, no border control words
    assert row("F2") in txt


# R test-tm-gaps-g4.R: "FT-TB3040 [FR-TB175]: titles and footnotes of the wrong
# length stop with the full message"
def test_tb3040_titles_footnotes_length_messages():
    d = pd.DataFrame({"A": [1]})
    for arg in ("footnotes", "titles"):
        with pytest.raises(ValueError) as e:
            rr.rtf_tables(rr.rtf_document(), [d], **{arg: [["a"], ["b"]]})
        assert (f"`{arg}` has 2 blocks but there is 1 page: give one block per page, or one "
                "block (a list of length 1) for every page." in str(e.value))
    with pytest.raises((ValueError, TypeError)) as e:
        rr.rtf_tables(rr.rtf_document(), [d], titles=1)
    assert "`titles` must be a list (or None)." in str(e.value)


# R test-tm-gaps-g4.R: "FT-TB3041 [FR-TB176]: page-number tokens in a title and a
# footnote reach the file"
def test_tb3041_page_tokens_in_titles_and_footnotes():
    d = _df(2)
    txt = _rtf(rr.rtf_tables(
        rr.rtf_document(), [d, d],
        titles=[["T {PAGE}/{TOTAL_PAGES} {AUTO_TOTAL_PAGES}"]],
        footnotes=[["G {PAGE} of {TOTAL_PAGES}"]]))
    field = "{" + BS + "field{" + BS + "*" + BS + "fldinst NUMPAGES}{" + BS + "fldrslt "
    # {PAGE} and {TOTAL_PAGES} are filled with the page's number and the count
    for s in ("T 1/2 ", "T 2/2 ", "G 1 of 2", "G 2 of 2"):
        assert s in txt
    # {AUTO_TOTAL_PAGES} is a NUMPAGES field the viewer computes
    assert txt.count(field) >= 2
    assert "{TOTAL_PAGES}" not in txt
    assert "{PAGE}" not in txt

    # {AUTO_PAGE} is the page-number control word the viewer fills
    auto = _rtf(rr.rtf_tables(rr.rtf_document(), [d], titles=[["A {AUTO_PAGE}"]],
                              footnotes=[["B {AUTO_PAGE}"]]))
    assert auto.count(BS + "chpgn") == 2
    assert "{AUTO_PAGE}" not in auto

    # a table paginated on a column fills {<column name>} with its page's value
    s = pd.DataFrame({"PARAM": ["ALT", "ALT", "AST"], "v": ["1", "2", "3"]})
    pg = rr.as_rtftables(s, page_by="PARAM")
    col = _rtf(rr.rtf_tables(rr.rtf_document(), pg, titles=[["Param {PARAM}"]],
                             footnotes=[["Shown {PARAM}"]]))
    for w in ("Param ALT", "Param AST", "Shown ALT", "Shown AST"):
        assert col.count(w) == 1
    assert "{PARAM}" not in col


def _base():
    return rr.rtf_section(rr.rtf_document(), header=rr.rtf_header(rows=[{"l": "Study"}]))


def _named(*names):
    out = []
    for i, n in enumerate(names, start=1):
        t = rr.rtftable(pd.DataFrame({"a": [str(i)]}))
        t.name = n
        out.append(t)
    return out


def _heads(sec):
    return [r["l"] for r in sec["header"].rows]


# R test-tm-gaps-g4.R: "FT-TB3042 [FR-TB177]: auto_section opens a section where
# the name changes and appends the heading to the common header" (R's NULL
# default reads a table_plan's rtf_heading_at, out of scope; FALSE is the default
# here)
def test_tb3042_auto_section_where_the_name_changes():
    base = _base()
    r = rr.rtf_tables(base, _named("A", "A", "B"), auto_section=True)._report()
    assert len(r.sections) == 2
    assert r.sections[0]["from_page"] == 1
    assert r.sections[1]["from_page"] == 3
    assert _heads(r.sections[0]) == ["Study", "A"]
    assert _heads(r.sections[1]) == ["Study", "B"]

    # an empty name continues the open section
    r2 = rr.rtf_tables(base, _named("A", None, "B"), auto_section=True)._report()
    assert len(r2.sections) == 2
    assert r2.sections[1]["from_page"] == 3

    # the default, and False: no section of its own
    assert len(rr.rtf_tables(base, _named("A", "A", "B"))._report().sections) == 1
    assert len(rr.rtf_tables(base, _named("A", "A", "B"),
                             auto_section=False)._report().sections) == 1


# R test-tm-gaps-g4.R: "FT-TB3043 [FR-TB178]: section_label_align sets the
# alignment of the section label row" (the default and the "Study" row)
def test_tb3043_section_label_align_default_and_common_row():
    base = _base()

    def label_row(w, q):
        return f"{BS}cellx13680{BS}q{q}{BS}li0{BS}ri0 {w}{BS}cell{BS}row"

    for arg, al in (("left", "l"), ("center", "c"), ("right", "r")):
        txt = _rtf(rr.rtf_tables(base, _named("A", "B"), auto_section=True,
                                 section_label_align=arg))
        assert label_row("A", al) in txt, arg
        assert label_row("B", al) in txt, arg
        assert label_row("Study", "l") in txt, arg       # the common row stays left
    dflt = _rtf(rr.rtf_tables(base, _named("A", "B"), auto_section=True))
    assert label_row("A", "l") in dflt

"""Port of R tests/testthat/test-paginate-cols.R: paginate_cols(), the
column-wise split.  Only what tests/test_paginate_cols_vs_r.py does not cover;
R's expected values, with positions 0-based (R's ``at = 4`` is ``at=3``).

Not ported: R's ``"one...3"`` list names (a Python list has no names; each
page carries its heading on ``.name``)."""

import warnings

import pytest

import rtfreporter as rr
from rtfreporter.render import compute_cellx, render_rtftable

W = 13680


def _df():
    return {
        "Parameter": ["Age (years)", "  Mean", "  SD", "Weight (kg)", "  Mean", "  SD"],
        "A_n": ["", "86", "86", "", "86", "86"],
        "A_mean": ["", "45.2", "12.3", "", "78.4", "9.1"],
        "B_n": ["", "84", "84", "", "84", "84"],
        "B_mean": ["", "44.8", "11.9", "", "80.5", "10.2"],
        "C_n": ["", "85", "85", "", "85", "85"],
        "C_mean": ["", "46.1", "13.0", "", "79.2", "8.8"],
    }


def _rows(d, i, j):
    return {k: v[i:j] for k, v in d.items()}


def _hdr():
    return [[rr.col_cell((1, 2), "Placebo"), rr.col_cell((3, 4), "Active 10mg"),
             rr.col_cell((5, 6), "Active 20mg")],
            ["Parameter", "n", "Mean", "n", "Mean", "n", "Mean"]]


def _w(p):
    cx = compute_cellx(p.ncols, W, p)
    return [b - a for a, b in zip([0] + cx[:-1], cx, strict=True)]


def _tot(p):
    return compute_cellx(p.ncols, W, p)[-1]


def _span_labels(p):
    return [s.label for s in p.col_header[0].spans]


def _named_spans(p):
    return [s for s in p.col_header[0].spans if s.label]


# -- blocks and carry columns ---------------------------------------------------

# R: "`at` cuts before the named columns"
def test_at_cuts_before_the_columns():
    pages = rr.paginate_cols(rr.rtftable(_df()), at=[3, 5])
    assert [p.column_names for p in pages] == [
        ["Parameter", "A_n", "A_mean"], ["Parameter", "B_n", "B_mean"],
        ["Parameter", "C_n", "C_mean"]]


# R: "`at` accepts column names"
def test_at_accepts_column_names():
    pages = rr.paginate_cols(rr.rtftable(_df()), at=["B_n", "C_n"])
    assert len(pages) == 3
    assert pages[1].column_names == ["Parameter", "B_n", "B_mean"]


# R: "`cut_by` gives the blocks explicitly"
def test_cut_by_gives_the_blocks():
    pages = rr.paginate_cols(rr.rtftable(_df()), cut_by=[[1, 2], [5, 6]])
    assert [p.column_names for p in pages] == [
        ["Parameter", "A_n", "A_mean"], ["Parameter", "C_n", "C_mean"]]


# R: "the carry columns default to row_title and are never duplicated"
def test_carry_columns_default_to_row_title():
    pages = rr.paginate_cols(rr.rtftable(_df(), row_title=0), at=3, fit=False)
    assert pages[0].column_names == ["Parameter", "A_n", "A_mean"]
    assert pages[0].column_names.count("Parameter") == 1
    assert pages[0].row_title == [0]


# R: "`keep` overrides the row-heading columns"
def test_keep_overrides_the_row_headings():
    pages = rr.paginate_cols(rr.rtftable(_df()), at=3, keep=["Parameter", "A_n"], fit=False)
    assert pages[0].column_names == ["Parameter", "A_n", "A_mean"]
    assert pages[1].column_names == ["Parameter", "A_n", "B_n", "B_mean", "C_n", "C_mean"]


# R: "keep = integer(0) repeats nothing"
def test_keep_empty_repeats_nothing():
    pages = rr.paginate_cols(rr.rtftable(_df()), at=3, keep=[], fit=False)
    assert pages[0].column_names == ["Parameter", "A_n", "A_mean"]
    assert pages[1].column_names == ["B_n", "B_mean", "C_n", "C_mean"]


# R: "paginate_cols() validates its arguments"
def test_arguments_are_validated():
    t = rr.rtftable(_df())
    # R: "index 99 out of range (1..7)"; positions 0-based (docs/r-differences.md)
    with pytest.raises(ValueError, match=r"^`paginate_cols\(at\)` index 98 out of range "
                                         r"\(0\.\.6\)\.$"):
        rr.paginate_cols(t, at=98)
    with pytest.raises(ValueError, match="list of column blocks"):
        rr.paginate_cols(t, cut_by=[1, 2])


# R: "splitting a table that is all kept columns errors"
def test_all_kept_columns_is_an_error():
    with pytest.raises(ValueError, match="kept"):
        rr.paginate_cols(rr.rtftable(_df()), at=3, keep=list(range(7)))


# -- column widths ------------------------------------------------------------

# R: "col_rel_width keeps each column exactly as wide as in the full table"
def test_col_rel_width_keeps_each_width():
    t = rr.rtftable(_df(), col_rel_width=[3, 2, 2, 2, 2, 2, 2])
    full = _w(t)
    pages = rr.paginate_cols(t, at=[3, 5], fit=False)
    assert _w(pages[0]) == [full[i] for i in (0, 1, 2)]
    assert _w(pages[1]) == [full[i] for i in (0, 3, 4)]
    assert _w(pages[2]) == [full[i] for i in (0, 5, 6)]


# R: "column_widths_twips are carried through verbatim"
def test_column_widths_twips_carried_verbatim():
    aw = [3000, 1800, 1800, 1800, 1800, 1740, 1740]
    pages = rr.paginate_cols(rr.rtftable(_df(), column_widths_twips=aw), at=[3, 5])
    assert _w(pages[0]) == [aw[i] for i in (0, 1, 2)]
    assert _w(pages[2]) == [aw[i] for i in (0, 5, 6)]
    assert pages[0].table_width_pct_of_writable is None


# R: "equal distribution keeps column widths within rounding drift"
def test_equal_distribution_within_rounding_drift():
    t = rr.rtftable(_df())
    full = _w(t)
    pages = rr.paginate_cols(t, at=[3, 5], fit=False)
    assert all(abs(a - full[i]) <= 2 for a, i in zip(_w(pages[0]), (0, 1, 2), strict=True))
    assert all(abs(a - full[i]) <= 2 for a, i in zip(_w(pages[1]), (0, 3, 4), strict=True))


# R: "the width scale composes with an explicit table width"
def test_width_scale_composes_with_a_table_width():
    t = rr.rtftable(_df(), col_rel_width=[1] * 7, table_width_pct_of_writable=0.5)
    pages = rr.paginate_cols(t, at=3, fit=False)
    assert pages[0].table_width_pct_of_writable == pytest.approx(0.5 * 3 / 7)


# R: "an absolute table_width_twips is scaled rather than a pct added"
def test_table_width_twips_is_scaled():
    t = rr.rtftable(_df(), col_rel_width=[1] * 7, table_width_twips=7000)
    pages = rr.paginate_cols(t, at=3, fit=False)
    assert pages[0].table_width_twips == round(7000 * 3 / 7)
    assert pages[0].table_width_pct_of_writable is None


# -- headers ------------------------------------------------------------------

# R: "spanning cells are clipped to each page's columns"
def test_spanning_cells_are_clipped():
    pages = rr.paginate_cols(rr.rtftable(_df(), col_header=_hdr()), at=[3, 5])
    assert [_span_labels(p) for p in pages] == [
        ["", "Placebo"], ["", "Active 10mg"], ["", "Active 20mg"]]


# R: "leaf header labels follow the kept columns"
def test_leaf_labels_follow_the_kept_columns():
    pages = rr.paginate_cols(rr.rtftable(_df(), col_header=_hdr()), at=[3, 5])
    assert pages[0].col_header[1].labels == ["Parameter", "n", "Mean"]


# R: "a cut inside a spanning group repeats the label by default"
def test_a_cut_inside_a_span_repeats_the_label():
    pages = rr.paginate_cols(rr.rtftable(_df(), col_header=_hdr()), at=2, fit=False)
    assert "Placebo" in _span_labels(pages[0])
    assert "Placebo" in _span_labels(pages[1])


# R: "allow_span_break = FALSE rejects a cut inside a spanning cell"
def test_allow_span_break_false():
    t = rr.rtftable(_df(), col_header=_hdr())
    with pytest.raises(ValueError, match="Placebo"):
        rr.paginate_cols(t, at=2, allow_span_break=False)
    assert len(rr.paginate_cols(t, at=[3, 5], allow_span_break=False)) == 3


# R: "a standalone spanning row is clipped too"
def test_a_standalone_spanning_row_is_clipped():
    t = rr.rtftable(_df(), col_header=[[rr.col_cell((1, 2), "P"), rr.col_cell((3, 4), "A")],
                                       list(_df())])
    pages = rr.paginate_cols(t, at=3, fit=False)
    assert [s.label for s in _named_spans(pages[0])] == ["P"]
    assert _named_spans(pages[1])[0].label == "A"


# -- other per-column state ---------------------------------------------------

# R: "col_spec follows the kept columns"
def test_col_spec_follows_the_kept_columns():
    t = rr.style_cols(rr.rtftable(_df()), cols="C_mean", bold=True)
    pages = rr.paginate_cols(t, at=[3, 5])
    assert pages[0].col_spec[2].bold is not True
    assert pages[2].col_spec[2].bold is True
    assert len(pages[0].col_spec) == 3


# R: "cell_styles follow the kept columns"
def test_cell_styles_follow_the_kept_columns():
    t = rr.style_body(rr.rtftable(_df()), rows=1, cols="C_mean", bold=True)
    pages = rr.paginate_cols(t, at=[3, 5])
    assert pages[2].cell_styles[1]["bold"][2] is True
    assert len(pages[0].cell_styles[1]["bold"]) == 3


# R: "row_title is remapped onto the kept columns"
def test_row_title_is_remapped():
    t = rr.rtftable(_df(), row_title=[0, 1])
    pages = rr.paginate_cols(t, at=3, keep=[0, 1], fit=False)
    assert pages[0].row_title == [0, 1]


# R: "blank rows survive the column subset"
def test_blank_rows_survive():
    t = rr.rtftable(_df(), blank_rows=2)  # R blank_rows = 3: after data row 3
    pages = rr.paginate_cols(t, at=3, fit=False)
    assert pages[0].blank_rows == t.blank_rows
    assert pages[1].blank_rows == t.blank_rows


# -- page lists: ordering and names -------------------------------------------

def _bands():
    d = _df()
    return [rr.rtftable(_rows(d, 0, 3)), rr.rtftable(_rows(d, 3, 6))]


# R: "across = the column block advances first"
def test_across_advances_the_column_block_first():
    pages = rr.paginate_cols(_bands(), at=[3, 5])
    assert len(pages) == 6
    assert [p.column_names[1] for p in pages] == ["A_n", "A_n", "B_n", "B_n", "C_n", "C_n"]
    assert [p.rows[0][0] for p in pages] == ["Age (years)", "Weight (kg)"] * 3


# R: "down = the row page advances first, its blocks following it"
def test_down_advances_the_row_page_first():
    pages = rr.paginate_cols(_bands(), at=[3, 5], order="down")
    assert [p.column_names[1] for p in pages] == ["A_n", "B_n", "C_n"] * 2
    assert [p.rows[0][0] for p in pages] == ["Age (years)"] * 3 + ["Weight (kg)"] * 3


# R: "order only reorders: the same pages come back either way"
def test_order_only_reorders():
    a = rr.paginate_cols(_bands(), at=[3, 5])
    b = rr.paginate_cols(_bands(), at=[3, 5], order="down")
    assert a == [b[i] for i in (0, 3, 1, 4, 2, 5)]


# R: "order is a no-op on a single row page"
def test_order_is_a_no_op_on_one_row_page():
    t = rr.rtftable(_df())
    assert rr.paginate_cols(t, at=[3, 5], order="down") == rr.paginate_cols(t, at=[3, 5])


def _named(n1, n2):
    a, b = _bands()
    a.name, b.name = n1, n2
    return [a, b]


# R: "a name follows its row page whatever the order"
def test_a_name_follows_its_row_page():
    down = rr.paginate_cols(_named("g1", "g2"), at=3, fit=False, order="down")
    assert [p.name for p in down] == ["g1", "g1", "g2", "g2"]
    across = rr.paginate_cols(_named("g1", "g2"), at=3, fit=False)
    assert [p.name for p in across] == ["g1", "g2", "g1", "g2"]


# R: "`order` is validated"
def test_order_is_validated():
    with pytest.raises(ValueError, match="is not an axis"):
        rr.paginate_cols(rr.rtftable(_df()), at=3, order="sideways")
    with pytest.raises(ValueError, match="may appear once"):
        rr.paginate_cols(rr.rtftable(_df()), at=3, order=["cols", "cols"])


# R: "page names are carried through, kept addressable" (the heading part)
def test_page_names_are_carried_through():
    out = rr.paginate_cols(_named("one", "one"), at=3, fit=False)
    assert [p.name for p in out] == ["one"] * 4


# R: "an unnamed page list stays unnamed"
def test_an_unnamed_page_list_stays_unnamed():
    out = rr.paginate_cols([rr.rtftable(_df())], at=3, fit=False)
    assert all(p.name is None for p in out)


# R: "paginate_cols() rejects a list that is not pages"
def test_a_list_that_is_not_pages_is_rejected():
    with pytest.raises(TypeError, match="paginate_cols"):
        rr.paginate_cols([1, 2], at=1)


# R: "paginate_cols() rejects pages with differing columns"
def test_pages_with_differing_columns_are_rejected():
    d = _df()
    with pytest.raises(ValueError, match="same columns"):
        rr.paginate_cols([rr.rtftable(d), rr.rtftable({k: d[k] for k in list(d)[:4]})], at=3)


# R: "an empty list returns an empty list"
def test_an_empty_list_returns_an_empty_list():
    assert rr.paginate_cols([], at=1) == []


# -- it renders ---------------------------------------------------------------

# R: "column pages render, each keeping the full table's right edge"
def test_column_pages_render_with_the_right_edge():
    t = rr.rtftable(_df(), col_header=_hdr(), border="tfl",
                    column_widths_twips=[3000, 1800, 1800, 1800, 1800, 1800, 1800])
    for p in rr.paginate_cols(t, at=[3, 5]):
        out = render_rtftable(p, W)
        assert out
        rows = [ln for ln in out if "\\cellx" in ln]
        assert rows and all("\\cellx6600" in ln for ln in rows)


# R: "a table that is not paginated is untouched"
def test_a_table_not_paginated_is_untouched():
    t = rr.rtftable(_df(), col_header=_hdr(), border="tfl")
    pages = rr.paginate_cols(t, cut_by=[list(range(1, 7))])
    assert render_rtftable(pages[0], W) == render_rtftable(t, W)


# -- fit = True / False (#289) --------------------------------------------------

def _rel_tbl(nvis=8):
    d = {"Parameter": ["n", "Mean"], **{f"D{i}": ["86", "45.2"] for i in range(1, nvis + 1)}}
    return rr.rtftable(d, col_rel_width=[3] + [1] * nvis, border="tfl")


# R: "width = 'fill' is the default and fills the sheet"
def test_fill_is_the_default_and_fills_the_sheet():
    pages = rr.paginate_cols(_rel_tbl(), at=5)
    assert [_tot(p) for p in pages] == [W, W]


# R: "the ratio unit is fixed by page 1 and reused"
def test_the_ratio_unit_is_fixed_by_page_1():
    pages = rr.paginate_cols(_rel_tbl(), at=5)
    assert _w(pages[0]) == _w(pages[1])
    w1 = _w(pages[0])
    assert round(w1[0] / w1[1]) == 3


# R: "a shorter final block gives a shorter page, same unit"
def test_a_shorter_final_block_gives_a_shorter_page():
    pages = rr.paginate_cols(_rel_tbl(9), at=6)
    assert _tot(pages[0]) == W
    assert _tot(pages[1]) < W
    assert _w(pages[0])[1] == _w(pages[1])[1]


# R: "four even blocks each fill the sheet"
def test_four_even_blocks_each_fill_the_sheet():
    pages = rr.paginate_cols(_rel_tbl(), at=[3, 5, 7])
    assert len(pages) == 4
    assert all(_tot(p) == W for p in pages)


# R: "width = 'keep' preserves the pre-split widths"
def test_keep_preserves_the_pre_split_widths():
    full = _rel_tbl()
    wf = _w(full)
    pages = rr.paginate_cols(full, at=5, fit=False)
    assert all(abs(a - b) <= 2 for a, b in zip(_w(pages[0]), wf[:5], strict=True))
    assert _tot(pages[0]) < W


# R: "a block wider than block 1 warns under 'fill'"
def test_a_wider_block_warns_under_fill():
    with pytest.warns(UserWarning, match="wider than the sheet"):
        rr.paginate_cols(_rel_tbl(), at=4)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        rr.paginate_cols(_rel_tbl(), at=5)
        rr.paginate_cols(_rel_tbl(), at=4, fit=False)


# R: "equal distribution follows the same rule"
def test_equal_distribution_follows_the_same_rule():
    d = {"Parameter": ["n", "Mean"], **{f"D{i}": ["86", "45.2"] for i in range(1, 9)}}
    pages = rr.paginate_cols(rr.rtftable(d, border="tfl"), at=5)
    assert _tot(pages[0]) == W
    assert _w(pages[0]) == _w(pages[1])


# R: "absolute widths ignore `fit` entirely"
def test_absolute_widths_ignore_fit():
    d = {"Parameter": ["n", "Mean"], **{f"D{i}": ["86", "45.2"] for i in range(1, 5)}}
    aw = [2000, 900, 900, 900, 900]
    t = rr.rtftable(d, column_widths_twips=aw, border="tfl")
    a = rr.paginate_cols(t, at=3, fit=True)
    b = rr.paginate_cols(t, at=3, fit=False)
    assert _w(a[0]) == aw[:3]
    assert _w(a[0]) == _w(b[0])
    assert a[0].table_width_pct_of_writable is None


# R: "`fit` is validated"
def test_fit_is_validated():
    with pytest.raises(ValueError, match=r"paginate_cols\(fit = \)"):
        rr.paginate_cols(_rel_tbl(), at=5, fit="nope")


# -- cut_by: blocks from the column names (#435) -----------------------------------

def _wide():
    d = {"Parameter": ["n", "Mean (SD)"]}
    for a in ("Placebo", "HOGE-001"):
        for v in ("Day 1", "Day 2", "Day 8"):
            d[f"{a}____{v}"] = ["1", "1"]
    return d


# R: "cut_by = a separator cuts on the part before it"
def test_cut_by_a_separator():
    pg = rr.paginate_cols(rr.rtftable(_wide()), cut_by="____", keep=0, fit=False)
    assert [p.column_names for p in pg] == [
        ["Parameter"] + [f"Placebo____Day {d}" for d in (1, 2, 8)],
        ["Parameter"] + [f"HOGE-001____Day {d}" for d in (1, 2, 8)]]


# R: "cut_by = a key vector cuts on a grouping that is not in the names"
def test_cut_by_a_key_per_column():
    pg = rr.paginate_cols(rr.rtftable(_wide()), cut_by=[None] + ["A"] * 3 + ["B"] * 3,
                          keep=0, fit=False)
    assert [p.ncols for p in pg] == [4, 4]


# R: "at / cut_by are mutually exclusive"
def test_at_and_cut_by_are_exclusive():
    with pytest.raises(ValueError, match="Give one of `at` or `cut_by`, not both."):
        rr.paginate_cols(rr.rtftable(_wide()), at=2, cut_by="____")


# -- col_header: written once, for the whole table --------------------------------

# R: "col_header = \"names\" builds the two-level header per page"
def test_col_header_names_builds_two_levels():
    pg = rr.paginate_cols(rr.rtftable(_wide()), cut_by="____", keep=0,
                          col_header="names", fit=False)
    h1 = pg[0].col_header
    assert h1[1].labels == ["Parameter", "Day 1", "Day 2", "Day 8"]
    span = [s for s in h1[0].spans if s.label]
    assert len(span) == 1
    assert span[0].label == "Placebo"
    assert (span[0].start, span[0].end) == (1, 3)
    assert _named_spans(pg[1])[0].label == "HOGE-001"


# R: "col_header = \"names\" needs a separator `cut_by`"
def test_col_header_names_needs_a_separator():
    with pytest.raises(ValueError, match="needs `cut_by`"):
        rr.paginate_cols(rr.rtftable(_wide()), at=4, col_header="names")


# R: "a full-table col_header is sliced to each page"
def test_a_full_table_col_header_is_sliced():
    hdr = ["Label"] + [f"Visit {i}" for i in range(1, 7)]
    pg = rr.paginate_cols(rr.rtftable(_wide()), at=4, keep=0, col_header=hdr, fit=False)
    assert pg[0].col_header[-1].labels == ["Label", "Visit 1", "Visit 2", "Visit 3"]
    assert pg[1].col_header[-1].labels == ["Label", "Visit 4", "Visit 5", "Visit 6"]


# R: "a col_header of the wrong width is refused"
def test_a_col_header_of_the_wrong_width_is_refused():
    with pytest.raises(ValueError, match="label row has 2 labels"):
        rr.paginate_cols(rr.rtftable(_wide()), at=4, col_header=["a", "b"])


# -- the width guard on the after-the-split paths ---------------------------------

# R: "set_col_header() refuses a header wider than the page"
def test_set_col_header_refuses_a_wider_header():
    pg = rr.paginate_cols(rr.rtftable(_wide()), at=4, keep=0, fit=False)
    with pytest.raises(ValueError, match="the table has 4 printed columns"):
        rr.set_col_header(pg, ["Label"] + [f"Visit {i}" for i in range(1, 7)])
    with pytest.raises(ValueError, match="BEFORE the column split"):
        rr.set_col_header(pg, ["Label"] + [f"Visit {i}" for i in range(1, 7)])


# R: "a right-width header still applies to every page"
def test_a_right_width_header_applies_to_every_page():
    pg = rr.paginate_cols(rr.rtftable(_wide()), at=4, keep=0, fit=False)
    out = rr.set_col_header(pg, ["Lab", "A", "B", "C"])
    assert [p.col_header[-1].labels for p in out] == [["Lab", "A", "B", "C"]] * 2


# R: "a col_header with col_cell() rows is resolved before it is sliced" (#442)
def test_a_col_cell_header_is_resolved_before_it_is_sliced():
    top = [rr.col_cell((1, 3), "Placebo\n(N=86)\nn (%)"),
           rr.col_cell((4, 6), "HOGE-001\n(N=84)\nn (%)")]
    hdr = [top, ["Parameter"] + ["Day 1", "Day 2", "Day 8"] * 2]
    pg = rr.paginate_cols(rr.rtftable(_wide()), cut_by="____", keep=0, col_header=hdr,
                          fit=False)
    s1, s2 = _named_spans(pg[0])[0], _named_spans(pg[1])[0]
    assert s1.label == "Placebo\n(N=86)\nn (%)"
    assert (s1.start, s1.end) == (1, 3)
    assert s2.label == "HOGE-001\n(N=84)\nn (%)"
    assert (s2.start, s2.end) == (1, 3)
    assert pg[1].col_header[1].labels == ["Parameter", "Day 1", "Day 2", "Day 8"]
    txt = rr.rtf_tables(rr.rtf_section(rr.rtf_document(), page=1), pg).generate_rtfreport()
    assert "(N=86)" in txt and "(N=84)" in txt
    assert txt.count("\\line") >= 4


# -- gaps: argument checks, spanning headers, widths -----------------------------

def _small():
    return {"P": ["a", "b"], "A_n": [1, 2], "A_m": [3, 4], "B_n": [5, 6], "B_m": [7, 8]}


# R: "a single block needs no span check even with allow_span_break = FALSE"
def test_a_single_block_needs_no_span_check():
    pages = rr.paginate_cols(rr.rtftable(_small()), cut_by=[[1, 2, 3, 4]],
                             allow_span_break=False)
    assert len(pages) == 1
    assert pages[0].column_names == list(_small())


# R: "every on an empty page list gives an empty list"
def test_every_on_an_empty_list():
    assert rr.paginate_cols([], every=2) == []


def _small_hdr(cells):
    return rr.set_col_header(rr.rtftable(_small()), cells, ["P", "n", "m", "n", "m"])


# R: "a cut through a spanning header cell is an error unless it falls between spans"
def test_a_cut_through_a_span_is_an_error():
    t = _small_hdr([rr.col_cell((1, 2), "Pl"), rr.col_cell((3, 4), "Act")])
    with pytest.raises(ValueError, match="would break the spanning header cell 'Pl'"):
        rr.paginate_cols(t, at=2, allow_span_break=False)
    assert len(rr.paginate_cols(t, at=3, allow_span_break=False)) == 2


# R: "a one-column header cell can never be broken by a cut"
def test_a_one_column_header_cell_is_never_broken():
    t = _small_hdr([rr.col_cell(2, "One"), rr.col_cell((3, 4), "Act")])
    pages = rr.paginate_cols(t, at=3, allow_span_break=False)
    assert len(pages) == 2
    assert pages[0].column_names == ["P", "A_n", "A_m"]


# R: "a header cell positioned by a function is resolved against the column names"
def test_a_header_cell_positioned_by_a_function():
    t = _small_hdr([rr.col_cell(lambda n: [i for i, x in enumerate(n) if x.startswith("A")],
                                "A")])
    with pytest.raises(ValueError, match="would break the spanning header cell 'A'"):
        rr.paginate_cols(t, at=2, allow_span_break=False)
    assert len(rr.paginate_cols(t, at=3, allow_span_break=False)) == 2


# R: "pinned widths and relative widths both split into column pages"
def test_pinned_and_relative_widths_both_split():
    pinned = rr.rtftable(_small(), column_widths_twips=[2000, 1000, 1000, 1000, 1000])
    rel = rr.rtftable(_small(), col_rel_width=[2, 1, 1, 1, 1])
    for t in (pinned, rel, rr.rtftable(_small())):
        for fit in (True, False):
            pages = rr.paginate_cols(t, at=3, fit=fit)
            assert len(pages) == 2
            assert pages[1].column_names == ["P", "B_n", "B_m"]
    assert list(rr.paginate_cols(pinned, at=3)[0].column_widths_twips) == [2000, 1000, 1000]


# R: "a multi-DF table is split on every constituent frame"
def test_a_multi_df_table_is_split_on_every_frame():
    pages = rr.paginate_cols(rr.rtftable([_df(), _df()]), at=3, fit=False)
    assert len(pages[0].section_sizes) == 2
    assert pages[0].section_names[1] == ["Parameter", "A_n", "A_mean"]


# R: "a multi-data.frame table takes the `col_header` override on every data.frame"
def test_a_multi_df_table_takes_the_col_header_override():
    tm = rr.rtftable([_small(), _small()])
    pages = rr.paginate_cols(tm, at=3, col_header=["P", "n", "m", "n", "m"])
    assert len(pages) == 2
    assert pages[1].col_header[0].labels == ["P", "n", "m"]
    assert len(pages[1].col_header_list) == 2
    assert pages[1].col_header_list[1][0].labels == ["P", "n", "m"]

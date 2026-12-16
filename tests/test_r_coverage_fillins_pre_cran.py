"""Port of R tests/testthat/test-coverage-fillins.R and
test-coverage-pre-cran.R (P5d batch b, part fp): the defensive branches of
the blank-row specs, the gt reader, as_rtftable()'s merging, pagination of
empty input, and the style / header / collapse / section verbs on their odd
inputs.  The expected values are the literal ones the R tests assert.

R-internal helpers are reached through their Python counterparts where the
port has one (``_resolve_blank_rows`` for ``.resolve_blank_rows()``,
``gt_to_result`` for ``.gt_to_rtftable_kwargs()``, ...)."""

import copy
import warnings

import pytest

import rtfreporter as rr
from rtfreporter.table import _resolve_blank_rows

pd = pytest.importorskip("pandas")


def _resolve(spec, data: dict):
    """R .resolve_blank_rows(spec, df), in Python's internal positions
    (0 before the first row, k after row k -- R's own numbering)."""
    names = list(data)
    n = len(next(iter(data.values()))) if data else 0
    rows = [[data[c][i] for c in names] for i in range(n)]
    return _resolve_blank_rows(spec, names, rows)


# -- test-coverage-fillins.R --------------------------------------------------

# R test-coverage-fillins.R: "blank_rows_by_change() / by_rule() reject malformed arguments"
def test_blank_row_specs_reject_malformed_arguments():
    with pytest.raises(ValueError, match="`cols` must be a non-empty character vector."):
        rr.blank_rows_by_change(cols=[])
    with pytest.raises(ValueError, match="`cols` must be a non-empty character vector."):
        rr.blank_rows_by_change(cols=None)
    with pytest.raises(ValueError, match="`col` must be a single column name."):
        rr.blank_rows_by_rule(col=[], pattern="x")
    with pytest.raises(ValueError, match="`pattern` must be a single regular expression."):
        rr.blank_rows_by_rule(col="a", pattern=[])


# R test-coverage-fillins.R: ".resolve_blank_rows() handles NULL / unknown / non-matching specs"
def test_resolve_blank_rows_null_and_unknown():
    assert _resolve(None, {"x": [1, 2, 3]}) == []
    # R list(class = "bogus"): an object of no accepted form
    with pytest.raises(ValueError, match="Unrecognised `blank_rows` specification."):
        _resolve({"class": "bogus"}, {"x": [1, 2, 3]})


# R test-coverage-fillins.R: "blank_rows_by_change() warns + ignores missing columns"
def test_by_change_warns_and_ignores_a_missing_column():
    spec = rr.blank_rows_by_change(cols="missing_column")
    with pytest.warns(UserWarning, match="not found.*ignored"):
        _resolve(spec, {"grp": ["A", "A", "B"], "x": [1, 2, 3]})


# R test-coverage-fillins.R: "blank_rows_by_rule() warns + returns empty when col is missing"
def test_by_rule_warns_and_is_empty_for_a_missing_column():
    spec = rr.blank_rows_by_rule(col="missing_column", pattern="^A$")
    with pytest.warns(UserWarning, match="not found.*ignored"):
        out = _resolve(spec, {"grp": ["A", "B", "A"], "x": [1, 2, 3]})
    assert out == []


# R test-coverage-fillins.R: ".resolve_blank_rows() of an empty data.frame returns integer(0)"
def test_blank_row_specs_on_a_zero_row_frame():
    df0 = {"grp": []}
    assert _resolve(rr.blank_rows_by_change(cols="grp"), df0) == []
    assert _resolve(rr.blank_rows_by_rule(col="grp", pattern="x"), df0) == []


# R test-coverage-fillins.R: ".extract_titles() returns NULL on a synthetic gt with no heading"
def test_gt_without_a_heading_has_no_titles():
    gt = pytest.importorskip("great_tables")
    from rtfreporter.gt_adapter import _extract_titles

    assert _extract_titles(gt.GT(pd.DataFrame({"a": [1]}))) is None


# R test-coverage-fillins.R: ".parse_one_width() classifies px / pct / unknown / missing"
def test_parse_one_width_kinds():
    from rtfreporter.gt_adapter import _parse_one_width

    assert _parse_one_width("100px")[0] == "px"
    assert _parse_one_width("40%")[0] == "pct"
    assert _parse_one_width("3em")[0] == "unknown"
    assert _parse_one_width(None)[0] == "missing"


# R test-coverage-fillins.R: ".strip_html_from_df() normalises break-only cells to empty"
def test_strip_html_break_only_cell_is_empty():
    from rtfreporter.gt_adapter import _strip_html

    assert _strip_html("<br />") == ""
    assert _strip_html("x<br/>y") == "x\ny"
    assert _strip_html("<b>z</b>") == "z"


# R test-coverage-fillins.R: ".extract_source_notes() handles all-NA notes -> NULL"
def test_all_missing_source_notes_give_no_notes():
    gt = pytest.importorskip("great_tables")
    from rtfreporter.gt_adapter import _extract_footnotes

    g = gt.GT(pd.DataFrame({"mpg": [21.0]})).tab_source_note("ok")
    g = copy.copy(g)
    object.__setattr__(g, "_source_notes", [None])
    assert _extract_footnotes(g) is None


# R test-coverage-fillins.R: ".extract_titles() returns NULL when only NA pieces are present"
def test_heading_of_missing_pieces_gives_no_titles():
    gt = pytest.importorskip("great_tables")
    from rtfreporter.gt_adapter import _extract_titles

    g = gt.GT(pd.DataFrame({"mpg": [21.0]})).tab_header(title=None, subtitle=None)
    assert _extract_titles(g) is None


# R test-coverage-fillins.R: ".gt_to_rtftable_kwargs() rejects a non-gt argument"
def test_gt_reader_rejects_a_non_gt():
    pytest.importorskip("great_tables")
    from rtfreporter.gt_adapter import gt_to_result

    with pytest.raises(TypeError, match="must be a great_tables GT object"):
        gt_to_result({})


# R test-coverage-fillins.R: ".merge_col_spec() returns either operand when the other is NULL"
def test_merge_col_spec_one_side_none():
    from rtfreporter.adapters import _merge_col_spec

    assert _merge_col_spec(None, None) is None
    u = [{"col": 0, "bold": True}]
    assert _merge_col_spec(u, None) == u
    assert _merge_col_spec(None, u) == u


# R test-coverage-fillins.R: ".merge_col_spec() handles user entries that target NEW columns"
def test_merge_col_spec_user_entry_for_a_new_column():
    from rtfreporter.adapters import _merge_col_spec

    out = _merge_col_spec([{"col": 1, "italic": True}], [{"col": 0, "align": "right"}])
    assert {e["col"] for e in out} == {0, 1}


# R test-coverage-fillins.R: "as_rtftable() forwards `...` to rtftable (e.g. col_rel_width passes through)"
def test_as_rtftable_forwards_col_rel_width():
    gt = pytest.importorskip("great_tables")
    g = gt.GT(pd.DataFrame({"mpg": [21.0], "cyl": [6]}))
    tbl = rr.as_rtftable(g, read_meta=False, col_rel_width=[2, 1])
    assert tbl.col_rel_width == [2, 1]


# R test-coverage-fillins.R: ".paginate_df() of an empty data.frame returns one empty chunk"
def test_paginate_empty_frame_is_one_empty_page():
    pages = rr.as_rtftables(pd.DataFrame({"x": pd.Series([], dtype="int64")}), max_rows=5)
    assert len(pages) == 1
    assert pages[0].nrows == 0


# R test-coverage-fillins.R: ".paginate_df() of a one-page-fit data.frame returns the same data"
def test_paginate_frame_within_max_rows_is_the_same_data():
    df = pd.DataFrame({"grp": ["A", "A", "B"], "x": [1, 2, 3]})
    pages = rr.as_rtftables(df, max_rows=10)
    assert len(pages) == 1
    assert pages[0].column_names == ["grp", "x"]
    assert pages[0].rows == [["A", 1], ["A", 2], ["B", 3]]


# R test-coverage-fillins.R: ".paginate_df() errors on a list containing a garbage entry"
def test_paginate_rejects_a_garbage_blank_rows_entry():
    with pytest.raises(ValueError, match="Unrecognised"):
        rr.as_rtftables(pd.DataFrame({"x": [1, 2, 3, 4, 5]}), max_rows=3,
                        blank_rows=["not_a_spec_string"])


# -- test-coverage-pre-cran.R -------------------------------------------------

# R test-coverage-pre-cran.R: "print.rtf_table_border() shows the outer and inside rules"
def test_print_table_border_shows_outer_and_inside_rules():
    from rtfreporter.borders import _rtf_table_border

    tb = _rtf_table_border(header=rr.rtf_border(top=True), outer=rr.rtf_border(top=True),
                           inside_h=rr.rtf_border_line(),
                           inside_v=rr.rtf_border_line(width=30))
    out = str(tb).split("\n")
    assert out[0] == "<rtf_table_border>"
    assert any(line.startswith("  header    : T=single/15 B=none") for line in out)
    assert "  body      : none" in out
    assert "  outer     : <rtf_border>" in out
    assert "  inside_h  : single, 15 twips" in out
    assert "  inside_v  : single, 30 twips" in out


# R test-coverage-pre-cran.R: "fmt_count_pct() warns once when a fraction is above 1"
def test_fmt_count_pct_fraction_warning_once():
    import rtfreporter.format_count_pct as m

    m._warned_once.discard("fmt_count_pct_fraction")
    with pytest.warns(UserWarning, match="values above 1 but `pct_unit`"):
        got = rr.fmt_count_pct(3, 5)
    assert "3" in got[0] and got[0].endswith("(500)")
    # said once a session
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        rr.fmt_count_pct(3, 5)
    # a missing value does not count as a mistaken fraction
    m._warned_once.discard("fmt_count_pct_fraction")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        rr.fmt_count_pct([1, 2], [None, 0.5])


# R test-coverage-pre-cran.R: "listing_disp_width() takes NA as empty and non-character input"
def test_listing_disp_width_missing_and_numbers():
    got = rr.listing_disp_width(["ab", None, ""])
    assert got == [2, 0, 0]
    assert all(isinstance(v, int) for v in got)
    assert rr.listing_disp_width([12, None]) == [2, 0]
    assert rr.listing_disp_width([]) == []
    # R's factor("abc") has no Python vector form (a list is the vector here)


def _pc_multi():
    return rr.set_col_header(
        rr.rtftable([{"a": ["x"], "b": ["1"]}, {"a": ["y"], "b": ["2"]}]),
        rr.rtf_col_header([rr.col_cell(0, "A"), rr.col_cell(1, "B")]))


def _labels(header):
    row = header[0]
    return [s.label for s in row.spans] if row.spans is not None else list(row.labels)


# R test-coverage-pre-cran.R: "style_header() restyles the header of every data frame (#699)"
def test_style_header_restyles_every_data_frame():
    m = _pc_multi()
    assert len(m.col_header_list) == 2
    s = rr.style_header(m, label="Bee", cols=1)
    assert _labels(s.col_header) == ["A", "Bee"]
    assert _labels(s.col_header_list[0]) == ["A", "Bee"]
    assert _labels(s.col_header_list[1]) == ["A", "Bee"]
    rtf = rr.rtf_document().rtf_tables(s).generate_rtfreport()
    assert rtf.count("Bee") == 2

    # a frame given its own header keeps it
    own = m.copy()
    row_type = type(m.col_header_list[0][0])
    own.col_header_list[1] = [row_type(kind="labels", labels=["C", "D"], spans=None)]
    s2 = rr.style_header(own, label="Bee", cols=1)
    assert _labels(s2.col_header_list[1]) == ["C", "D"]


# R test-coverage-pre-cran.R: "set_col_header(values = ) fills a single table's tokens"
def test_set_col_header_values_on_a_single_table(capsys):
    t1 = rr.rtftable({"a": ["x", "y"], "b": ["1", "2"]})
    got = rr.set_col_header(t1, rr.rtf_col_header(["A", "N={n}"]),
                            values=pd.DataFrame({"group": [None], "n": [5]}))
    assert "no group axis" in capsys.readouterr().err
    assert got.col_header[0].labels == ["A", "N=5"]
    # R "`values` must be a data.frame", in Python's terms
    with pytest.raises(ValueError, match="`values` must be a table"):
        rr.set_col_header(t1, ["A", "B"], values={"n": 5})


# R test-coverage-pre-cran.R: "collapse_repeats() blanks repeats within each data frame"
def test_collapse_repeats_restarts_in_each_data_frame():
    m = rr.rtftable([{"a": ["x", "x"], "b": ["1", "2"]},
                     {"a": ["y", "y"], "b": ["3", "4"]}])
    got = rr.collapse_repeats(m, "a")
    secs = got.sections()
    assert [r[0] for r in secs[0].rows] == ["x", None]  # R: NA
    # the second frame starts afresh: its first row is shown
    assert [r[0] for r in secs[1].rows] == ["y", None]


# R test-coverage-pre-cran.R: "rtf_section() stores an empty section, or one for several pages"
def test_rtf_section_empty_and_page_vector():
    d = rr.rtf_document()
    one = rr.rtf_section(d, page=1)
    assert [(s["from_page"], s["header"], s["footer"]) for s in one._sections] == \
        [(1, None, None)]

    h, f = rr.rtf_header("H"), rr.rtf_footer("F")
    both = rr.rtf_section(d, page=[1, 2], header=h, footer=f)
    assert [s["from_page"] for s in both._sections] == [1, 2]
    assert both._sections[1]["header"] is h and both._sections[1]["footer"] is f

    # R's secinfo = "x" / a secinfo list of the wrong length, as header=
    with pytest.raises(TypeError, match="must be a list of section objects"):
        rr.rtf_section(d, page=[1, 2], header="x")
    with pytest.raises(ValueError,
                       match=r"Length of page \(2\) must match length of header \(3\)"):
        rr.rtf_section(d, page=[1, 2], header=[h, h, h])
    # R's "not both" (secinfo with header=) has no Python form: there is no secinfo

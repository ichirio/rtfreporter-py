"""Port of R tests/testthat/test-col-header.R: col_cell(), rtf_col_header()
and the cells of a header row, the cases tests/test_col_header.py did not
have.  Positions are 0-based here (R's ``col_cell(c(2, 5))`` is
``col_cell((1, 4))``); the documents are compared byte for byte with R's
(data-raw/xcheck/p5b_headers_r.R)."""

import pytest

import rtfreporter as rr
from helpers import p5_golden, p5_out

N = "col_header"


def _spans(tbl, row=0):
    return [(c.start, c.end, c.label) for c in tbl.col_header[row].spans]


def _no_bands(tbl):
    return rr.rtf_tables(rr.rtf_section(rr.rtf_document(), page=1, header=None, footer=None),
                         [tbl])


# R: "col_cell() builds a tagged spec for a single column"
def test_col_cell_builds_a_spec_for_one_column():
    c1 = rr.col_cell(0, "Item")
    assert (c1.pos, c1.label) == (0, "Item")


# R: "col_cell() handles pos = c(start, end) spans"
def test_col_cell_holds_a_span():
    c1 = rr.col_cell((1, 4), "Treatment", align="center", underline=True)
    assert (c1.pos, c1.label, c1.align, c1.underline) == ((1, 4), "Treatment", "center", True)


# R: "col_cell() rejects malformed pos" (the cases test_arg_checks_vs_r.py has not)
def test_col_cell_rejects_three_names_and_an_empty_name():
    with pytest.raises(ValueError, match="length 1 or 2"):
        rr.col_cell(("a", "b", "c"))
    with pytest.raises(ValueError, match="non-empty"):
        rr.col_cell("")


# R: "col_cell() accepts column-name pos (resolved later)"
def test_col_cell_keeps_a_column_name_pos():
    assert rr.col_cell("g1", "G1").pos == "g1"
    assert rr.col_cell(("g1", "g3"), "Drug A").pos == ("g1", "g3")


# R: ".pos_row_to_spans converts pos cells to spanning specs with gap-fill"
def test_a_row_of_cells_is_gap_filled():
    t = rr.rtftable({"A": [1], "B": ["x"], "C": [2.5], "D": [1], "E": [2]},
                    col_header=[rr.col_cell(0, "Item"), rr.col_cell((2, 3), "Group")])
    assert _spans(t) == [(0, 0, "Item"), (1, 1, ""), (2, 3, "Group"), (4, 4, "")]


# R: ".pos_row_to_spans rejects overlapping cells and out-of-range pos"
def test_overlapping_and_out_of_range_cells_are_errors():
    df = {"A": [1], "B": [2], "C": [3], "D": [4], "E": [5]}
    # R: "`pos` 2-4 overlaps the previous cell (which ended at column 3)."
    with pytest.raises(ValueError, match=r"`pos` 1-3 overlaps the previous cell "
                                         r"\(which ended at column 2\)"):
        rr.rtftable(df, col_header=[rr.col_cell((0, 2), "X"), rr.col_cell((1, 3), "Y")])
    # R: "`pos` 6-6 outside data column range 1..5."
    with pytest.raises(ValueError, match=r"`pos` 5-5 outside data column range 0\.\.4\."):
        rr.rtftable(df, col_header=[rr.col_cell(5, "Z")])


# R: "rtftable() accepts a multi-row pos-style col_header" (byte for byte)
def test_a_multi_row_header_matches_r():
    df = {"Item": ["x"], "A_N": [1], "A_M": [2.5], "B_N": [3], "B_M": [4.5]}
    hdr = rr.rtf_col_header(
        [rr.col_cell(0, ""), rr.col_cell((1, 4), "Treatment")],
        [rr.col_cell(0, ""), rr.col_cell((1, 2), "Drug A"), rr.col_cell((3, 4), "Drug B")],
        ["Item", "N", "Mean", "N", "Mean"])
    t = rr.rtftable(df, col_header=hdr)
    assert len(t.col_header) == 3
    assert p5_out(_no_bands(t)) == p5_golden(N, "multi_row")


# R: "first-level spanning via pos format now works"
def test_a_first_level_span_matches_r():
    t = rr.rtftable({"Item": ["x"], "A": [1], "B": [2]}, col_header=rr.rtf_col_header(
        [rr.col_cell(0, ""), rr.col_cell((1, 2), "M (SD)")]))
    assert p5_out(_no_bands(t)) == p5_golden(N, "m_sd")


# R: "legacy list(spanning_spec_row) col_header still works" -- R's
# list(from = , to = , label = ) is a dict, 0-based
def test_a_legacy_from_to_row_matches_r():
    t = rr.rtftable({"A": [1], "B": [2], "C": [3], "D": [4]}, col_header=[
        [{"from": 0, "to": 1, "label": "G1"}, {"from": 2, "to": 3, "label": "G2"}],
        ["a", "b", "c", "d"]])
    assert len(t.col_header) == 2
    assert _spans(t) == [(0, 1, "G1"), (2, 3, "G2")]
    assert t.col_header[1].labels == ["a", "b", "c", "d"]
    assert p5_out(_no_bands(t)) == p5_golden(N, "legacy_span")


# R: "col_cell() preserves bold / italic / underline / align"
def test_col_cell_keeps_its_decorations():
    c1 = rr.col_cell(0, "X", align="right", bold=True, italic=True, underline=True)
    assert (c1.bold, c1.italic, c1.underline, c1.align) == (True, True, True, "right")
    c2 = rr.col_cell(0, "X")   # R leaves the fields out: False / None here
    assert (c2.bold, c2.italic, c2.underline, c2.align) == (False, False, False, None)


# R: "print.rtf_col_cell prints single-position cells"
def test_print_of_a_one_column_cell():
    assert repr(rr.col_cell(1, "Label")) == '<col_cell pos=1 label="Label">'


# R: "print.rtf_col_cell prints range, decorations, and align"
def test_print_of_a_span_with_decorations():
    cc = rr.col_cell((1, 3), "Group", align="center", bold=True, italic=True, underline=True)
    assert repr(cc) == '<col_cell pos=1..3 label="Group", align=center [biu]>'


# R: "print.rtf_col_header summarises a multi-row header"
def test_print_of_a_multi_row_header():
    hd = rr.rtf_col_header([rr.col_cell((0, 1), "Pair"), rr.col_cell(2, "Solo")],
                           ["A", "B", "C"])
    assert repr(hd).splitlines() == ["<rtf_col_header -- 2 rows>",
                                     "  [1] cells: Pair@0-1, Solo@2",
                                     '  [2] labels: "A", "B", "C"']


# R: "print.rtf_col_header reports single-row in singular form"
def test_print_of_a_one_row_header():
    assert repr(rr.rtf_col_header(["A", "B"])).splitlines()[0] == "<rtf_col_header -- 1 row>"


# R: "named col_header vector places labels by column name" -- a dict here
def test_a_named_row_places_labels_by_name():
    df = {"row_label": ["x"], "g1": [1], "g2": [2], "g3": [3], "t": [4]}
    t = rr.rtftable(df, col_header={"row_label": "  Category", "g1": "G1", "g2": "G2",
                                    "g3": "G3", "t": "Total"})
    assert t.col_header[0].labels == ["  Category", "G1", "G2", "G3", "Total"]


# R: "named col_header is order-independent (safety against reordering)"
def test_a_named_row_follows_the_names_not_the_order():
    df = {"t": [4], "g3": [3], "g1": [1], "row_label": ["x"], "g2": [2]}
    t = rr.rtftable(df, col_header={"row_label": "  Category", "g1": "G1", "g2": "G2",
                                    "g3": "G3", "t": "Total"})
    assert t.col_header[0].labels == ["Total", "G3", "G1", "  Category", "G2"]


# R: "named col_header errors on an unknown column name"
def test_a_named_row_with_an_unknown_name_is_an_error():
    with pytest.raises(ValueError, match='unknown column name "zzz"'):
        rr.rtftable({"a": [1], "b": [2]}, col_header={"a": "A", "zzz": "B"})


# R: "mixed named/unnamed col_header: ..." (both tests) and "named col_header
# errors on a conflict": a dict names every label, so a row cannot mix named
# and unnamed labels (docs/r-differences.md); the columns it leaves out keep
# their own name -- R: "unnamed columns default to their own name"
def test_columns_a_named_row_leaves_out_keep_their_name():
    t = rr.rtftable({"row_label": ["x"], "g1": [1], "g2": [2]}, col_header={"g1": "Treatment"})
    assert t.col_header[0].labels == ["row_label", "Treatment", "g2"]


# R: "fully-unnamed character col_header is unchanged (legacy positional)"
def test_an_unnamed_row_is_positional_even_with_column_names():
    t = rr.rtftable({"g1": [1], "g2": [2], "g3": [3]}, col_header=["g3", "g1", "g2"])
    assert t.col_header[0].labels == ["g3", "g1", "g2"]


# R: "col_cell() spanning by name resolves against data columns"
def test_cells_by_name_with_a_named_label_row():
    df = {"item": ["x"], "g1": [1], "g2": [2], "g3": [3], "total": [4]}
    t = rr.rtftable(df, col_header=rr.rtf_col_header(
        [rr.col_cell("item", ""), rr.col_cell(("g1", "g3"), "Drug"), rr.col_cell("total", "Total")],
        {"item": "Item", "g1": "N", "g2": "Mean", "g3": "SD", "total": "Total"}))
    assert _spans(t) == [(0, 0, ""), (1, 3, "Drug"), (4, 4, "Total")]
    assert t.col_header[1].labels == ["Item", "N", "Mean", "SD", "Total"]


# R: "col_cell() spanning by name errors on an unknown name"
def test_a_cell_naming_an_unknown_column_is_an_error():
    with pytest.raises(ValueError, match="not found in data columns"):
        rr.rtftable({"item": ["x"], "g1": [1], "g2": [2]}, col_header=rr.rtf_col_header(
            [rr.col_cell("item", ""), rr.col_cell(("g1", "zzz"), "Drug")]))


# R: ".pos_row_to_spans errors on inverted range (from > to)" -- reached
# here by two column names written the wrong way round
def test_an_inverted_range_is_an_error():
    # R: "`pos` start (3) must be <= end (1)."
    with pytest.raises(ValueError, match=r"`pos` start \(2\) must be <= end \(0\)"):
        rr.rtftable({"A": [1], "B": [2], "C": [3]}, col_header=[rr.col_cell(("C", "A"), "Z")])


# R: ".pos_row_to_spans fills gaps with empty cells + preserves decoration"
def test_gap_fill_keeps_a_cells_decoration():
    t = rr.rtftable({k: [1] for k in "ABCDE"}, col_header=[rr.col_cell((1, 2), "X", bold=True)])
    sp = t.col_header[0].spans
    assert [(c.start, c.end, c.label) for c in sp[:2]] == [(0, 0, ""), (1, 2, "X")]
    assert sp[1].bold is True


# R: ".pos_row_to_spans fills cells whose label is NULL"
def test_a_cell_without_a_label_gets_an_empty_one():
    t = rr.rtftable({k: [1] for k in "ABC"}, col_header=[rr.col_cell(1, None)])
    assert t.col_header[0].spans[1].label == ""


def test_legacy_from_to_row_is_left_as_it_is():
    # R (rtftable.R): a row whose first cell is a legacy list(from =, to =,
    # label =) cell is left as it is -- an uncovered column is not filled
    # with an empty span, and renders as an empty left-aligned cell
    import rtfreporter as rr

    t = rr.rtftable({"a": [1], "b": [2], "c": [3]},
                    col_header=[[{"from": 1, "to": 2, "label": "X"}], ["A", "B", "C"]])
    assert [(s.start, s.end, s.label) for s in t.col_header[0].spans] == [(1, 2, "X")]
    rtf = rr.rtf_document().rtf_tables(t).generate_rtfreport()
    row = next(ln for ln in rtf.splitlines() if " X\\cell" in ln)
    assert row.endswith("\\ql\\li0\\ri0 \\cell\\qc\\li0\\ri0 X\\cell\\row")

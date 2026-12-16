"""Port of R tests/testthat/test-col-key.R (#451): col_key() and a selector
function as col_cell(pos=), the cases tests/test_header_vs_r.py did not have.
``part`` and the positions are 0-based here (R's ``part = 2`` is ``part=1``,
R's columns 2, 4, 6 are 1, 3, 5); R's internal ``.resolve_cell_pos()`` is
reached through a header row of a table."""

import pytest

import rtfreporter as rr

NM = ["Severity", "Placebo____Day 1", "Placebo____Day 7", "Drug A____Day 1",
      "Drug A____Day 7", "Total____Day 1", "Total____Day 7"]
DF = {n: ["1", "2"] for n in NM}


def _which(sel):
    return [i for i, h in enumerate(sel(NM)) if h]


def _span(pos):
    """The columns a cell at ``pos`` covers, through a table's header row."""
    t = rr.rtftable(DF, col_header=[rr.col_cell(pos, "X")])
    c = next(c for c in t.col_header[0].spans if c.label == "X")
    return (c.start, c.end)


def _error(pos):
    with pytest.raises(ValueError) as e:
        rr.rtftable(DF, col_header=[rr.col_cell(pos, "X")])
    return str(e.value)


# R: "col_key() returns a tagged selector function"
def test_col_key_is_a_labelled_selector():
    sel = rr.col_key("Placebo")
    assert callable(sel)
    assert sel.rtf_sel_label == 'col_key("Placebo")'
    assert _which(sel) == [1, 2]


# R: "col_key() rejects malformed arguments" (R's part = 0 is a valid,
# 0-based part here)
def test_col_key_rejects_malformed_arguments():
    for key in ([], "", None):
        with pytest.raises(ValueError, match="non-empty strings"):
            rr.col_key(key)
    with pytest.raises(ValueError, match="single non-empty string"):
        rr.col_key("a", sep=["_", "-"])


# R: "col_key() matches several keys and other segments"
def test_col_key_matches_several_keys_and_other_parts():
    assert _which(rr.col_key(["Placebo", "Drug A"])) == [1, 2, 3, 4]
    assert _which(rr.col_key("Day 1", part=1)) == [1, 3, 5]
    assert _which(rr.col_key("Day 7", part=-1)) == [2, 4, 6]


# R: "col_key() ignores columns without the separator"
def test_col_key_skips_a_column_without_the_separator():
    assert rr.col_key("Placebo")(NM)[0] is False


# R: "a col_key() cell spans the matched columns"
def test_col_key_cells_span_their_columns():
    t = rr.rtftable(DF, col_header=[
        [rr.col_cell(0, ""), rr.col_cell(rr.col_key("Placebo"), "Placebo"),
         rr.col_cell(rr.col_key("Drug A"), "Drug A"), rr.col_cell(rr.col_key("Total"), "Total")],
        NM])
    assert [(c.start, c.end, c.label) for c in t.col_header[0].spans] == [
        (0, 0, ""), (1, 2, "Placebo"), (3, 4, "Drug A"), (5, 6, "Total")]


# R: "a plain predicate function works as `pos`"
def test_a_plain_predicate_works():
    assert _span(lambda x: [s.startswith("Drug A____") for s in x]) == (3, 4)


# R: "a selector may return positions or names"
def test_a_selector_may_return_positions_or_names():
    assert _span(lambda x: [1, 2]) == (1, 2)
    assert _span(lambda x: x[3:5]) == (3, 4)
    assert _span(lambda x: [5]) == (5, 5)


# R: "a selector that matches nothing errors and lists the keys"
def test_a_selector_matching_nothing_lists_the_keys():
    msg = _error(rr.col_key("Plcebo"))
    assert "matched no data columns" in msg
    assert 'Available keys: "Severity", "Placebo", "Drug A", "Total"' in msg
    assert "Available columns" in _error(lambda x: ["zzz" in s for s in x])


# R: "a selector matching non-adjacent columns errors" -- R's (2, 4, 6)
def test_non_adjacent_columns_are_named():
    assert "non-adjacent data columns (1, 3, 5)" in _error(rr.col_key("Day 1", part=1))


# R: "a selector must return a usable vector"
def test_a_selector_must_return_a_usable_vector():
    assert "returned 1 logical values for 7 data columns" in _error(lambda x: [True])
    assert "unknown column name" in _error(lambda x: ["nope"])
    assert "must return a logical, integer or character vector" in _error(lambda x: [[1]])
    assert "outside the data column range" in _error(lambda x: [98])


# R: "col_cell() accepts a function without touching the names"
def test_col_cell_keeps_a_selector_and_prints_it():
    cc = rr.col_cell(rr.col_key("Placebo"), "P")
    assert callable(cc.pos)
    assert 'col_key("Placebo")' in repr(cc)


# R: "literal pos is still capped at length 2"
def test_a_literal_pos_is_capped_at_two():
    with pytest.raises(ValueError, match=r"length 1 or 2.*col_key\(\)"):
        rr.col_cell((0, 1, 2))


# R: "rtf_col_header() prints a selector cell"
def test_rtf_col_header_prints_a_selector_cell():
    h = rr.rtf_col_header([rr.col_cell(rr.col_key("Placebo"), "P"), rr.col_cell(1, "x")])
    assert 'P@col_key("Placebo")' in repr(h)


# R: "paginate_cols() still refuses to cut inside a selector span"
def test_paginate_cols_will_not_cut_a_selector_span():
    tbl = rr.rtftable(DF, col_header=[
        [rr.col_cell(0, ""), rr.col_cell(rr.col_key("Placebo"), "Placebo"),
         rr.col_cell(rr.col_key("Drug A"), "Drug A"), rr.col_cell(rr.col_key("Total"), "Total")],
        NM])
    with pytest.raises(ValueError, match="spanning header cell"):
        rr.paginate_cols(tbl, at=2, keep=0, allow_span_break=False)
    assert len(rr.paginate_cols(tbl, at=[3, 5], keep=0, allow_span_break=False)) == 3

"""as_rtftables() on a list hands every one of its own arguments on to each
element; ``first_rows`` used to be dropped (R #1177, fixed in R #1178, #1182,
#1186).  Mirrors R's tests/testthat/test-as-rtftables-list-formals.R; the row
counts were read off R next (R's ``split_rows = 5`` is ``split_rows=4`` here,
0-based)."""

from __future__ import annotations

import inspect

import pytest

import rtfreporter as rr

pd = pytest.importorskip("pandas")


def _df():
    return pd.DataFrame({"a": [f"r{i}" for i in range(1, 13)], "b": list(range(1, 13))})


def _rows(pages):
    return [len(t.rows) for t in pages]


def test_list_input_keeps_first_rows_as_the_single_table_does():
    d = _df()
    one = rr.as_rtftables(d, split="rows", split_rows=4, first_rows=3)
    lst = rr.as_rtftables([d], split="rows", split_rows=4, first_rows=3)
    assert _rows(lst) == _rows(one) == [3, 1, 8]  # R next


def test_every_argument_reaches_the_list_recursion():
    d = _df()
    direct = rr.as_rtftables(d, split="rows", split_rows=3, first_rows=2,
                             na="-", cont_label=" (more)")
    via = rr.as_rtftables([d], split="rows", split_rows=3, first_rows=2,
                          na="-", cont_label=" (more)")
    assert _rows(via) == _rows(direct) == [2, 1, 9]  # R next
    assert [t.rows for t in via] == [t.rows for t in direct]
    assert "first_rows" in inspect.signature(rr.as_rtftables).parameters


def test_list_input_with_page_by_or_a_custom_split_drops_first_rows():
    d1 = pd.DataFrame({"g": list("aaaabbbb"), "v": list(range(1, 9))})
    d2 = d1.assign(v=d1.v * 2)
    with pytest.raises(ValueError, match="first_rows"):
        rr.as_rtftables(d1, page_by="g", first_rows=3)
    ref = rr.as_rtftables([d1, d2], page_by="g")
    got = rr.as_rtftables([d1, d2], page_by="g", first_rows=3)
    assert _rows(got) == _rows(ref) == [4, 4, 4, 4]  # R next
    assert [t.rows for t in got] == [t.rows for t in ref]

    def sp(frame, **kw):
        return [frame]

    assert ([t.rows for t in rr.as_rtftables([d1, d2], split=sp, first_rows=3)]
            == [t.rows for t in rr.as_rtftables([d1, d2], split=sp)])


def test_list_input_gives_first_rows_to_the_first_element_only():
    d1 = _df()
    d2 = d1.assign(b=d1.b * 2)
    one = rr.as_rtftables(d1, split="rows", split_rows=4, first_rows=3)
    rest = rr.as_rtftables(d2, split="rows", split_rows=4)
    both = rr.as_rtftables([d1, d2], split="rows", split_rows=4, first_rows=3)
    assert _rows(both) == _rows(one) + _rows(rest) == [3, 1, 8, 4, 8]  # R next
    assert both[len(one)].rows == rest[0].rows

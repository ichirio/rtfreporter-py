"""Port of R tests/testthat/test-df-label-attrs.R: a column's label heads it
("labels" read_meta token).  R's `label` attribute is pandas'
``df.attrs["labels"]`` here (docs/r-differences.md).  The default, ``False``
and ``"labels"`` are in tests/test_final_choices_vs_r.py; these are the rest.

Where R keeps ``col_header`` NULL (the renderer then prints the names), the
Python table carries the names as its one label row: the same header."""

import pytest

import rtfreporter as rr

pd = pytest.importorskip("pandas")


def _make_df():
    df = pd.DataFrame({"param": ["Age", "Sex"], "val": ["75.1", "53%"]})
    df.attrs["labels"] = {"param": "Parameter"}
    return df


def _labels(t, row=-1):
    return t.col_header[row].labels


# R: "read_meta token control is lenient for data.frames"
def test_an_adapter_only_token_is_ignored():
    assert _labels(rr.as_rtftables(_make_df(), read_meta="labels")[0]) == ["Parameter", "val"]
    # an adapter-only token is ignored (no error), labels not read
    assert _labels(rr.as_rtftables(_make_df(), read_meta="titles")[0]) == ["param", "val"]


# R: "an explicit col_header always wins"
def test_an_explicit_col_header_wins():
    t = rr.as_rtftables(_make_df(), col_header=["P", "V"])[0]
    assert _labels(t) == ["P", "V"]


# R: "label attributes feed the header_sep spanning reconstruction"
def test_labels_feed_the_spanning_header():
    df = pd.DataFrame({"param": ["Age", "Sex"], "a": ["1", "2"], "b": ["3", "4"]})
    df.attrs["labels"] = {"a": "Active____n", "b": "Active____pct"}
    t = rr.as_rtftables(df)[0]
    assert len(t.col_header) == 2
    assert "Active" in [s.label for s in t.col_header[0].spans]
    assert _labels(t, 1) == ["param", "n", "pct"]


# R: "unusable label attributes are skipped"
def test_unusable_labels_are_skipped():
    df = _make_df()
    df.attrs["labels"] = {"param": "", "val": ["a", "b"]}  # empty; not one string
    t = rr.as_rtftables(df)[0]
    assert [r.kind for r in t.col_header] == ["labels"]
    assert _labels(t) == ["param", "val"]


# R: "a list mixing data.frames shares one read_meta without error"
def test_a_list_of_frames_shares_one_read_meta():
    res = rr.as_rtftables([_make_df(), _make_df()], read_meta=["titles", "labels"])
    assert len(res) == 2
    assert _labels(res[0]) == ["Parameter", "val"]

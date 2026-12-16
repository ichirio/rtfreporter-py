"""One rule says what a data frame is, wherever a table is taken, and a
number argument takes a numpy number as R takes any numeric."""

import pytest

import rtfreporter as rr

pd = pytest.importorskip("pandas")
np = pytest.importorskip("numpy")


# as_rtftables(list(A = df1, B = df2)): a dict of dicts of columns is the same
# named list of sources as a dict of DataFrames (the rule rtftable() and
# rtf_tables() use), not one table whose columns are the names
def test_as_rtftables_dict_of_dicts_of_columns_is_named_sources():
    a = {"a": ["x", "y"], "n": [1, 2]}
    b = {"a": ["z"], "n": [3]}
    got = rr.as_rtftables({"A": a, "B": b})
    want = rr.as_rtftables({"A": pd.DataFrame(a), "B": pd.DataFrame(b)})
    assert [p.name for p in got] == [p.name for p in want] == ["A", "B"]
    assert [p.rows for p in got] == [p.rows for p in want]
    out = rr.rtf_document().rtf_tables(got).generate_rtfreport()
    assert out == rr.rtf_document().rtf_tables(want).generate_rtfreport()


# a numpy number is a number (R has one numeric type); a bool is not, as R
# refuses a logical
def test_number_arguments_take_numpy_scalars():
    data = {"ID": ["001", "002"], "TERM": ["Headache", "Nausea and vomiting"]}
    spec = rr.listing_spec(cols=[rr.listing_col("ID"), rr.listing_col("TERM")])
    fitted = rr.fit_listing_widths(data, spec, total_width=np.int64(90))
    assert fitted == rr.fit_listing_widths(data, spec, total_width=90)
    wm = rr.rtf_watermark("DRAFT", font_size_half_points=np.int64(144),
                          angle=np.float32(-45), width_in=np.int32(6))
    assert str(wm) == str(rr.rtf_watermark("DRAFT"))
    assert rr.round_num(np.int64(5)) == rr.round_num(5)
    assert rr.as_rtftables({"x": [1, 2, 3]}, first_rows=np.int64(2)) == \
        rr.as_rtftables({"x": [1, 2, 3]}, first_rows=2)
    with pytest.raises(ValueError, match="total_width"):
        rr.fit_listing_widths(data, spec, total_width=True)

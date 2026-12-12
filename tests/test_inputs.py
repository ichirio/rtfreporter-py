"""The inputs a table or figure is read from: pandas (index, MultiIndex
columns, Series, NaT / NA), polars LazyFrame, plain Python, matplotlib Axes."""

import math

import pytest

import rtfreporter as rr


def test_plain_python_nan_is_missing():
    t = rr.rtftable({"a": [1.0, math.nan], "b": ["x", None]})
    assert t.rows == [[1.0, "x"], [None, None]]


def test_altair_and_plotly_charts_get_a_clear_error():
    for mod in ("altair.vegalite.v5.api", "plotly.graph_objs._figure"):
        chart = type("Chart", (), {"__module__": mod, "save": lambda self, *a, **k: None})()
        with pytest.raises(ValueError, match="Save it as a PNG yourself"):
            rr.rtfplot(chart)


def test_unsupported_input_names_the_conversion():
    styler = type("Styler", (), {"__module__": "pandas.io.formats.style"})()
    with pytest.raises(TypeError, match=r"styler\.data"):
        rr.as_rtftables(styler)


@pytest.fixture
def pd():
    return pytest.importorskip("pandas")


def test_named_or_label_index_is_read_as_leading_columns(pd):
    df = pd.DataFrame({"TRT": ["A", "A", "B"], "AGE": [30, 40, 50]})
    g = df.groupby("TRT").agg(n=("AGE", "size"))
    t = rr.as_rtftable(g)
    assert t.column_names == ["TRT", "n"]
    assert t.rows == [["A", 2], ["B", 1]]
    d = df[["AGE"]].describe()  # unnamed, but string labels
    assert rr.as_rtftable(d).column_names == ["", "AGE"]


def test_unnamed_integer_index_stays_hidden_unless_asked(pd):
    df = pd.DataFrame({"AGE": [30, 40, 50]})
    sub = df[df.AGE > 30]
    assert rr.as_rtftable(sub).column_names == ["AGE"]
    assert rr.as_rtftable(sub, index=True).column_names == ["", "AGE"]
    g = df.set_index("AGE")
    assert rr.as_rtftable(g.assign(x=1), index=False).column_names == ["x"]


def test_multiindex_columns_make_a_spanning_header(pd):
    df = pd.DataFrame({"TRT": ["A", "B"], "AGE": [30, 50]})
    w = df.groupby("TRT").agg({"AGE": ["mean", "max"]})
    t = rr.as_rtftable(w)
    assert t.column_names == ["TRT", "AGE____mean", "AGE____max"]
    assert [r.kind for r in t.col_header] == ["spanning", "labels"]
    assert (1, 2, "AGE") in [(s.start, s.end, s.label) for s in t.col_header[0].spans]


def test_series_and_pandas_missing_values(pd):
    s = pd.Series([1, 2], name="n")
    assert rr.as_rtftable(s).column_names == ["n"]
    df = pd.DataFrame({
        "d": pd.to_datetime(["2024-01-01", None]),
        "i": pd.array([1, None], dtype="Int64"),
    })
    t = rr.as_rtftable(df)
    assert t.rows[1] == [None, None]
    assert t.rows[0][1] == 1 and type(t.rows[0][1]) is int


def test_polars_lazyframe_is_collected():
    pl = pytest.importorskip("polars")
    lf = pl.DataFrame({"a": [1, 2]}).lazy()
    t = rr.as_rtftable(lf)
    assert t.rows == [[1], [2]]


def test_matplotlib_axes_is_drawn_as_its_figure():
    mpl = pytest.importorskip("matplotlib")
    mpl.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots()
    ax.plot([1, 2], [2, 1])
    f = rr.rtfplot(ax, render_width=2, render_height=1, render_dpi=100)
    assert (f.img_width, f.img_height) == (200, 100)
    plt.close(fig)


def test_polars_levels_keep_enum_order_and_skip_categorical():
    pl = pytest.importorskip("polars")
    from rtfreporter._inputs import read_input

    df = pl.DataFrame({
        "arm": pl.Series(["B", "A"], dtype=pl.Enum(["B", "A", "C"])),
        "sex": pl.Series(["M", "F"], dtype=pl.Categorical),
    })
    assert read_input(df).levels == {"arm": ["B", "A", "C"]}

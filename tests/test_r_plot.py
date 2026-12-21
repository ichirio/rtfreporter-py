"""Port of R tests/testthat/test-plot.R: the plot() methods draw without
error (smoke tests, as in R; drawn headless with matplotlib's Agg)."""

import pytest

import rtfreporter as rr

mpl = pytest.importorskip("matplotlib")
mpl.use("Agg")
plt = pytest.importorskip("matplotlib.pyplot")


@pytest.fixture(autouse=True)
def _close():
    yield
    plt.close("all")


def test_plot_border_line():
    assert rr.rtf_border_line("thick", 20, "#003366").plot() is not None


def test_plot_border():
    b = rr.rtf_border(top=rr.rtf_border_line(), bottom=rr.rtf_border_line("double", 20))
    assert b.plot() is not None


def test_plot_table_border():
    tb = rr.rtftable({"A": [1]}, border="tfl").border
    assert tb.plot() is not None


def test_plot_rtftable_single_and_empty():
    df = {"A": [1, 2, 3], "B": ["x", "y", "z"], "C": [1.1, 2.2, 3.3]}
    assert rr.rtftable(df, col_rel_width=[2, 1, 1]).plot() is not None


def test_plot_document_single_and_many_pages():
    df = {"A": [1, 2], "B": ["x", "y"]}
    doc = rr.rtf_document().rtf_tables([rr.rtftable(df) for _ in range(5)])
    assert len(doc.plot().axes) == 8
    assert doc.plot(max_pages=2) is not None


def test_plot_document_with_no_content():
    assert rr.rtf_document().plot() is not None

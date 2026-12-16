"""R tests/testthat/test-cov-render.R, ported (P5d batch a).

Render paths of ``generate_rtfreport()``: a spanning row that leaves a column
uncovered, a spanning cell with no header alignment, cell styles of a table
of several data frames, a hand-edited figure alignment and the title_format
option.  R-only: the program named from a ``source()``d connection and the
legacy ``spanning_header`` field.  "a header row with no cells and an unnamed
two-cell row render" is completed here (the render itself).
"""

import os
import re

import pandas as pd
import pytest

import rtfreporter as rr


@pytest.fixture(autouse=True)
def _reset_options():
    rr.rtfreporter_reset_defaults()
    yield
    rr.rtfreporter_reset_defaults()


def _render(doc, tmp_path):
    f = os.path.join(tmp_path, "t.rtf")
    rr.generate_rtfreport(doc, f, overwrite=True)
    with open(f, encoding="utf-8") as fh:
        return fh.read()


def _doc(tbl, header=None, footer=None):
    doc = rr.rtf_section(rr.rtf_document(), page=1, header=header, footer=footer)
    return rr.rtf_tables(doc, tbl)


# R: "a spanning row that leaves a column uncovered takes that column's border"
def test_uncovered_column_on_a_spanning_row_takes_its_border(tmp_path):
    df = pd.DataFrame({"A": ["a"], "B": ["b"], "C": ["c"]})
    tbl = rr.rtftable(
        df, col_header=[[rr.col_cell((1, 2), "Grp")], ["A", "B", "C"]],
        col_spec=[{"col": 0,
                   "border": rr.rtf_border(left=rr.rtf_border_line("double", 45))}])
    out = _render(_doc(tbl), tmp_path)
    assert "Grp" in out
    # the column's left rule is on the spanning row and on the label row
    assert out.count("\\clbrdrl\\brdrdb\\brdrw45") >= 2


# R: "a spanning cell is centred when its first column has no header alignment"
def test_spanning_cell_without_header_alignment_is_centred(tmp_path):
    df = pd.DataFrame({"A": ["a"], "B": ["b"]})
    tbl = rr.rtftable(df, col_header=[[rr.col_cell((0, 1), "Both")], ["A", "B"]])
    out = _render(_doc(tbl), tmp_path)
    assert re.search(r"\\qc[^}]*Both", out)


# R: "a multi data frame table slices cell_styles per data frame"
def test_multi_df_table_slices_cell_styles(tmp_path):
    tbl = rr.rtftable([pd.DataFrame({"A": ["a1", "a2"], "B": [1, 2]}),
                       pd.DataFrame({"A": ["z9"], "B": [3]})],
                      cell_styles=[None, None, {"bold": [True, None]}])
    out = _render(_doc(tbl), tmp_path)
    # the third style row lands on the second data frame's only row
    assert "\\b z9" in out
    assert "\\b a1" not in out
    assert "\\b a2" not in out


# R: "a figure whose alignment is not left / right / center is centred"
def test_figure_with_another_alignment_is_centred(tmp_path):
    matplotlib = pytest.importorskip("matplotlib")
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots()
    ax.plot([1, 2], [1, 2])
    p = rr.rtfplot(fig, render_width=2, render_height=1.5)
    plt.close(fig)
    # rtfplot() refuses any other value; a hand-edited object falls back
    p.align = "justify"
    doc = rr.rtf_figures(rr.rtf_section(rr.rtf_document(), page=1), p)
    assert "\\qc{\\pict" in _render(doc, tmp_path)


# R: "a header row with no cells and an unnamed two-cell row render"
# (covered row: tests/test_header_footer.py checks the normalised rows only)
def test_header_row_with_no_cells_and_unnamed_pair_render(tmp_path):
    hdr = rr.rtf_header([[], ["Left text", "Right text"]])
    out = _render(_doc(rr.as_rtftables(pd.DataFrame({"A": [1]})), header=hdr), tmp_path)
    # the empty row is one empty cell; the unnamed pair is left / right
    assert re.search(r"\\ql[^}]*Left text", out)
    assert re.search(r"\\qr[^}]*Right text", out)


# R: "generate_rtfreport() refuses an unknown title_format option"
def test_unknown_title_format_option_is_refused(tmp_path):
    rr.rtfreporter_options(title_format="box")
    doc = _doc(rr.as_rtftables(pd.DataFrame({"A": [1]})))
    with pytest.raises(ValueError) as e:
        rr.generate_rtfreport(doc, os.path.join(tmp_path, "t.rtf"))
    assert ('`title_format` / `footnote_format` must be "text" or "table"; got \'box\''
            in str(e.value))

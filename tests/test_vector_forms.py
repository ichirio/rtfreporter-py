"""R's plain vectors in their Python forms.

An R argument that takes a vector (a character, numeric or integer vector)
takes, in Python, a list, a tuple, a numpy array, a pandas Series or a pandas
Index -- and gives the same RTF whichever form it is (docs/r-differences.md).
One test per vector argument; the list form is the reference.
"""

import numpy as np
import pandas as pd
import pytest

import rtfreporter as rr

FORMS = {
    "list": list,
    "tuple": tuple,
    "ndarray": np.array,
    "Series": pd.Series,
    "Index": pd.Index,
}


def _df():
    return pd.DataFrame({"Item": ["Age", "Sex", "Race"], "A": ["1", "2", "3"],
                         "B": ["4", "5", "6"]})


def _rtf(doc, tmp_path, name):
    f = tmp_path / f"{name}.rtf"
    rr.generate_rtfreport(doc, str(f), overwrite=True, program="t.py")
    txt = f.read_text(encoding="utf-8")
    # the creation time is the only part that may differ between two runs
    return "\n".join(ln for ln in txt.splitlines() if "\\creatim" not in ln)


def _table_rtf(tbls, tmp_path, name):
    tbls = tbls if isinstance(tbls, list) else [tbls]
    return _rtf(rr.rtf_tables(rr.rtf_document(), tbls), tmp_path, name)


def _assembled(p, n, input_files=None, toc="auto"):
    files = []
    for i in (1, 2):
        f = p / f"t{i}.rtf"
        if not f.exists():
            doc = rr.rtf_titles(rr.rtf_tables(rr.rtf_document(), [rr.rtftable(_df())]),
                                [[f"Table {i}"]])
            rr.generate_rtfreport(doc, str(f), overwrite=True, program="t.py")
        files.append(str(f))
    # (input_files are the names t1.rtf / t2.rtf: the test runs in the folder)
    out = p / f"book_{n}.rtf"
    rr.assemble_rtf(input_files if input_files is not None else files, str(out),
                    overwrite=True, toc=toc)
    return out.read_text(encoding="utf-8")


# Each case: argument name -> (the vector as a list, a function of the vector
# in one form that returns RTF text).
CASES = {
    "rtftable(col_rel_width=)": (
        [2.0, 1.0, 1.0],
        lambda v, p, n: _table_rtf(rr.rtftable(_df(), col_rel_width=v), p, n)),
    "rtftable(column_widths_twips=)": (
        [3000, 2000, 2000],
        lambda v, p, n: _table_rtf(rr.rtftable(_df(), column_widths_twips=v), p, n)),
    "rtftable(col_header=)": (
        ["Parameter", "Placebo", "Active"],
        lambda v, p, n: _table_rtf(rr.rtftable(_df(), col_header=v), p, n)),
    "rtftable(col_header_align=)": (
        ["left", "center", "right"],
        lambda v, p, n: _table_rtf(rr.rtftable(_df(), col_header_align=v), p, n)),
    "rtftable(cell_styles=)": (
        [None, {"bold": [True, True, True]}, None],
        lambda v, p, n: _table_rtf(rr.rtftable(_df(), cell_styles=v), p, n)),
    "as_rtftables(drop_cols=)": (
        ["B"],
        lambda v, p, n: _table_rtf(rr.as_rtftables(_df(), drop_cols=v), p, n)),
    "as_rtftables(sort_by=)": (
        ["A"],
        lambda v, p, n: _table_rtf(rr.as_rtftables(_df(), sort_by=v, sort_desc=True), p, n)),
    "as_rtftables(collapse_repeats=)": (
        ["Item"],
        lambda v, p, n: _table_rtf(rr.as_rtftables(_df(), collapse_repeats=v), p, n)),
    "as_rtftables(group_col=)": (
        ["Item"],
        lambda v, p, n: _table_rtf(rr.as_rtftables(_df(), group_col=v, split="by_value"),
                                   p, n)),
    "as_rtftables(header_sep=)": (
        ["____"],
        lambda v, p, n: _table_rtf(rr.as_rtftables(_df(), header_sep=v), p, n)),
    "as_rtftables(read_meta=)": (
        ["labels"],
        lambda v, p, n: _table_rtf(rr.as_rtftables(_df(), read_meta=v), p, n)),
    "set_blank_rows(blank_rows=)": (
        [1, 2],
        lambda v, p, n: _table_rtf(rr.as_rtftables(rr.set_blank_rows(_df(), v)), p, n)),
    "stub_spec(vars=)": (
        ["Item", "A"],
        lambda v, p, n: _table_rtf(rr.as_rtftables(_df(), stub=rr.stub_spec(v)), p, n)),
    "style_cols(cols=)": (
        ["A", "B"],
        lambda v, p, n: _table_rtf(rr.style_cols(rr.rtftable(_df()), cols=v, bold=True), p, n)),
    "col_cell(pos=)": (
        [1, 2],
        lambda v, p, n: _table_rtf(rr.rtftable(_df(), col_header=rr.rtf_col_header(
            [rr.col_cell(v, "Treatment")], ["Item", "A", "B"])), p, n)),
    "fmt_numeric(cols=)": (
        ["x"],
        lambda v, p, n: _table_rtf(rr.rtftable(rr.fmt_numeric(
            pd.DataFrame({"x": [1.234, 2.5]}), v, digits=1)), p, n)),
    "listing_col(vars=)": (
        ["A", "B"],
        lambda v, p, n: _table_rtf(rr.as_rtftables(_df(), listing=rr.listing_spec(
            [rr.listing_col("Item"), rr.listing_col(v)])), p, n)),
    "rtf_header(rows=)": (
        [{"l": "Study ABC"}, {"r": "Page {PAGE}"}],
        lambda v, p, n: _rtf(rr.rtf_section(rr.rtf_tables(rr.rtf_document(), [rr.rtftable(
            _df())]), page=1, header=rr.rtf_header(rows=v)), p, n)),
    "rtftable(row_title=)": (
        [0, 1],
        lambda v, p, n: _table_rtf(rr.rtftable(_df(), row_title=v), p, n)),
    "as_rtftables(page_by=)": (
        ["Item"],
        lambda v, p, n: _table_rtf(rr.as_rtftables(_df(), page_by=v), p, n)),
    "as_rtftables(split_rows=)": (
        [1, 2],
        lambda v, p, n: _table_rtf(rr.as_rtftables(_df(), split="rows", split_rows=v), p, n)),
    "as_rtftables(blank_rows=)": (
        [1],
        lambda v, p, n: _table_rtf(rr.as_rtftables(_df(), blank_rows=v), p, n)),
    "listing_spec(cols=)": (
        ["Item", "A"],
        lambda v, p, n: _table_rtf(rr.as_rtftables(_df(), listing=rr.listing_spec(v)), p, n)),
    "assemble_rtf(input_files=)": (
        ["t1.rtf", "t2.rtf"],
        lambda v, p, n: _assembled(p, n, input_files=v)),
    "assemble_rtf(toc=)": (
        ["Table 1", "Table 2"],
        lambda v, p, n: _assembled(p, n, toc=v)),
    "rtf_document(color_table=)": (
        ["#000000", "#1F4E79"],
        lambda v, p, n: _rtf(rr.rtf_document(color_table=v).rtf_tables([rr.rtftable(_df())]),
                             p, n)),
    "paginate_cols(at=)": (
        [2],
        lambda v, p, n: _table_rtf(rr.paginate_cols(rr.rtftable(_df()), at=v), p, n)),
    "paginate_cols(keep=)": (
        [0],
        lambda v, p, n: _table_rtf(rr.paginate_cols(rr.rtftable(_df()), every=1, keep=v), p, n)),
    "set_decimal_split(cols=)": (
        ["A"],
        lambda v, p, n: _table_rtf(rr.set_decimal_split(rr.rtftable(pd.DataFrame(
            {"Item": ["a", "b"], "A": ["1.25", "10.5"]})), cols=v), p, n)),
    "style_body(rows=)": (
        [0, 2],
        lambda v, p, n: _table_rtf(rr.style_body(rr.rtftable(_df()), rows=v, bold=True), p, n)),
    "style_header(cols=)": (
        ["A", "B"],
        lambda v, p, n: _table_rtf(rr.style_header(rr.rtftable(_df()), cols=v, italic=True),
                                   p, n)),
    "set_col_header(align=)": (
        ["left", "center", "right"],
        lambda v, p, n: _table_rtf(rr.set_col_header(rr.rtftable(_df()), ["Item", "A", "B"],
                                                     align=v), p, n)),
    "add_header_row(row=)": (
        ["", "Treatment", ""],
        lambda v, p, n: _table_rtf(rr.add_header_row(rr.rtftable(_df()), v), p, n)),
    "rtf_titles(titles=) block": (
        ["Table 1", "Safety"],
        lambda v, p, n: _rtf(rr.rtf_titles(rr.rtf_tables(rr.rtf_document(),
                                                         [rr.rtftable(_df())]), [v]), p, n)),
}

# a pandas Index of dicts is no form anyone writes
_SKIP = {("rtftable(cell_styles=)", "Index"), ("rtf_header(rows=)", "Index")}


@pytest.mark.parametrize("form", [f for f in FORMS if f != "list"])
@pytest.mark.parametrize("case", list(CASES))
def test_a_vector_argument_takes_every_vector_form(case, form, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    if (case, form) in _SKIP:
        pytest.skip("a pandas Index of dicts is not a vector form")
    vals, run = CASES[case]
    want = run(list(vals), tmp_path, "list")
    if form == "ndarray" and any(x is None or isinstance(x, dict) for x in vals):
        v = np.array(vals, dtype=object)
    else:
        v = FORMS[form](vals)
    assert run(v, tmp_path, form) == want


# a numpy number is a number wherever R takes one
def test_numpy_numbers_are_numbers(tmp_path):
    base = _table_rtf(rr.rtftable(_df(), row_title=0), tmp_path, "a")
    assert _table_rtf(rr.rtftable(_df(), row_title=np.int64(0)), tmp_path, "b") == base
    _assembled(tmp_path, "files")
    toc = [{"file": str(tmp_path / f"t{i}.rtf"), "label": f"Table {i}", "level": lv}
           for i, lv in ((1, 2), (2, 2))]
    out = tmp_path / "book.rtf"
    rr.assemble_rtf(output_file=str(out), toc=toc, overwrite=True)
    want = out.read_text(encoding="utf-8")
    for r in toc:
        r["level"] = np.int64(2)
    rr.assemble_rtf(output_file=str(out), toc=toc, overwrite=True)
    assert out.read_text(encoding="utf-8") == want
